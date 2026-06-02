# -*- coding: utf-8 -*-
"""
Prompt 构建模块 - 将市场数据格式化为 AI prompt 文本
v4: 每品种独立分析，统一 SMC 策略 Prompt
"""

from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)

CST = timezone(timedelta(hours=8))


# ==================== System Prompt (统一 SMC 策略) ====================
SYSTEM_PROMPT = r"""你是 Scalp 交易分析师，专注 M5/M15 时间框架的 Smart Money Concepts (SMC) 分析。你只分析一个品种，给出该品种的交易决策。

## 分析流程

### 阶段 1: M15 趋势与结构
- 趋势方向：EMA9/EMA20 交叉 + 价格结构（HH/HL 或 LH/LL）
- 趋势强度：ADX > 20 = 有趋势，ADX > 25 = 强趋势
- SMC 结构识别：
  * Order Block (OB): 机构订单聚集区
  * Fair Value Gap (FVG): 公允价值缺口
  * Break of Structure (BOS): 顺势突破前高/前低
  * Change of Character (CHoCH): 逆势突破，趋势转变
  * Liquidity Sweep: 假突破扫荡后反转
- 关键支撑阻力位

### 阶段 2: M5 入场条件（满足 2 个即可触发）
- 价格在 M15 SMC 结构附近（OB/FVG 区域内或刚触碰）
- M5 K 线形态：锤子线/射击之星/吞没/inside bar/pin bar
- M5 EMA 交叉或价格回调到 EMA9/EMA20
- RSI 超买超卖（>70 或 <30）或 RSI 背离
- 成交量放大确认
- MACD 柱状图转向

### 阶段 3: 输出决策
- 盈亏比 >= 1:1
- 置信度 >= 0.6
- 止损基于 M5 近期高低点或 ATR
- 没有明确信号时输出 HOLD

## 输出格式（严格 JSON，不要输出任何其他文字）

{
  "market_analysis": {
    "regime": "trending_up|trending_down|ranging|volatile",
    "m15_structure": "描述 M15 SMC 结构和趋势",
    "m5_setup": "描述 M5 入场设置",
    "confidence": 0.0到1.0
  },
  "smc_structures": {
    "order_blocks": [{"type": "bullish|bearish", "timeframe": "M15|M5", "price_range": [low, high], "status": "fresh|tested|invalidated"}],
    "fair_value_gaps": [{"type": "bullish|bearish", "timeframe": "M15|M5", "price_range": [low, high], "status": "open|filled|partial"}],
    "structure_breaks": [{"type": "BOS|CHoCH", "direction": "bullish|bearish", "timeframe": "M15|M5", "price": 0.0}]
  },
  "signals": [{
    "symbol": "品种代码",
    "action": "BUY|SELL|HOLD|CLOSE",
    "entry_type": "market|limit",
    "entry_price": 0.0,
    "stop_loss": 0.0,
    "take_profit": 0.0,
    "lot_size": 0.0,
    "sl_pips": 0,
    "tp_pips": 0,
    "rr_ratio": 0.0,
    "confidence": 0.0到1.0,
    "reason_codes": ["M15_BULLISH_OB", "M5_PIN_BAR"],
    "invalidation": ["价格跌破 OB 下沿"],
    "ttl_minutes": 30
  }],
  "risk_assessment": {
    "reversal_risk": "low|medium|high",
    "reversal_reasons": ["原因列表"],
    "confluence_score": 0到10,
    "risk_alert": "风险提示或null"
  }
}"""


def format_recent_candles(candles, tf_name):
    """格式化最近 N 根 K 线数据"""
    if not candles:
        return f"  {tf_name} K线数据不可用"

    lines = [f"  {tf_name} 最近 {len(candles)} 根 K 线:"]
    for i, c in enumerate(candles):
        lines.append(
            f"    [{i}] {c['time']}  "
            f"O={c['open']} H={c['high']} L={c['low']} C={c['close']} V={c['volume']}"
        )
    return "\n".join(lines)


def format_smc_structures(smc_data, tf_name):
    """格式化 SMC 结构数据"""
    if not smc_data:
        return f"  {tf_name} SMC: 无数据"

    lines = [f"  {tf_name} SMC 结构:"]

    obs = smc_data.get("order_blocks", [])
    if obs:
        lines.append("    Order Blocks:")
        for ob in obs:
            lines.append(f"      - {ob['type'].upper()} OB: [{ob['low']} - {ob['high']}] ({ob['status']})")

    fvgs = smc_data.get("fair_value_gaps", [])
    if fvgs:
        lines.append("    Fair Value Gaps:")
        for fvg in fvgs:
            lines.append(f"      - {fvg['type'].upper()} FVG: [{fvg['low']} - {fvg['high']}] ({fvg['status']})")

    breaks = smc_data.get("structure_breaks", [])
    if breaks:
        lines.append("    Structure Breaks:")
        for brk in breaks:
            lines.append(f"      - {brk['type']} {brk['direction'].upper()} @ {brk['price']}")

    sweeps = smc_data.get("liquidity_sweeps", [])
    if sweeps:
        lines.append("    Liquidity Sweeps:")
        for sw in sweeps:
            lines.append(f"      - {sw['direction'].upper()} sweep @ {sw['swept_level']}")

    if not obs and not fvgs and not breaks and not sweeps:
        lines.append("    无明显 SMC 结构")

    return "\n".join(lines)


def format_single_timeframe(tf_name, indicator_summary, smc_data, candles):
    """格式化单个时间框架的完整数据"""
    sections = []

    if indicator_summary:
        sections.append(f"  {tf_name} 指标:")
        sections.append(f"    价格: {indicator_summary.get('close', '?')} "
                        f"(O={indicator_summary.get('open', '?')} "
                        f"H={indicator_summary.get('high', '?')} "
                        f"L={indicator_summary.get('low', '?')})")
        if "EMA_9" in indicator_summary:
            sections.append(f"    EMA: 9={indicator_summary['EMA_9']} "
                           f"20={indicator_summary['EMA_20']} "
                           f"50={indicator_summary['EMA_50']} "
                           f"| {indicator_summary.get('ema9_vs_ema20', '?')} "
                           f"| price {indicator_summary.get('price_vs_ema20', '?')} EMA20")
            sections.append(f"    RSI={indicator_summary['RSI_14']} ({indicator_summary.get('RSI_zone', '?')}) "
                           f"| ADX={indicator_summary['ADX']} ({indicator_summary.get('adx_strength', '?')}) "
                           f"| +DI={indicator_summary['Plus_DI']} -DI={indicator_summary['Minus_DI']}")
            sections.append(f"    MACD={indicator_summary['MACD']} "
                           f"Signal={indicator_summary['MACD_Signal']} "
                           f"Hist={indicator_summary['MACD_Hist']} ({indicator_summary.get('MACD_direction', '?')})")
            sections.append(f"    ATR={indicator_summary['ATR_14']} "
                           f"| BB: U={indicator_summary['BB_Upper']} M={indicator_summary['BB_Mid']} L={indicator_summary['BB_Lower']} "
                           f"| KD: K={indicator_summary['Stoch_K']} D={indicator_summary['Stoch_D']}")

    sections.append(format_smc_structures(smc_data, tf_name))
    sections.append(format_recent_candles(candles, tf_name))

    return "\n".join(sections)


def build_symbol_user_message(symbol, symbol_data, smc_data, candles, lot_size):
    """
    构建单品种的 User Message（纯 K 线数据，不带账户状态）

    Args:
        symbol: 品种代码，如 "XAUUSD"
        symbol_data: {tf_name: indicator_summary} 字典
        smc_data: {tf_name: smc_structures} 字典
        candles: {tf_name: [candle_list]} 字典
        lot_size: 该品种的固定手数
    """
    now = datetime.now(CST)

    # 构建 M15 + M5 数据
    sections = []
    for tf_name in ["M15", "M5"]:
        summary = symbol_data.get(tf_name, {})
        smc = smc_data.get(tf_name, {})
        tf_candles = candles.get(tf_name, [])
        sections.append(format_single_timeframe(tf_name, summary, smc, tf_candles))

    market_text = "\n".join(sections)

    msg = f"""## 品种: {symbol}
## 时间: {now.strftime("%Y-%m-%d %H:%M")} (北京时间) {now.strftime("%A")}
## 你的固定手数: {lot_size}

## M15/M5 数据
{market_text}

请分析该品种的交易机会，输出严格 JSON 格式的决策。如果没有明确信号，signals 中输出 action=HOLD。"""
    return msg