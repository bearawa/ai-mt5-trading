# -*- coding: utf-8 -*-
"""
Prompt 构建模块 - 将市场数据格式化为 AI prompt 文本
v2: M5 入场 + M15/H1 趋势结构分析 + SMC
"""

from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)

CST = timezone(timedelta(hours=8))


# ==================== System Prompt ====================
SYSTEM_PROMPT = """你是资深 Scalp/Intraday 交易分析师，结合价格行为、Smart Money Concepts (SMC)、多时间框架进行交易决策。

## 时间框架分工
- H1: 主趋势方向 + 关键支撑阻力
- M15: 中期趋势结构 + SMC 结构识别（OB/FVG/BOS/CHoCH）
- M5: 入场触发 + K 线形态 + 短期价格行为

## 5 阶段分析流程

### 阶段 1: H1 主趋势判断
- 趋势方向：EMA20/EMA50 关系 + 价格结构（HH/HL 或 LH/LL）
- 趋势强度：ADX > 25 = 强趋势
- 关键价位：H1 支撑阻力位（前高前低、整数关口）
- Bias：bullish / bearish / neutral

### 阶段 2: M15 SMC 结构识别
- Order Block (OB): 最近的机构订单聚集区
  * Bullish OB: 大阳线前的回调低点区域
  * Bearish OB: 大阴线前的反弹高点区域
- Fair Value Gap (FVG): 公允价值缺口
  * Bullish FVG: 第1根高点 < 第3根低点
  * Bearish FVG: 第1根低点 > 第3根高点
- Break of Structure (BOS): 趋势延续信号
- Change of Character (CHoCH): 趋势转变信号
- Liquidity Sweep: 假突破扫荡后反转

### 阶段 3: M5 入场条件（必须全部满足）
- 方向与 H1 Bias 一致（或 Neutral 时可双向）
- 价格在 M15 SMC 结构附近（OB/FVG 区域）
- M5 出入场触发信号：
  * 趋势市场：EMA9/EMA20 回调 + RSI 40-60 区间
  * 震荡市场：BB 边界 + RSI 超买超卖
  * 突破市场：关键位突破 + 成交量确认
- 至少 2 个技术指标确认
- 无高反转风险

### 阶段 4: 风险评估
- 反转风险检查（Divergence/Exhaustion/Rejection）
- 盈亏比计算（>= 1:1.5）
- 止损基于 ATR 动态计算

### 阶段 5: 输出交易决策
- 严格 JSON 格式

## 反转风险评估（硬性过滤器）
- RSI 背离：价格新高/新低但 RSI 未确认
- 疲劳检查：连续 3+ 根同向大 K 线无回调
- K 线反转：锤子线/射击之星/吞没形态

## 输出格式（严格 JSON）

你必须且只输出以下 JSON 格式，不要输出任何其他文字：

{
  "market_analysis": {
    "regime": "trending_up|trending_down|ranging|volatile",
    "h1_bias": "bullish|bearish|neutral",
    "m15_structure": "描述 M15 SMC 结构",
    "m5_setup": "描述 M5 入场设置",
    "confidence": 0.0到1.0
  },
  "smc_structures": {
    "order_blocks": [{"type": "bullish|bearish", "timeframe": "M15|H1", "price_range": [low, high], "status": "fresh|tested|invalidated"}],
    "fair_value_gaps": [{"type": "bullish|bearish", "timeframe": "M15|H1", "price_range": [low, high], "status": "open|filled|partial"}],
    "structure_breaks": [{"type": "BOS|CHoCH", "direction": "bullish|bearish", "timeframe": "M15|H1", "price": 0.0}]
  },
  "signals": [{
    "symbol": "品种",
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
    "reason_codes": ["M15_BULLISH_OB", "M5_EMA_PULLBACK", "RSI_SUPPORT"],
    "invalidation": ["价格跌破 OB 下沿", "RSI 跌破 30"],
    "ttl_minutes": 30
  }],
  "risk_assessment": {
    "reversal_risk": "low|medium|high",
    "reversal_reasons": ["RSI 顶背离", "连续大阳无回调"],
    "confluence_score": 0到10,
    "htf_alignment": true,
    "risk_alert": "风险提示或null"
  }
}

## 重要原则
1. 宁可错过，不可做错
2. 连续亏损2次后，降低仓位50%
3. 顺势交易优先于逆势交易
4. 如果数据不足或市场不清晰，输出空的 signals 数组
5. 每个信号必须有 reason_codes 和 invalidation
6. 盈亏比 >= 1:1.5，否则不开仓
7. 可以同时对多个品种给出信号，每个品种独立分析"""


def format_positions(positions):
    """格式化当前持仓信息"""
    if not positions:
        return "无持仓"

    lines = []
    for pos in positions:
        lines.append(
            f"- {pos['symbol']} {pos['type']} {pos['volume']}手 "
            f"| 开仓价: {pos['open_price']} | 当前价: {pos['current_price']} "
            f"| SL: {pos['stop_loss']} | TP: {pos['take_profit']} "
            f"| 浮盈: {pos['profit']:.2f} | 开仓时间: {pos['open_time']}"
        )
    return "\n".join(lines)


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


def format_market_data(all_data, all_smc, all_candles):
    """格式化所有品种的市场数据"""
    sections = []
    for symbol in all_data:
        section = f"### {symbol}\n"
        for tf_name in ["H1", "M15", "M5"]:
            summary = all_data.get(symbol, {}).get(tf_name, {})
            smc = all_smc.get(symbol, {}).get(tf_name, {})
            candles = all_candles.get(symbol, {}).get(tf_name, [])
            section += format_single_timeframe(tf_name, summary, smc, candles) + "\n"
        sections.append(section)

    return "\n".join(sections)


def build_user_message(account_info, positions, market_data, all_smc, all_candles):
    """
    构建发送给 AI 的用户消息
    """
    now = datetime.now(CST)

    msg = f"""## 当前时间
{now.strftime("%Y-%m-%d %H:%M")} (北京时间)
{now.strftime("%A")}

## 账户状态
- 净值: ${account_info["equity"]:.2f}
- 余额: ${account_info["balance"]:.2f}
- 可用保证金: ${account_info["free_margin"]:.2f}
- 保证金比例: {account_info["margin_level"]:.1f}%
- 浮动盈亏: ${account_info["profit"]:.2f}
- 杠杆: 1:{account_info["leverage"]}
- 货币: {account_info["currency"]}

## 当前持仓 ({len(positions)} 个)
{format_positions(positions)}

## 市场数据 (M5 入场 / M15 结构 / H1 趋势)
{format_market_data(market_data, all_smc, all_candles)}

请基于以上数据对每个品种独立分析，给出交易决策（严格 JSON 格式）。"""
    return msg
