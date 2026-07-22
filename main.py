# -*- coding: utf-8 -*-
"""
主程序 - AI 接入 MT5 自动交易系统
v3: M5/M15 SMC + 价格行为，无风控限制，高频交易
主循环：数据采集 -> AI 分析 -> 信号输出 -> 飞书通知
"""

import sys
import os
import time
import json
import logging
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from mt5_connector import MT5Connector
from indicator import calc_all_indicators, get_indicator_summary, get_smc_summary, get_recent_candles
from ai_client import MiMoClient
from prompt_builder import SYSTEM_PROMPT, build_symbol_user_message
from signal_parser import SignalParser
from risk_manager import RiskManager
from signal_writer import SignalWriter
from visual_data_writer import VisualDataWriter
from notifier import FeishuNotifier

CST = timezone(timedelta(hours=8))

peak_equity = 0.0
last_summary_time = None
daily_stats = {
    "daily_pnl": 0.0,
    "win_count": 0,
    "loss_count": 0,
    "trade_count": 0,
}


def setup_logging():
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(config.LOG_FILE, encoding="utf-8-sig"),
        ]
    )


logger = logging.getLogger("main")


def collect_market_data(mt5_conn):
    """
    采集所有品种 M5/M15 的市场数据和指标
    """
    all_data = {}
    all_smc = {}
    all_candles = {}

    for symbol in config.SYMBOLS:
        all_data[symbol] = {}
        all_smc[symbol] = {}
        all_candles[symbol] = {}

        for tf_name, tf_const in config.TIMEFRAMES.items():
            df = mt5_conn.get_candles(symbol, tf_name, tf_const, config.CANDLE_COUNT)
            if df is not None and len(df) > 0:
                df_with_indicators = calc_all_indicators(df)
                summary = get_indicator_summary(df_with_indicators)
                all_data[symbol][tf_name] = summary

                smc = get_smc_summary(df_with_indicators)
                all_smc[symbol][tf_name] = smc

                candle_count = config.RECENT_CANDLE_COUNTS.get(tf_name, 5)
                candles = get_recent_candles(df, count=candle_count)
                all_candles[symbol][tf_name] = candles
            else:
                all_data[symbol][tf_name] = {}
                all_smc[symbol][tf_name] = {}
                all_candles[symbol][tf_name] = []

    return all_data, all_smc, all_candles


def _infer_trend(data):
    """从 EMA 和 ADX 推导趋势方向"""
    ema9 = data.get("EMA_9", 0)
    ema20 = data.get("EMA_20", 0)
    adx = data.get("ADX", 0)
    if ema9 == 0 or ema20 == 0:
        return "neutral"
    if ema9 > ema20 and adx > 20:
        return "bullish"
    if ema9 < ema20 and adx > 20:
        return "bearish"
    return "neutral"


def _extract_smc_price(smc_data, key, subtype=None):
    """从 SMC 数据中提取第一个匹配的价格"""
    items = smc_data.get(key, [])
    if not items:
        return 0
    for item in items:
        if subtype and item.get("type") != subtype:
            continue
        return item.get("price", item.get("high", 0))
    return 0


def collect_symbol_infos(mt5_conn):
    infos = {}
    for symbol in config.SYMBOLS:
        info = mt5_conn.get_symbol_info(symbol)
        if info:
            infos[symbol] = info
    return infos

def analyze_single_symbol(symbol, symbol_data, smc_data, candles, ai_client, parser, lot_size):
    """
    单品种独立分析：构建 prompt -> 调 DeepSeek -> 解析信号
    返回: (symbol, signals_list, error_or_None)
    """
    try:
        user_message = build_symbol_user_message(symbol, symbol_data, smc_data, candles, lot_size)

        success, content, error = ai_client.chat(SYSTEM_PROMPT, user_message)
        if not success:
            logger.error("[%s] AI call failed: %s", symbol, error)
            return symbol, [], error

        logger.info("[%s] AI response: %d chars", symbol, len(content))

        ai_json_ok, ai_data, json_error = ai_client.parse_json_response(content)
        if not ai_json_ok:
            logger.error("[%s] JSON parse failed: %s", symbol, json_error)
            return symbol, [], json_error

        parse_result = parser.parse(ai_data)
        signals = parse_result.get("signals", [])
        errors = parse_result.get("errors", [])

        for sig in signals:
            logger.info("[%s] Signal: %s conf=%.2f RR=%.1f",
                        symbol, sig.get("action", "?"), sig.get("confidence", 0), sig.get("rr_ratio", 0))

        return symbol, signals, None

    except Exception as e:
        logger.error("[%s] Analysis exception: %s", symbol, e, exc_info=True)
        return symbol, [], str(e)


def run_parallel_analysis(all_data, all_smc, all_candles, ai_client, parser):
    """
    并行分析所有品种，聚合信号
    """
    all_signals = []
    succeeded = 0
    failed = 0

    with ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_WORKERS) as executor:
        futures = {}
        for symbol in config.SYMBOLS:
            symbol_data = all_data.get(symbol, {})
            smc_data = all_smc.get(symbol, {})
            candles = all_candles.get(symbol, {})
            lot_size = config.LOT_SIZES.get(symbol, 0.1)

            future = executor.submit(
                analyze_single_symbol,
                symbol, symbol_data, smc_data, candles,
                ai_client, parser, lot_size
            )
            futures[future] = symbol

        for future in as_completed(futures, timeout=180):
            symbol = futures[future]
            try:
                sym, signals, error = future.result(timeout=5)
                if error:
                    failed += 1
                else:
                    succeeded += 1
                    all_signals.extend(signals)
            except Exception as e:
                failed += 1
                logger.error("[%s] Future exception: %s", symbol, e)

    logger.info("Parallel done | %d/%d OK | %d signals", succeeded, succeeded + failed, len(all_signals))
    return all_signals


def check_risk_alerts(account_info, positions, notifier):
    """检查风控指标，触发告警通知"""
    global peak_equity

    equity = account_info.get("equity", 0)
    free_margin = account_info.get("free_margin", 0)

    if equity > peak_equity:
        peak_equity = equity

    # 净值回撤告警
    if peak_equity > 0:
        drawdown_pct = (peak_equity - equity) / peak_equity
        if drawdown_pct >= config.FEISHU_EQUITY_ALERT_PCT:
            notifier.send_risk_alert("equity_drawdown", {
                "equity": equity,
                "peak_equity": peak_equity,
                "drawdown_pct": drawdown_pct,
                "threshold": config.FEISHU_EQUITY_ALERT_PCT,
            })

    # 保证金不足告警
    if equity > 0:
        margin_pct = free_margin / equity
        if margin_pct <= config.FEISHU_MARGIN_ALERT_PCT:
            notifier.send_risk_alert("margin_low", {
                "equity": equity,
                "free_margin": free_margin,
                "margin_pct": margin_pct,
                "threshold": config.FEISHU_MARGIN_ALERT_PCT,
            })


def check_periodic_summary(account_info, positions, notifier):
    global last_summary_time

    now = datetime.now(CST)

    if last_summary_time is None or (now - last_summary_time).total_seconds() >= config.FEISHU_SUMMARY_INTERVAL:
        logger.info("Sending periodic summary...")
        stats = {
            "daily_pnl": daily_stats["daily_pnl"],
            "win_count": daily_stats["win_count"],
            "loss_count": daily_stats["loss_count"],
        }
        notifier.send_summary(account_info, positions, stats)
        last_summary_time = now
        logger.info("Periodic summary sent")


def execute_signals(signals, mt5_conn, risk_mgr, notifier):
    global daily_stats

    executed = 0
    errors = 0
    results = []

    for sig in signals:
        action = sig["action"]
        symbol = sig["symbol"]

        try:
            if action == "CLOSE":
                positions = mt5_conn.get_positions()
                for pos in positions:
                    if pos["symbol"] == symbol:
                        result = mt5_conn.close_position(pos["ticket"])
                        if result["success"]:
                            profit = result.get("profit", 0)
                            risk_mgr.record_trade_result(profit)
                            executed += 1
                            results.append({"symbol": symbol, "action": "CLOSE", "success": True, "profit": profit, "ticket": pos["ticket"]})
                            daily_stats["trade_count"] += 1
                            daily_stats["daily_pnl"] += profit
                            if profit >= 0:
                                daily_stats["win_count"] += 1
                            else:
                                daily_stats["loss_count"] += 1
                            notifier.send_order_confirm({"success": True, "profit": profit, "ticket": pos["ticket"]}, sig)
                        else:
                            logger.error("Close failed %s: %s", symbol, result["error"])
                            errors += 1
                            results.append({"symbol": symbol, "action": "CLOSE", "success": False, "error": result["error"]})
                            notifier.send_order_confirm({"success": False, "error": result["error"]}, sig)

            elif action in ("BUY", "SELL"):
                reason_str = "_".join(sig.get("reason_codes", [])[:2])
                comment = f"AI_{reason_str[:16]}"

                result = mt5_conn.send_order(
                    symbol=symbol,
                    action=action,
                    volume=sig["lot_size"],
                    sl=sig["stop_loss"],
                    tp=sig["take_profit"],
                    comment=comment
                )
                if result["success"]:
                    executed += 1
                    logger.info("Order OK | %s %s %.2f lot | reasons: %s | RR: %.1f",
                                symbol, action, sig["lot_size"],
                                sig.get("reason_codes", []),
                                sig.get("rr_ratio", 0))
                    results.append({"symbol": symbol, "action": action, "success": True, "ticket": result.get("ticket")})
                    notifier.send_order_confirm({"success": True, "ticket": result.get("ticket")}, sig)
                else:
                    logger.error("Order failed %s %s: %s", symbol, action, result["error"])
                    errors += 1
                    results.append({"symbol": symbol, "action": action, "success": False, "error": result["error"]})
                    notifier.send_order_confirm({"success": False, "error": result["error"]}, sig)

        except Exception as e:
            logger.error("Execute signal exception %s %s: %s", symbol, action, e)
            errors += 1
            results.append({"symbol": symbol, "action": action, "success": False, "error": str(e)})
            notifier.send_order_confirm({"success": False, "error": str(e)}, sig)

    return executed, errors, results


def run_one_cycle(mt5_conn, ai_client, parser, risk_mgr, signal_writer, visual_writer, notifier):
    logger.info("=" * 60)
    logger.info("Starting new trading cycle (M5/M15 SMC)")

    # 1. 采集数据
    logger.info("[1/6] Collecting market data...")
    try:
        account_info = mt5_conn.get_account_info()
        if not account_info:
            logger.error("Failed to get account info, skip this cycle")
            return
        positions = mt5_conn.get_positions()
        market_data, all_smc, all_candles = collect_market_data(mt5_conn)
        symbol_infos = collect_symbol_infos(mt5_conn)
    except Exception as e:
        logger.error("Data collection error: %s", e)
        notifier.send_error(f"Data collection error: {e}")
        return

    logger.info("[1/6] Done | Equity: %.2f | Positions: %d", account_info["equity"], len(positions))

    check_periodic_summary(account_info, positions, notifier)
    check_risk_alerts(account_info, positions, notifier)

    # 2. 并行分析所有品种
    logger.info("[2/4] Parallel AI analysis for %d symbols...", len(config.SYMBOLS))
    raw_signals = run_parallel_analysis(market_data, all_smc, all_candles, ai_client, parser)
    logger.info("[2/4] Done | Raw signals: %d", len(raw_signals))

    # 3. 风控过滤
    logger.info("[3/4] Risk filtering...")
    filtered_signals, filter_reason = risk_mgr.filter_signals(
        raw_signals, account_info, positions, symbol_infos
    )
    logger.info("[3/4] Done | Raw: %d -> Filtered: %d | Reason: %s",
                len(raw_signals), len(filtered_signals), filter_reason)

    # 4. 写入信号 / 执行交易 / 飞书通知
    logger.info("[4/4] Output signals...")
    signal_writer.write_signals(filtered_signals)

    # 准备可视化数据 - 使用 M15 数据
    current_signal = filtered_signals[0] if filtered_signals else {}
    first_symbol = config.SYMBOLS[0] if config.SYMBOLS else ""
    m15_data = market_data.get(first_symbol, {}).get("M15", {})
    m15_smc = all_smc.get(first_symbol, {}).get("M15", {})

    current_equity = account_info.get("equity", 0)
    drawdown_pct = (peak_equity - current_equity) / peak_equity if peak_equity > 0 else 0

    visual_writer.write_visual_data({
        "system_status": "running",
        "signal": {
            "action": current_signal.get("action", "HOLD"),
            "symbol": current_signal.get("symbol", ""),
            "entry_price": current_signal.get("entry_price", 0),
            "stop_loss": current_signal.get("stop_loss", 0),
            "take_profit": current_signal.get("take_profit", 0),
            "confidence": current_signal.get("confidence", 0),
            "reason": "_".join(current_signal.get("reason_codes", [])[:2]),
            "lot_size": current_signal.get("lot_size", 0),
            "timeframe": current_signal.get("timeframe", ""),
        },
        "indicators": {
            "rsi": m15_data.get("RSI_14", 0),
            "macd": m15_data.get("MACD", 0),
            "macd_signal": m15_data.get("MACD_Signal", 0),
            "atr": m15_data.get("ATR_14", 0),
            "trend": _infer_trend(m15_data),
            "ema_fast": m15_data.get("EMA_9", 0),
            "ema_slow": m15_data.get("EMA_20", 0),
        },
        "smc": {
            "ob": _extract_smc_price(m15_smc, "order_blocks"),
            "fvg": _extract_smc_price(m15_smc, "fair_value_gaps"),
            "bos": _extract_smc_price(m15_smc, "structure_breaks", "BOS"),
            "choch": _extract_smc_price(m15_smc, "structure_breaks", "CHoCH"),
            "mss": 0,
        },
        "account": {
            "balance": account_info.get("balance", 0),
            "equity": current_equity,
            "profit": account_info.get("profit", 0),
            "positions_count": len(positions),
            "free_margin": account_info.get("free_margin", 0),
        },
        "risk": {
            "level": "low",
            "drawdown": drawdown_pct,
            "consecutive_losses": 0,
            "daily_pnl": daily_stats["daily_pnl"],
        },
    })

    if filtered_signals:
        executed, errors, results = execute_signals(filtered_signals, mt5_conn, risk_mgr, notifier)
        logger.info("[4/4] Done | Executed: %d | Failed: %d", executed, errors)

        for sig in filtered_signals:
            notifier.send_signal(sig, {}, {})

        failed_results = [r for r in results if not r.get("success")]
        if failed_results:
            error_msgs = [f"{r['symbol']} {r['action']}: {r.get('error', '?')}" for r in failed_results]
            notifier.send_error(f"Order execution failed:\n" + "\n".join(error_msgs))
    else:
        logger.info("[4/4] Done | No valid signals")

    logger.info("Cycle completed")


def main():
    global peak_equity, last_summary_time

    setup_logging()
    logger.info("AI + MT5 Trading System v4 (Per-Symbol Parallel SMC) starting")
    logger.info("Symbols: %s", ", ".join(config.SYMBOLS))
    logger.info("Timeframes: %s", ", ".join(config.TIMEFRAMES.keys()))
    logger.info("Poll interval: %d seconds", config.POLL_INTERVAL_SECONDS)
    logger.info("Lot sizes: %s", config.LOT_SIZES)

    notifier = FeishuNotifier(
        webhook_url=getattr(config, "FEISHU_WEBHOOK_URL", ""),
        enabled=getattr(config, "FEISHU_ENABLED", True)
    )
    if notifier.enabled and notifier.webhook_url:
        logger.info("Feishu notification enabled")
    else:
        logger.info("Feishu notification disabled (no webhook URL)")

    mt5_conn = MT5Connector(
        login=config.MT5_LOGIN,
        password=config.MT5_PASSWORD,
        server=config.MT5_SERVER,
        server_alt=config.MT5_SERVER_ALT,
    )

    if not mt5_conn.connect():
        logger.error("MT5 connection failed, exit")
        notifier.send_error("MT5 connection failed, system exit")
        return

    ai_client = MiMoClient(
        api_key=config.MIMO_API_KEY,
        base_url=config.MIMO_BASE_URL,
        model=config.MIMO_MODEL,
        temperature=config.MIMO_TEMPERATURE,
        max_tokens=config.MIMO_MAX_TOKENS,
        timeout=config.MIMO_TIMEOUT,
        max_retries=config.MIMO_MAX_RETRIES,
    )

    parser = SignalParser(symbols=config.SYMBOLS)
    risk_mgr = RiskManager(config)
    signal_writer = SignalWriter(config.SIGNAL_FILE, config.STATUS_FILE)
    signal_writer.clean_signal_file()

    visual_writer = VisualDataWriter(config.VISUAL_DATA_FILE)
    visual_writer.clean_visual_file()

    account_info = mt5_conn.get_account_info()
    if account_info:
        peak_equity = account_info.get("equity", 0)

    if account_info:
        notifier.send_text(
            f"  AI Trading System v3 已启动\n"
            f"品种: {', '.join(config.SYMBOLS)}\n"
            f"时间框架: M5/M15\n"
            f"净值: \n"
            f"轮询间隔: {config.POLL_INTERVAL_SECONDS}秒\n"
            f"固定手数: {config.LOT_SIZES}"
        )

    try:
        while True:
            try:
                acc_check = mt5_conn.get_account_info()
                if acc_check is None:
                    logger.warning("MT5 connection lost, reconnecting...")
                    mt5_conn.disconnect()
                    if not mt5_conn.connect():
                        logger.error("MT5 reconnection failed, waiting...")
                        notifier.send_error("MT5 reconnection failed")
                        time.sleep(60)
                        continue
                    logger.info("MT5 reconnected successfully")

                run_one_cycle(mt5_conn, ai_client, parser, risk_mgr, signal_writer, visual_writer, notifier)
            except Exception as e:
                logger.error("Cycle exception: %s", e, exc_info=True)
                notifier.send_error(f"Cycle exception: {e}")

            logger.info("Waiting %d seconds for next cycle...", config.POLL_INTERVAL_SECONDS)
            time.sleep(config.POLL_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        logger.info("Received exit signal")
    finally:
        mt5_conn.disconnect()
        notifier.send_text("  AI Trading System v3 已停止")
        logger.info("System stopped")


if __name__ == "__main__":
    main()


