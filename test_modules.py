# -*- coding: utf-8 -*-
"""
测试脚本 - 验证各模块基本功能 (v2: M5/M15/H1 SMC)
不需要 MT5 运行，仅测试逻辑层
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_config():
    """测试配置加载"""
    print("=" * 60)
    print("[Test] Config loading...")
    import config
    print(f"  MT5 Account: {config.MT5_LOGIN}")
    print(f"  API Base URL: {config.MIMO_BASE_URL}")
    print(f"  Model: {config.MIMO_MODEL}")
    print(f"  Symbols: {len(config.SYMBOLS)}")
    print(f"  Timeframes: {list(config.TIMEFRAMES.keys())}")
    print(f"  Candle Count: {config.CANDLE_COUNT}")
    assert "M5" in config.TIMEFRAMES, "M5 timeframe missing"
    assert "M15" in config.TIMEFRAMES, "M15 timeframe missing"
    assert "H1" in config.TIMEFRAMES, "H1 timeframe missing"
    print("  OK")


def test_indicators():
    """测试技术指标计算"""
    print("=" * 60)
    print("[Test] Technical indicators...")
    import pandas as pd
    import numpy as np
    from indicator import calc_all_indicators, get_indicator_summary, get_recent_candles

    # 生成模拟数据
    np.random.seed(42)
    n = 120
    dates = pd.date_range("2025-01-01", periods=n, freq="5min")
    close = 3200.0 + np.cumsum(np.random.randn(n) * 2.0)
    high = close + np.abs(np.random.randn(n) * 1.5)
    low = close - np.abs(np.random.randn(n) * 1.5)
    opn = close + np.random.randn(n) * 0.5
    vol = np.random.randint(100, 2000, n)

    df = pd.DataFrame({
        "time": dates,
        "Open": opn,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": vol,
    })

    result = calc_all_indicators(df)
    print(f"  Rows: {len(result)}")
    print(f"  Columns: {len(result.columns)}")

    # 检查新指标
    assert "EMA_9" in result.columns, "EMA_9 missing"
    assert "ADX" in result.columns, "ADX missing"
    assert "Plus_DI" in result.columns, "Plus_DI missing"

    summary = get_indicator_summary(result)
    print(f"  Summary keys: {list(summary.keys())}")
    assert "ADX" in summary, "ADX in summary missing"
    assert "ema9_vs_ema20" in summary, "ema9_vs_ema20 missing"

    candles = get_recent_candles(df, count=5)
    print(f"  Recent candles: {len(candles)}")
    assert len(candles) == 5, "Should have 5 candles"
    assert "open" in candles[0], "Candle should have 'open' key"

    print("  OK")


def test_smc_detection():
    """测试 SMC 结构检测"""
    print("=" * 60)
    print("[Test] SMC detection...")
    import pandas as pd
    import numpy as np
    from indicator import (detect_order_blocks, detect_fvg, detect_bos_choch,
                           detect_liquidity_sweep, get_smc_summary)

    # 生成带有明显结构的模拟数据
    np.random.seed(123)
    n = 80

    # 创建一个先上涨后下跌再上涨的结构
    base = 3200.0
    prices = [base]
    for i in range(1, n):
        if i < 20:
            change = np.random.randn() * 1.5 + 0.5  # 上涨趋势
        elif i < 35:
            change = np.random.randn() * 2.0 - 0.3  # 回调
        elif i < 55:
            change = np.random.randn() * 1.5 + 0.8  # 再次上涨
        else:
            change = np.random.randn() * 2.0 - 0.2  # 震荡
        prices.append(prices[-1] + change)

    prices = np.array(prices)
    high = prices + np.abs(np.random.randn(n) * 1.0)
    low = prices - np.abs(np.random.randn(n) * 1.0)
    opn = prices + np.random.randn(n) * 0.3
    vol = np.random.randint(100, 1500, n)

    df = pd.DataFrame({
        "time": pd.date_range("2025-01-01", periods=n, freq="5min"),
        "Open": opn,
        "High": high,
        "Low": low,
        "Close": prices,
        "Volume": vol,
    })

    # Test Order Blocks
    obs = detect_order_blocks(df, lookback=30)
    print(f"  Order Blocks: {len(obs)}")
    for ob in obs:
        print(f"    {ob['type']} OB: [{ob['low']:.2f} - {ob['high']:.2f}] ({ob['status']})")

    # Test FVG
    fvgs = detect_fvg(df, lookback=30)
    print(f"  Fair Value Gaps: {len(fvgs)}")
    for fvg in fvgs:
        print(f"    {fvg['type']} FVG: [{fvg['low']:.2f} - {fvg['high']:.2f}] ({fvg['status']})")

    # Test BOS/CHoCH
    breaks = detect_bos_choch(df, lookback=50)
    print(f"  Structure Breaks: {len(breaks)}")
    for brk in breaks:
        print(f"    {brk['type']} {brk['direction']} @ {brk['price']:.2f}")

    # Test Liquidity Sweeps
    sweeps = detect_liquidity_sweep(df, lookback=20)
    print(f"  Liquidity Sweeps: {len(sweeps)}")

    # Test SMC Summary
    smc = get_smc_summary(df)
    print(f"  SMC Summary keys: {list(smc.keys())}")
    assert "order_blocks" in smc, "order_blocks key missing"
    assert "fair_value_gaps" in smc, "fair_value_gaps key missing"
    assert "structure_breaks" in smc, "structure_breaks key missing"
    assert "liquidity_sweeps" in smc, "liquidity_sweeps key missing"

    print("  OK")


def test_signal_parser():
    """测试信号解析"""
    print("=" * 60)
    print("[Test] Signal parser...")
    from signal_parser import SignalParser

    parser = SignalParser(symbols=["EURUSD", "GBPUSD", "XAUUSD", "USDJPY"])

    # 测试新的 JSON 格式
    test_data = {
        "market_analysis": {
            "regime": "trending_up",
            "h1_bias": "bullish",
            "m15_structure": "Bullish OB at 3225-3228, FVG at 3230-3233",
            "m5_setup": "EMA9 pullback to EMA20",
            "session": "london",
            "spread_ok": True,
            "confidence": 0.78
        },
        "smc_structures": {
            "order_blocks": [
                {"type": "bullish", "timeframe": "M15", "price_range": [3225.5, 3228.3], "status": "fresh"}
            ],
            "fair_value_gaps": [
                {"type": "bullish", "timeframe": "M15", "price_range": [3230.0, 3233.5], "status": "open"}
            ],
            "structure_breaks": [
                {"type": "BOS", "direction": "bullish", "timeframe": "M15", "price": 3240.0}
            ]
        },
        "signals": [
            {
                "symbol": "XAUUSD",
                "action": "BUY",
                "entry_type": "limit",
                "entry_price": 3230.5,
                "stop_loss": 3225.0,
                "take_profit": 3242.0,
                "lot_size": 0.05,
                "sl_pips": 55,
                "tp_pips": 115,
                "rr_ratio": 2.09,
                "confidence": 0.78,
                "reason_codes": ["M15_BULLISH_OB", "M5_EMA_PULLBACK", "RSI_SUPPORT"],
                "invalidation": ["Price below OB low 3225", "RSI below 30"],
                "ttl_minutes": 30
            },
            {
                "symbol": "INVALID",
                "action": "BUY",
                "entry_type": "market",
                "entry_price": 1.0,
                "stop_loss": 0.99,
                "take_profit": 1.01,
                "lot_size": 0.01,
                "sl_pips": 10,
                "tp_pips": 10,
                "rr_ratio": 1.0,
                "confidence": 0.7,
                "reason_codes": ["TEST"],
                "invalidation": [],
                "ttl_minutes": 30
            }
        ],
        "risk_assessment": {
            "reversal_risk": "low",
            "reversal_reasons": [],
            "confluence_score": 7,
            "htf_alignment": True,
            "risk_alert": None
        }
    }

    result = parser.parse(test_data)
    print(f"  Market regime: {result['market_analysis'].get('regime', '?')}")
    print(f"  H1 bias: {result['market_analysis'].get('h1_bias', '?')}")
    print(f"  Valid signals: {len(result['signals'])} (should be 1)")
    print(f"  SMC order blocks: {len(result['smc_structures'].get('order_blocks', []))}")
    print(f"  Risk assessment: {result['risk_assessment'].get('reversal_risk', '?')}")
    print(f"  Parse errors: {len(result['errors'])}")

    assert len(result["signals"]) == 1, "Should have 1 valid signal"
    assert result["signals"][0]["symbol"] == "XAUUSD", "Symbol should be XAUUSD"
    assert result["signals"][0]["entry_type"] == "limit", "Entry type should be limit"
    assert len(result["signals"][0]["reason_codes"]) == 3, "Should have 3 reason codes"

    print("  OK")


def test_prompt_builder():
    """测试 prompt 构建"""
    print("=" * 60)
    print("[Test] Prompt builder...")
    from prompt_builder import SYSTEM_PROMPT, build_user_message, get_current_session

    # 模拟数据
    account = {
        "balance": 10000.00,
        "equity": 9950.00,
        "free_margin": 9500.00,
        "margin_level": 5000.0,
        "profit": -50.00,
        "currency": "USD",
        "leverage": 500,
    }
    positions = []
    market_data = {
        "XAUUSD": {
            "M5": {"close": 3235.50, "RSI_14": 45.0, "ADX": 28.0},
            "M15": {"close": 3234.80, "RSI_14": 48.0, "ADX": 30.0},
            "H1": {"close": 3233.20, "RSI_14": 52.0, "ADX": 25.0},
        }
    }
    all_smc = {
        "XAUUSD": {
            "M5": {"order_blocks": [], "fair_value_gaps": [], "structure_breaks": [], "liquidity_sweeps": []},
            "M15": {
                "order_blocks": [{"type": "bullish", "high": 3228.3, "low": 3225.5, "status": "fresh"}],
                "fair_value_gaps": [],
                "structure_breaks": [],
                "liquidity_sweeps": []
            },
            "H1": {"order_blocks": [], "fair_value_gaps": [], "structure_breaks": [], "liquidity_sweeps": []},
        }
    }
    all_candles = {
        "XAUUSD": {
            "M5": [{"time": "2026-06-01 10:00", "open": 3234.5, "high": 3238.2, "low": 3233.1, "close": 3237.8, "volume": 1250}],
            "M15": [],
            "H1": [],
        }
    }

    msg = build_user_message(account, positions, market_data, all_smc, all_candles)
    print(f"  Prompt length: {len(msg)} chars")
    print(f"  Contains account: {'equity' in msg}")
    print(f"  Contains M5: {'M5' in msg}")
    print(f"  Contains M15: {'M15' in msg}")
    print(f"  Contains H1: {'H1' in msg}")
    print(f"  Contains SMC: {'Order Block' in msg or 'SMC' in msg}")
    print(f"  Contains candles: {'O=' in msg}")

    session = get_current_session()
    print(f"  Current session: {session}")

    # 检查 System Prompt
    assert "Scalp" in SYSTEM_PROMPT, "Should mention Scalp"
    assert "SMC" in SYSTEM_PROMPT, "Should mention SMC"
    assert "M5" in SYSTEM_PROMPT, "Should mention M5"
    assert "Order Block" in SYSTEM_PROMPT, "Should mention Order Block"
    assert "Fair Value Gap" in SYSTEM_PROMPT, "Should mention Fair Value Gap"

    print("  OK")


def test_risk_manager():
    """测试风控管理"""
    print("=" * 60)
    print("[Test] Risk manager...")
    import config
    from risk_manager import RiskManager

    risk_mgr = RiskManager(config)
    account = {"equity": 10000, "balance": 10000, "free_margin": 9000}
    positions = []
    symbol_infos = {
        "XAUUSD": {"point": 0.01, "volume_step": 0.01, "trade_contract_size": 100}
    }

    signals = [
        {
            "symbol": "XAUUSD",
            "action": "BUY",
            "entry_type": "limit",
            "entry_price": 3230.5,
            "stop_loss": 3225.0,
            "take_profit": 3242.0,
            "lot_size": 0.05,
            "sl_pips": 55,
            "tp_pips": 115,
            "rr_ratio": 2.09,
            "confidence": 0.78,
            "reason_codes": ["M15_BULLISH_OB"],
            "invalidation": [],
            "ttl_minutes": 30,
        },
    ]

    filtered, reason = risk_mgr.filter_signals(signals, account, positions, symbol_infos)
    print(f"  Input signals: {len(signals)}")
    print(f"  Filtered signals: {len(filtered)}")
    print(f"  Reason: {reason}")

    # 批量去重测试
    dup_signals = signals + [signals[0].copy()]
    filtered2, _ = risk_mgr.filter_signals(dup_signals, account, positions, symbol_infos)
    print(f"  Dedup test: {len(dup_signals)} -> {len(filtered2)} (should be 1)")
    assert len(filtered2) == 1, "Batch dedup should keep only 1"

    print("  OK")


def test_ai_json_parse():
    """测试 AI JSON 解析鲁棒性"""
    print("=" * 60)
    print("[Test] AI JSON parsing...")
    from ai_client import MiMoClient

    client = MiMoClient("test", "http://localhost", "test")

    # 测试直接 JSON
    ok, data, err = client.parse_json_response('{"market_analysis": {"regime": "trending_up"}}')
    print(f"  Direct JSON: ok={ok}")
    assert ok

    # 测试 markdown 包裹
    ok, data, err = client.parse_json_response('```json\n{"market_analysis": {"regime": "ranging"}}\n```')
    print(f"  Markdown JSON: ok={ok}")
    assert ok

    # 测试带前后文字
    ok, data, err = client.parse_json_response('Analysis result:\n{"market_analysis": {"regime": "volatile"}}\nEnd.')
    print(f"  With text: ok={ok}")
    assert ok

    # 测试带尾部逗号
    ok, data, err = client.parse_json_response('{"market_analysis": {"regime": "trending_up",},}')
    print(f"  Trailing comma: ok={ok}")
    assert ok

    # 测试无效内容
    ok, data, err = client.parse_json_response("This is not JSON")
    print(f"  Invalid content: ok={ok}, error present={err is not None}")
    assert not ok

    print("  OK")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  AI + MT5 Trading System v2 - Module Tests")
    print("  M5 Entry / M15 Structure / H1 Trend + SMC")
    print("=" * 60)

    test_config()
    test_indicators()
    test_smc_detection()
    test_signal_parser()
    test_prompt_builder()
    test_risk_manager()
    test_ai_json_parse()

    print("\n" + "=" * 60)
    print("  All tests PASSED!")
    print("=" * 60)
