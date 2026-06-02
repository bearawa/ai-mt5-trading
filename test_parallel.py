# -*- coding: utf-8 -*-
"""测试并行分析逻辑（不需要 MT5 连接）"""
import sys
import os
import json
import logging
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("test")

import config
from prompt_builder import SYSTEM_PROMPT, build_symbol_user_message
from signal_parser import SignalParser
from ai_client import MiMoClient
from concurrent.futures import ThreadPoolExecutor, as_completed

# 模拟市场数据（不依赖 MT5）
MOCK_INDICATOR = {
    "close": 1.0850, "open": 1.0845, "high": 1.0860, "low": 1.0830,
    "volume": 1500, "EMA_9": 1.0848, "EMA_20": 1.0840, "EMA_50": 1.0820,
    "RSI_14": 58.5, "RSI_zone": "neutral",
    "MACD": 0.00015, "MACD_Signal": 0.00010, "MACD_Hist": 0.00005, "MACD_direction": "up",
    "ADX": 22.3, "adx_strength": "moderate", "Plus_DI": 25.1, "Minus_DI": 18.7,
    "ATR_14": 0.00120,
    "BB_Upper": 1.0870, "BB_Mid": 1.0845, "BB_Lower": 1.0820,
    "Stoch_K": 62.0, "Stoch_D": 58.0,
    "ema9_vs_ema20": "bullish", "price_vs_ema20": "above",
}
MOCK_SMC = {
    "order_blocks": [{"type": "bullish", "low": 1.0830, "high": 1.0840, "status": "fresh"}],
    "fair_value_gaps": [{"type": "bullish", "low": 1.0842, "high": 1.0848, "status": "open"}],
    "structure_breaks": [{"type": "BOS", "direction": "bullish", "price": 1.0855}],
    "liquidity_sweeps": [],
}
MOCK_CANDLES = [
    {"time": "2026-06-02 19:50", "open": 1.0845, "high": 1.0860, "low": 1.0840, "close": 1.0855, "volume": 1200},
    {"time": "2026-06-02 19:45", "open": 1.0840, "high": 1.0850, "low": 1.0835, "close": 1.0848, "volume": 980},
    {"time": "2026-06-02 19:40", "open": 1.0838, "high": 1.0845, "low": 1.0830, "close": 1.0842, "volume": 1100},
    {"time": "2026-06-02 19:35", "open": 1.0835, "high": 1.0840, "low": 1.0828, "close": 1.0838, "volume": 850},
    {"time": "2026-06-02 19:30", "open": 1.0830, "high": 1.0838, "low": 1.0825, "close": 1.0835, "volume": 920},
]


def test_build_message():
    """测试 prompt 构建"""
    symbol = "EURUSD"
    symbol_data = {"M15": MOCK_INDICATOR, "M5": MOCK_INDICATOR}
    smc_data = {"M15": MOCK_SMC, "M5": MOCK_SMC}
    candles = {"M15": MOCK_CANDLES, "M5": MOCK_CANDLES}
    lot_size = config.LOT_SIZES.get(symbol, 0.1)

    msg = build_symbol_user_message(symbol, symbol_data, smc_data, candles, lot_size)
    logger.info("Prompt built for %s | length: %d chars", symbol, len(msg))
    logger.info("System prompt length: %d chars", len(SYSTEM_PROMPT))
    logger.info("--- Prompt preview ---")
    print(msg[:500])
    print("...")
    return msg


def test_parallel_mock():
    """测试并行调用（用 2 个真实 API 调用验证并行逻辑）"""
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

    # 只测试 2 个品种
    test_symbols = ["EURUSD", "GBPUSD"]
    all_signals = []
    succeeded = 0
    failed = 0

    logger.info("Starting parallel test with %d symbols...", len(test_symbols))
    start_time = time.time()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {}
        for sym in test_symbols:
            symbol_data = {"M15": MOCK_INDICATOR, "M5": MOCK_INDICATOR}
            smc_data = {"M15": MOCK_SMC, "M5": MOCK_SMC}
            candles = {"M15": MOCK_CANDLES, "M5": MOCK_CANDLES}
            lot_size = config.LOT_SIZES.get(sym, 0.1)

            future = executor.submit(
                _analyze_one, sym, symbol_data, smc_data, candles, ai_client, parser, lot_size
            )
            futures[future] = sym

        for future in as_completed(futures, timeout=60):
            sym = futures[future]
            try:
                result_sym, signals, error = future.result(timeout=5)
                if error:
                    failed += 1
                    logger.error("[%s] FAILED: %s", result_sym, error)
                else:
                    succeeded += 1
                    all_signals.extend(signals)
                    for sig in signals:
                        logger.info("[%s] Signal: %s conf=%.2f RR=%.1f",
                                    result_sym, sig.get("action","?"), sig.get("confidence",0), sig.get("rr_ratio",0))
            except Exception as e:
                failed += 1
                logger.error("[%s] Exception: %s", sym, e)

    elapsed = time.time() - start_time
    logger.info("=" * 50)
    logger.info("Parallel test done | %d/%d OK | %d signals | %.1fs", succeeded, len(test_symbols), len(all_signals), elapsed)
    return all_signals


def _analyze_one(symbol, symbol_data, smc_data, candles, ai_client, parser, lot_size):
    """单品种分析（与 main.py 中的 analyze_single_symbol 逻辑一致）"""
    try:
        user_message = build_symbol_user_message(symbol, symbol_data, smc_data, candles, lot_size)
        success, content, error = ai_client.chat(SYSTEM_PROMPT, user_message)
        if not success:
            return symbol, [], error

        logger.info("[%s] AI response: %d chars", symbol, len(content))

        ai_json_ok, ai_data, json_error = ai_client.parse_json_response(content)
        if not ai_json_ok:
            return symbol, [], json_error

        parse_result = parser.parse(ai_data)
        signals = parse_result.get("signals", [])
        return symbol, signals, None

    except Exception as e:
        return symbol, [], str(e)


if __name__ == "__main__":
    print("=" * 60)
    print("Test 1: Prompt 构建")
    print("=" * 60)
    test_build_message()

    print()
    print("=" * 60)
    print("Test 2: 并行 API 调用（2个品种）")
    print("=" * 60)
    test_parallel_mock()