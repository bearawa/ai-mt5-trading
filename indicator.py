# -*- coding: utf-8 -*-
"""
技术指标计算模块 - 基于 pandas 计算常用技术指标
包含 SMC (Smart Money Concepts) 结构检测
"""

import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


# ==================== 传统技术指标 ====================

def calc_sma(series, period):
    """简单移动平均线"""
    return series.rolling(window=period).mean()


def calc_ema(series, period):
    """指数移动平均线"""
    return series.ewm(span=period, adjust=False).mean()


def calc_rsi(series, period=14):
    """相对强弱指标 RSI"""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def calc_macd(series, fast=12, slow=26, signal=9):
    """MACD 指标"""
    ema_fast = calc_ema(series, fast)
    ema_slow = calc_ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = calc_ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def calc_atr(high, low, close, period=14):
    """平均真实波幅 ATR"""
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(span=period, adjust=False).mean()
    return atr


def calc_adx(high, low, close, period=14):
    """平均方向指数 ADX"""
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)
    atr = calc_atr(high, low, close, period)
    plus_di = 100 * calc_ema(plus_dm, period) / atr
    minus_di = 100 * calc_ema(minus_dm, period) / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    adx = calc_ema(dx, period)
    return adx, plus_di, minus_di


def calc_bollinger(series, period=20, std_dev=2):
    """布林带"""
    mid = calc_sma(series, period)
    std = series.rolling(window=period).std()
    upper = mid + std_dev * std
    lower = mid - std_dev * std
    return upper, mid, lower


def calc_stochastic(high, low, close, k_period=14, d_period=3):
    """随机指标 KD"""
    lowest_low = low.rolling(window=k_period).min()
    highest_high = high.rolling(window=k_period).max()
    k = 100 * (close - lowest_low) / (highest_high - lowest_low)
    d = k.rolling(window=d_period).mean()
    return k, d


def calc_all_indicators(df):
    """
    计算所有技术指标，返回包含指标列的 DataFrame
    输入 df 需包含: Open, High, Low, Close, Volume
    """
    if df is None or len(df) < 26:
        logger.warning("数据不足，无法计算指标")
        return df

    result = df.copy()

    # 移动平均线
    result["EMA_9"] = calc_ema(df["Close"], 9)
    result["EMA_20"] = calc_ema(df["Close"], 20)
    result["EMA_50"] = calc_ema(df["Close"], 50)
    result["SMA_20"] = calc_sma(df["Close"], 20)
    result["SMA_50"] = calc_sma(df["Close"], 50)

    # RSI
    result["RSI_14"] = calc_rsi(df["Close"], 14)

    # MACD
    result["MACD"], result["MACD_Signal"], result["MACD_Hist"] = calc_macd(df["Close"])

    # ATR
    result["ATR_14"] = calc_atr(df["High"], df["Low"], df["Close"], 14)

    # ADX
    result["ADX"], result["Plus_DI"], result["Minus_DI"] = calc_adx(df["High"], df["Low"], df["Close"])

    # 布林带
    result["BB_Upper"], result["BB_Mid"], result["BB_Lower"] = calc_bollinger(df["Close"])

    # 随机指标
    result["Stoch_K"], result["Stoch_D"] = calc_stochastic(df["High"], df["Low"], df["Close"])

    return result


def get_indicator_summary(df):
    """
    从带指标的 DataFrame 提取最新指标摘要（用于 prompt）
    返回 dict
    """
    if df is None or len(df) == 0:
        return {}

    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last

    summary = {
        "close": round(last["Close"], 5),
        "open": round(last["Open"], 5),
        "high": round(last["High"], 5),
        "low": round(last["Low"], 5),
        "volume": int(last["Volume"]) if "Volume" in last.index else 0,
    }

    if "EMA_9" in last.index and not pd.isna(last["EMA_9"]):
        summary["EMA_9"] = round(last["EMA_9"], 5)
        summary["EMA_20"] = round(last["EMA_20"], 5)
        summary["EMA_50"] = round(last["EMA_50"], 5)
        summary["SMA_20"] = round(last["SMA_20"], 5)
        summary["SMA_50"] = round(last["SMA_50"], 5)
        summary["RSI_14"] = round(last["RSI_14"], 2)
        summary["MACD"] = round(last["MACD"], 6)
        summary["MACD_Signal"] = round(last["MACD_Signal"], 6)
        summary["MACD_Hist"] = round(last["MACD_Hist"], 6)
        summary["MACD_direction"] = "up" if last["MACD_Hist"] > prev["MACD_Hist"] else "down"
        summary["ATR_14"] = round(last["ATR_14"], 5)
        summary["ADX"] = round(last["ADX"], 2)
        summary["Plus_DI"] = round(last["Plus_DI"], 2)
        summary["Minus_DI"] = round(last["Minus_DI"], 2)
        summary["BB_Upper"] = round(last["BB_Upper"], 5)
        summary["BB_Mid"] = round(last["BB_Mid"], 5)
        summary["BB_Lower"] = round(last["BB_Lower"], 5)
        summary["Stoch_K"] = round(last["Stoch_K"], 2)
        summary["Stoch_D"] = round(last["Stoch_D"], 2)

        # 趋势判断辅助
        summary["price_vs_ema9"] = "above" if last["Close"] > last["EMA_9"] else "below"
        summary["price_vs_ema20"] = "above" if last["Close"] > last["EMA_20"] else "below"
        summary["price_vs_ema50"] = "above" if last["Close"] > last["EMA_50"] else "below"
        summary["ema9_vs_ema20"] = "bullish" if last["EMA_9"] > last["EMA_20"] else "bearish"
        summary["ema20_vs_ema50"] = "bullish" if last["EMA_20"] > last["EMA_50"] else "bearish"
        summary["adx_strength"] = "strong" if last["ADX"] > 25 else "weak"
        summary["RSI_zone"] = (
            "overbought" if last["RSI_14"] > 70 else
            "oversold" if last["RSI_14"] < 30 else
            "neutral"
        )

    return summary


def get_recent_candles(df, count=5):
    """
    提取最近 N 根 K 线的 OHLCV 数据
    返回: list of dict
    """
    if df is None or len(df) == 0:
        return []

    recent = df.tail(count)
    candles = []
    for idx, row in recent.iterrows():
        candle = {
            "time": str(row.get("time", idx)),
            "open": round(row["Open"], 5),
            "high": round(row["High"], 5),
            "low": round(row["Low"], 5),
            "close": round(row["Close"], 5),
            "volume": int(row.get("Volume", 0)),
        }
        candles.append(candle)

    return candles


# ==================== SMC (Smart Money Concepts) 检测 ====================

def detect_order_blocks(df, lookback=20, atr_multiplier=1.5):
    """
    识别 Order Block
    - Bullish OB: 大阳线（实体 > atr_multiplier * ATR）前的回调低点区域
    - Bearish OB: 大阴线（实体 > atr_multiplier * ATR）前的反弹高点区域
    返回: [{"type": "bullish|bearish", "high": float, "low": float, "index": int, "status": "fresh|tested"}, ...]
    """
    if df is None or len(df) < lookback + 5:
        return []

    obs = []
    atr = calc_atr(df["High"], df["Low"], df["Close"], 14)
    body = (df["Close"] - df["Open"]).abs()

    # 只检查最近 lookback 根 K 线
    start = max(2, len(df) - lookback)

    for i in range(start, len(df)):
        current_body = body.iloc[i]
        current_atr = atr.iloc[i]

        if pd.isna(current_atr) or current_atr == 0:
            continue

        # 大阳线 - Bullish OB
        if df["Close"].iloc[i] > df["Open"].iloc[i] and current_body > atr_multiplier * current_atr:
            # 找前面的回调低点作为 OB 区域
            ob_low = df["Low"].iloc[max(0, i-3):i].min()
            ob_high = df["Open"].iloc[i]  # 大阳线开盘价作为 OB 上沿
            if ob_high > ob_low:
                # 检查是否被测试过
                tested = False
                for j in range(i+1, len(df)):
                    if df["Low"].iloc[j] <= ob_high:
                        tested = True
                        break
                obs.append({
                    "type": "bullish",
                    "high": round(ob_high, 5),
                    "low": round(ob_low, 5),
                    "index": i,
                    "status": "tested" if tested else "fresh"
                })

        # 大阴线 - Bearish OB
        elif df["Close"].iloc[i] < df["Open"].iloc[i] and current_body > atr_multiplier * current_atr:
            ob_high = df["High"].iloc[max(0, i-3):i].max()
            ob_low = df["Open"].iloc[i]  # 大阴线开盘价作为 OB 下沿
            if ob_high > ob_low:
                tested = False
                for j in range(i+1, len(df)):
                    if df["High"].iloc[j] >= ob_low:
                        tested = True
                        break
                obs.append({
                    "type": "bearish",
                    "high": round(ob_high, 5),
                    "low": round(ob_low, 5),
                    "index": i,
                    "status": "tested" if tested else "fresh"
                })

    # 只保留最近的 5 个 OB
    return obs[-5:]


def detect_fvg(df, lookback=20):
    """
    识别 Fair Value Gap (公允价值缺口)
    - Bullish FVG: candle[i-1].high < candle[i+1].low (中间有缺口)
    - Bearish FVG: candle[i-1].low > candle[i+1].high (中间有缺口)
    返回: [{"type": "bullish|bearish", "high": float, "low": float, "index": int, "status": "open|filled|partial"}, ...]
    """
    if df is None or len(df) < lookback + 3:
        return []

    fvgs = []
    start = max(1, len(df) - lookback)

    for i in range(start, len(df) - 1):
        prev_high = df["High"].iloc[i-1]
        prev_low = df["Low"].iloc[i-1]
        next_high = df["High"].iloc[i+1]
        next_low = df["Low"].iloc[i+1]

        # Bullish FVG: 前一根高点 < 后一根低点
        if prev_high < next_low:
            fvg_low = prev_high
            fvg_high = next_low
            # 检查填充状态
            filled = False
            partial = False
            for j in range(i+2, len(df)):
                if df["Low"].iloc[j] <= fvg_low:
                    filled = True
                    break
                elif df["Low"].iloc[j] <= fvg_high:
                    partial = True
            status = "filled" if filled else ("partial" if partial else "open")
            fvgs.append({
                "type": "bullish",
                "high": round(fvg_high, 5),
                "low": round(fvg_low, 5),
                "index": i,
                "status": status
            })

        # Bearish FVG: 前一根低点 > 后一根高点
        elif prev_low > next_high:
            fvg_high = prev_low
            fvg_low = next_high
            filled = False
            partial = False
            for j in range(i+2, len(df)):
                if df["High"].iloc[j] >= fvg_high:
                    filled = True
                    break
                elif df["High"].iloc[j] >= fvg_low:
                    partial = True
            status = "filled" if filled else ("partial" if partial else "open")
            fvgs.append({
                "type": "bearish",
                "high": round(fvg_high, 5),
                "low": round(fvg_low, 5),
                "index": i,
                "status": status
            })

    return fvgs[-5:]  # 只保留最近 5 个


def detect_bos_choch(df, lookback=50):
    """
    识别 BOS (Break of Structure) 和 CHoCH (Change of Character)
    - BOS: 顺势突破前高/前低（趋势延续）
    - CHoCH: 逆势突破前高/前低（趋势转变）
    返回: [{"type": "BOS|CHoCH", "direction": "bullish|bearish", "price": float, "index": int}, ...]
    """
    if df is None or len(df) < lookback + 10:
        return []

    breaks = []
    closes = df["Close"].values
    highs = df["High"].values
    lows = df["Low"].values

    # 找到近期的摆动高点和低点
    swing_highs = []
    swing_lows = []

    start = max(3, len(df) - lookback)
    for i in range(start, len(df) - 2):
        # 摆动高点: 比左右两边都高
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            swing_highs.append((i, highs[i]))
        # 摆动低点: 比左右两边都低
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            swing_lows.append((i, lows[i]))

    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return []

    # 分析最近的价格行为
    last_idx = len(df) - 1
    last_close = closes[last_idx]

    # 检查是否突破最近的摆动高点
    for sh_idx, sh_price in reversed(swing_highs):
        if last_idx > sh_idx and last_close > sh_price:
            # 判断是 BOS 还是 CHoCH
            # 如果之前的趋势是下跌，突破前高是 CHoCH
            # 如果之前的趋势是上涨，突破前高是 BOS
            is_uptrend = closes[sh_idx] > closes[max(0, sh_idx-20)]
            break_type = "BOS" if is_uptrend else "CHoCH"
            breaks.append({
                "type": break_type,
                "direction": "bullish",
                "price": round(float(sh_price), 5),
                "index": sh_idx
            })
            break

    # 检查是否突破最近的摆动低点
    for sl_idx, sl_price in reversed(swing_lows):
        if last_idx > sl_idx and last_close < sl_price:
            is_downtrend = closes[sl_idx] < closes[max(0, sl_idx-20)]
            break_type = "BOS" if is_downtrend else "CHoCH"
            breaks.append({
                "type": break_type,
                "direction": "bearish",
                "price": round(float(sl_price), 5),
                "index": sl_idx
            })
            break

    return breaks[-3:]


def detect_liquidity_sweep(df, lookback=20):
    """
    识别流动性扫荡（假突破后反转）
    - 突破前高/前低后收盘回来
    返回: [{"direction": "bullish|bearish", "swept_level": float, "reversal_candle_index": int}, ...]
    """
    if df is None or len(df) < lookback + 5:
        return []

    sweeps = []
    start = max(5, len(df) - lookback)

    for i in range(start, len(df)):
        # 找前面的高点和低点
        lookback_high = df["High"].iloc[max(0, i-10):i].max()
        lookback_low = df["Low"].iloc[max(0, i-10):i].min()

        # Bullish sweep: 假突破低点后收盘回来
        if df["Low"].iloc[i] < lookback_low and df["Close"].iloc[i] > lookback_low:
            sweeps.append({
                "direction": "bullish",
                "swept_level": round(float(lookback_low), 5),
                "reversal_candle_index": i
            })

        # Bearish sweep: 假突破高点后收盘回来
        elif df["High"].iloc[i] > lookback_high and df["Close"].iloc[i] < lookback_high:
            sweeps.append({
                "direction": "bearish",
                "swept_level": round(float(lookback_high), 5),
                "reversal_candle_index": i
            })

    return sweeps[-3:]

# ==================== 增强 SMC 检测 ====================

def _calc_ob_strength(df, ob_index, direction):
    """计算 Order Block 强度评分 (0-10)"""
    if ob_index < 0 or ob_index >= len(df):
        return 0
    score = 0
    body = abs(df["Close"].iloc[ob_index] - df["Open"].iloc[ob_index])
    atr = calc_atr(df["High"], df["Low"], df["Close"], 14)
    current_atr = atr.iloc[ob_index] if not pd.isna(atr.iloc[ob_index]) else 0
    if current_atr > 0:
        body_ratio = body / current_atr
        score += min(5, int(body_ratio * 2))  # K线实体越大分越高
    # 成交量加分
    vol = df["Volume"].iloc[ob_index] if "Volume" in df.columns else 0
    avg_vol = df["Volume"].iloc[max(0, ob_index-20):ob_index].mean() if "Volume" in df.columns else 0
    if avg_vol > 0 and vol > avg_vol * 1.5:
        score += 3
    elif avg_vol > 0 and vol > avg_vol:
        score += 1
    # 前后有连续同向K线加分
    if direction == "bullish" and ob_index > 0:
        if df["Close"].iloc[ob_index-1] < df["Open"].iloc[ob_index-1]:
            score += 2  # 前面有阴线回调
    elif direction == "bearish" and ob_index > 0:
        if df["Close"].iloc[ob_index-1] > df["Open"].iloc[ob_index-1]:
            score += 2  # 前面有阳线反弹
    return min(10, score)


def detect_order_blocks(df, lookback=20, atr_multiplier=1.5):
    """
    增强版 Order Block 检测
    新增：strength 强度评分, mitigation 检测
    """
    if df is None or len(df) < lookback + 5:
        return []

    obs = []
    atr = calc_atr(df["High"], df["Low"], df["Close"], 14)
    body = (df["Close"] - df["Open"]).abs()

    start = max(2, len(df) - lookback)

    for i in range(start, len(df)):
        current_body = body.iloc[i]
        current_atr = atr.iloc[i]

        if pd.isna(current_atr) or current_atr == 0:
            continue

        # Bullish OB
        if df["Close"].iloc[i] > df["Open"].iloc[i] and current_body > atr_multiplier * current_atr:
            ob_low = df["Low"].iloc[max(0, i-3):i].min()
            ob_high = df["Open"].iloc[i]
            if ob_high > ob_low:
                tested = False
                invalidated = False
                for j in range(i+1, len(df)):
                    if df["Low"].iloc[j] <= ob_high and df["Low"].iloc[j] >= ob_low:
                        tested = True
                    if df["Close"].iloc[j] < ob_low:
                        invalidated = True
                        break
                status = "invalidated" if invalidated else ("tested" if tested else "fresh")
                obs.append({
                    "type": "bullish",
                    "high": round(ob_high, 5),
                    "low": round(ob_low, 5),
                    "index": i,
                    "status": status,
                    "strength": _calc_ob_strength(df, i, "bullish"),
                })

        # Bearish OB
        elif df["Close"].iloc[i] < df["Open"].iloc[i] and current_body > atr_multiplier * current_atr:
            ob_high = df["High"].iloc[max(0, i-3):i].max()
            ob_low = df["Open"].iloc[i]
            if ob_high > ob_low:
                tested = False
                invalidated = False
                for j in range(i+1, len(df)):
                    if df["High"].iloc[j] >= ob_low and df["High"].iloc[j] <= ob_high:
                        tested = True
                    if df["Close"].iloc[j] > ob_high:
                        invalidated = True
                        break
                status = "invalidated" if invalidated else ("tested" if tested else "fresh")
                obs.append({
                    "type": "bearish",
                    "high": round(ob_high, 5),
                    "low": round(ob_low, 5),
                    "index": i,
                    "status": status,
                    "strength": _calc_ob_strength(df, i, "bearish"),
                })

    # 优先保留 fresh 和高 strength 的 OB
    obs.sort(key=lambda x: (0 if x["status"] == "fresh" else 1, -x.get("strength", 0)))
    return obs[:5]


def detect_fvg(df, lookback=20):
    """
    增强版 FVG 检测
    新增：gap_size (缺口大小), partial_fill_pct (部分填充比例)
    """
    if df is None or len(df) < lookback + 3:
        return []

    fvgs = []
    start = max(1, len(df) - lookback)

    for i in range(start, len(df) - 1):
        prev_high = df["High"].iloc[i-1]
        prev_low = df["Low"].iloc[i-1]
        next_high = df["High"].iloc[i+1]
        next_low = df["Low"].iloc[i+1]

        # Bullish FVG
        if prev_high < next_low:
            fvg_low = prev_high
            fvg_high = next_low
            gap_size = fvg_high - fvg_low
            filled = False
            partial = False
            partial_fill_pct = 0.0
            for j in range(i+2, len(df)):
                if df["Low"].iloc[j] <= fvg_low:
                    filled = True
                    partial_fill_pct = 1.0
                    break
                elif df["Low"].iloc[j] <= fvg_high:
                    partial = True
                    fill_ratio = (fvg_high - df["Low"].iloc[j]) / gap_size if gap_size > 0 else 0
                    partial_fill_pct = max(partial_fill_pct, fill_ratio)
            status = "filled" if filled else ("partial" if partial else "open")
            fvgs.append({
                "type": "bullish",
                "high": round(fvg_high, 5),
                "low": round(fvg_low, 5),
                "index": i,
                "status": status,
                "gap_size": round(gap_size, 5),
                "partial_fill_pct": round(partial_fill_pct, 2),
            })

        # Bearish FVG
        elif prev_low > next_high:
            fvg_high = prev_low
            fvg_low = next_high
            gap_size = fvg_high - fvg_low
            filled = False
            partial = False
            partial_fill_pct = 0.0
            for j in range(i+2, len(df)):
                if df["High"].iloc[j] >= fvg_high:
                    filled = True
                    partial_fill_pct = 1.0
                    break
                elif df["High"].iloc[j] >= fvg_low:
                    partial = True
                    fill_ratio = (df["High"].iloc[j] - fvg_low) / gap_size if gap_size > 0 else 0
                    partial_fill_pct = max(partial_fill_pct, fill_ratio)
            status = "filled" if filled else ("partial" if partial else "open")
            fvgs.append({
                "type": "bearish",
                "high": round(fvg_high, 5),
                "low": round(fvg_low, 5),
                "index": i,
                "status": status,
                "gap_size": round(gap_size, 5),
                "partial_fill_pct": round(partial_fill_pct, 2),
            })

    # 优先保留 open 和 partial 的 FVG
    fvgs.sort(key=lambda x: (0 if x["status"] == "open" else (1 if x["status"] == "partial" else 2)))
    return fvgs[:5]


def detect_bos_choch(df, lookback=50):
    """
    增强版 BOS/CHoCH 检测
    新增：strength 评分（基于突破幅度和成交量）
    """
    if df is None or len(df) < lookback + 10:
        return []

    breaks = []
    closes = df["Close"].values
    highs = df["High"].values
    lows = df["Low"].values

    swing_highs = []
    swing_lows = []

    start = max(3, len(df) - lookback)
    for i in range(start, len(df) - 2):
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            swing_highs.append((i, highs[i]))
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            swing_lows.append((i, lows[i]))

    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return []

    last_idx = len(df) - 1
    last_close = closes[last_idx]

    # 检查突破摆动高点
    for sh_idx, sh_price in reversed(swing_highs):
        if last_idx > sh_idx and last_close > sh_price:
            is_uptrend = closes[sh_idx] > closes[max(0, sh_idx-20)]
            break_type = "BOS" if is_uptrend else "CHoCH"
            # 强度：突破幅度 / ATR
            atr_val = calc_atr(df["High"], df["Low"], df["Close"], 14).iloc[last_idx]
            breakout_pct = (last_close - sh_price) / atr_val if atr_val > 0 else 0
            strength = min(10, int(breakout_pct * 5) + 3)
            breaks.append({
                "type": break_type,
                "direction": "bullish",
                "price": round(float(sh_price), 5),
                "index": sh_idx,
                "strength": strength,
            })
            break

    # 检查突破摆动低点
    for sl_idx, sl_price in reversed(swing_lows):
        if last_idx > sl_idx and last_close < sl_price:
            is_downtrend = closes[sl_idx] < closes[max(0, sl_idx-20)]
            break_type = "BOS" if is_downtrend else "CHoCH"
            atr_val = calc_atr(df["High"], df["Low"], df["Close"], 14).iloc[last_idx]
            breakout_pct = (sl_price - last_close) / atr_val if atr_val > 0 else 0
            strength = min(10, int(breakout_pct * 5) + 3)
            breaks.append({
                "type": break_type,
                "direction": "bearish",
                "price": round(float(sl_price), 5),
                "index": sl_idx,
                "strength": strength,
            })
            break

    return breaks[-3:]


def detect_liquidity_sweep(df, lookback=20):
    """流动性扫荡检测（保持原有逻辑）"""
    if df is None or len(df) < lookback + 5:
        return []

    sweeps = []
    start = max(5, len(df) - lookback)

    for i in range(start, len(df)):
        lookback_high = df["High"].iloc[max(0, i-10):i].max()
        lookback_low = df["Low"].iloc[max(0, i-10):i].min()

        if df["Low"].iloc[i] < lookback_low and df["Close"].iloc[i] > lookback_low:
            sweeps.append({
                "direction": "bullish",
                "swept_level": round(float(lookback_low), 5),
                "reversal_candle_index": i
            })
        elif df["High"].iloc[i] > lookback_high and df["Close"].iloc[i] < lookback_high:
            sweeps.append({
                "direction": "bearish",
                "swept_level": round(float(lookback_high), 5),
                "reversal_candle_index": i
            })

    return sweeps[-3:]


# ==================== K 线形态检测 ====================

def detect_pin_bar(df, lookback=10):
    """
    检测 Pin Bar（锤子线/射击之星）
    - Hammer（锤子线）：下影线 >= 实体 2 倍，上影线很短，看涨
    - Shooting Star（射击之星）：上影线 >= 实体 2 倍，下影线很短，看跌
    返回: [{"type": "bullish|bearish", "pattern": "hammer|shooting_star", "index": int}, ...]
    """
    if df is None or len(df) < lookback + 2:
        return []

    patterns = []
    start = max(1, len(df) - lookback)

    for i in range(start, len(df)):
        o = df["Open"].iloc[i]
        h = df["High"].iloc[i]
        l = df["Low"].iloc[i]
        c = df["Close"].iloc[i]

        body = abs(c - o)
        total_range = h - l
        if total_range == 0 or body == 0:
            continue

        upper_shadow = h - max(o, c)
        lower_shadow = min(o, c) - l

        # Hammer: 下影线长，上影线短
        if lower_shadow >= body * 2 and upper_shadow <= body * 0.5 and body > total_range * 0.1:
            patterns.append({
                "type": "bullish",
                "pattern": "hammer",
                "index": i,
            })

        # Shooting Star: 上影线长，下影线短
        elif upper_shadow >= body * 2 and lower_shadow <= body * 0.5 and body > total_range * 0.1:
            patterns.append({
                "type": "bearish",
                "pattern": "shooting_star",
                "index": i,
            })

    return patterns[-3:]


def detect_engulfing(df, lookback=10):
    """
    检测吞没形态（Engulfing Pattern）
    - Bullish Engulfing: 前一根阴线被当前阳线完全吞没
    - Bearish Engulfing: 前一根阳线被当前阴线完全吞没
    返回: [{"type": "bullish|bearish", "pattern": "engulfing", "index": int}, ...]
    """
    if df is None or len(df) < lookback + 2:
        return []

    patterns = []
    start = max(1, len(df) - lookback)

    for i in range(start, len(df)):
        prev_o = df["Open"].iloc[i-1]
        prev_c = df["Close"].iloc[i-1]
        curr_o = df["Open"].iloc[i]
        curr_c = df["Close"].iloc[i]

        # Bullish Engulfing: 前阴后阳，当前实体完全包住前一根
        if prev_c < prev_o and curr_c > curr_o:
            if curr_o <= prev_c and curr_c >= prev_o:
                patterns.append({
                    "type": "bullish",
                    "pattern": "engulfing",
                    "index": i,
                })

        # Bearish Engulfing: 前阳后阴，当前实体完全包住前一根
        elif prev_c > prev_o and curr_c < curr_o:
            if curr_o >= prev_c and curr_c <= prev_o:
                patterns.append({
                    "type": "bearish",
                    "pattern": "engulfing",
                    "index": i,
                })

    return patterns[-3:]


def detect_inside_bar(df, lookback=10):
    """
    检测 Inside Bar（内包线）
    - 当前 K 线的高低点完全在前一根 K 线范围内
    - 突破方向待定，需要后续 K 线确认
    返回: [{"type": "neutral", "pattern": "inside_bar", "index": int, "breakout_direction": "up|down|null"}, ...]
    """
    if df is None or len(df) < lookback + 2:
        return []

    patterns = []
    start = max(1, len(df) - lookback)

    for i in range(start, len(df)):
        prev_h = df["High"].iloc[i-1]
        prev_l = df["Low"].iloc[i-1]
        curr_h = df["High"].iloc[i]
        curr_l = df["Low"].iloc[i]

        # Inside Bar: 当前高低点在前一根范围内
        if curr_h <= prev_h and curr_l >= prev_l:
            # 检查后续是否突破
            breakout = None
            if i + 1 < len(df):
                next_h = df["High"].iloc[i+1]
                next_l = df["Low"].iloc[i+1]
                if next_h > prev_h:
                    breakout = "up"
                elif next_l < prev_l:
                    breakout = "down"

            patterns.append({
                "type": "neutral",
                "pattern": "inside_bar",
                "index": i,
                "breakout_direction": breakout,
                "mother_high": round(prev_h, 5),
                "mother_low": round(prev_l, 5),
            })

    return patterns[-3:]


def get_smc_summary(df):
    """
    汇总单个时间框架的 SMC 结构（增强版）
    """
    if df is None or len(df) < 20:
        return {"order_blocks": [], "fair_value_gaps": [], "structure_breaks": [], "liquidity_sweeps": []}

    return {
        "order_blocks": detect_order_blocks(df, lookback=20),
        "fair_value_gaps": detect_fvg(df, lookback=20),
        "structure_breaks": detect_bos_choch(df, lookback=50),
        "liquidity_sweeps": detect_liquidity_sweep(df, lookback=20),
    }


def get_candlestick_patterns(df, lookback=10):
    """
    汇总所有 K 线形态检测结果
    """
    if df is None or len(df) < lookback + 2:
        return []

    patterns = []
    patterns.extend(detect_pin_bar(df, lookback))
    patterns.extend(detect_engulfing(df, lookback))
    patterns.extend(detect_inside_bar(df, lookback))

    return patterns
