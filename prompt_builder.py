# -*- coding: utf-8 -*-
"""
Prompt 构建模块 - 将市场数据格式化为 AI prompt 文本
v3: M5/M15 SMC + 价格行为，无风控限制，高频交易
"""

from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)

CST = timezone(timedelta(hours=8))


# ==================== System Prompt ====================
SYSTEM_PROMPT = r"""你是资深 Scalp 交易分析师，专注 M5/M15 时间框架的 Smart Money Concepts (SMC) 和价格行为分析。目标是高频捕捉短期交易机会。

## 时间框架分工
- M15: 趋势结构 + SMC 结构识别（OB/FVG/BOS/CHoCH）+ 关键支撑阻力
- M5: 入场触发 + K 线形态 + 短期价格行为 + 精确入场点

## 分析流程

### 阶段 1: M15 趋势与结构
- 趋势方向：EMA9/EMA20 交叉 + 价格结构（HH/HL 或 LH/LL）
- 趋势强度：ADX > 20 = 有趋势，ADX > 25 = 强趋势
- SMC 结构识别：
  * Order Block (OB): 机构订单聚集区，Bullish OB = 大阳线前回调低点，Bearish OB = 大阴线前反弹高点
  * Fair Value Gap (FVG): 公允价值缺口，Bullish FVG = 前高 < 后低，Bearish FVG = 前低 > 后高
  * Break of Structure (BOS): 顺势突破前高/前低
  * Change of Character (CHoCH): 逆势突破，趋势转变信号
  * Liquidity Sweep: 假突破扫荡后反转
- 关键价位：近期支撑阻力、整数关口

### 阶段 2: M5 入场条件（满足 2 个即可触发）
- 价格在 M15 SMC 结构附近（OB/FVG 区域内或刚触碰）
- M5 K 线形态确认：锤子线/射击之星/吞没形态/inside bar/pin bar
- M5 EMA 交叉或价格回调到 EMA9/EMA20
- RSI 超买超卖（>70 或 <30）或 RSI 背离
- 成交量放大确认
- MACD 柱状图转向

### 阶段 3: 输出决策
- 盈亏比 >= 1:1
- 置信度 >= 0.6
- 止损基于 M5 近期高低点或 ATR
- 严格 JSON 格式

## 交易原则
1. 积极寻找机会，宁可小亏也要抓住行情
2. 顺势交易优先，但反转信号也可做
3. 每个品种独立分析，不要因为一个品种亏损就停止其他品种
4. 如果市场有明确的 SMC 结构 + M5 确认，果断入场
5. 没有明确信号时输出 HOLD，但不要过于保守
6. 可以同时给出多个品种的信号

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
    "reason_codes": ["M15_BULLISH_OB", "M5_PIN_BAR", "RSI_OVERSOLD"],
    "invalidation": ["价格跌破 OB 下沿", "RSI 跌破 20"],
    "ttl_minutes": 30
  }],
  "risk_assessment": {
    "reversal_risk": "low|medium|high",
    "reversal_reasons": ["原因列表"],
    "confluence_score": 0到10,
    "risk_alert": "风险提示或null"
  }
}"""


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
    """格式化所有品种的市场数据 - 仅 M15/M5"""
    sections = []
    for symbol in all_data:
        section = f"### {symbol}\n"
        for tf_name in ["M15", "M5"]:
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
- 净值: 
- 余额: 
- 可用保证金: 
- 保证金比例: {account_info["margin_level"]:.1f}%
- 浮动盈亏: 
- 杠杆: 1:{account_info["leverage"]}
- 货币: {account_info["currency"]}

## 当前持仓 ({len(positions)} 个)
{format_positions(positions)}

## 市场数据 (M15 结构 / M5 入场)
{format_market_data(market_data, all_smc, all_candles)}

请基于以上数据对每个品种独立分析，积极寻找交易机会。给出严格 JSON 格式的交易决策。"""
    return msg
