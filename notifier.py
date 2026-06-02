# -*- coding: utf-8 -*-
"""
飞书通知模块 - 通过 Webhook 发送交易信号到飞书群
v2: 新增订单确认、风控告警、定期摘要
"""

import requests
import json
import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

CST = timezone(timedelta(hours=8))


class FeishuNotifier:
    """飞书 Webhook 通知器"""

    def __init__(self, webhook_url, enabled=True):
        self.webhook_url = webhook_url
        self.enabled = enabled
        self.headers = {"Content-Type": "application/json"}
        self._last_alert_times = {}  # 告警去重：记录每种告警的最后发送时间

        # 使用 Session 显式设置代理，避免 Windows 注册表代理格式问题
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.proxies = {
            "http": "http://127.0.0.1:7893",
            "https": "http://127.0.0.1:7893",
        }

    def send_text(self, text):
        """发送纯文本消息"""
        if not self.enabled or not self.webhook_url:
            return False

        payload = {
            "msg_type": "text",
            "content": {"text": text}
        }
        return self._send(payload)

    def send_signal(self, signal, market_analysis=None, risk_assessment=None):
        """
        发送交易信号卡片消息
        """
        if not self.enabled or not self.webhook_url:
            return False

        now = datetime.now(CST)
        action = signal.get("action", "HOLD")
        symbol = signal.get("symbol", "?")
        confidence = signal.get("confidence", 0)

        color_map = {"BUY": "green", "SELL": "red", "HOLD": "grey", "CLOSE": "orange"}
        color = color_map.get(action, "grey")

        action_cn = {"BUY": "买入", "SELL": "卖出", "HOLD": "观望", "CLOSE": "平仓"}
        action_text = action_cn.get(action, action)

        elements = []

        if action in ("BUY", "SELL"):
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**品种:** {symbol}\n"
                        f"**方向:** {action_text}\n"
                        f"**入场:** {signal.get('entry_price', 0)}\n"
                        f"**止损:** {signal.get('stop_loss', 0)}\n"
                        f"**止盈:** {signal.get('take_profit', 0)}\n"
                        f"**手数:** {signal.get('lot_size', 0)}\n"
                        f"**盈亏比:** {signal.get('rr_ratio', 0)}\n"
                        f"**置信度:** {confidence:.0%}\n"
                        f"**有效期:** {signal.get('ttl_minutes', 30)} 分钟"
                    )
                }
            })

            reason_codes = signal.get("reason_codes", [])
            if reason_codes:
                elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**信号依据:** {', '.join(reason_codes)}"
                    }
                })

            invalidation = signal.get("invalidation", [])
            if invalidation:
                elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**失效条件:** {'; '.join(invalidation)}"
                    }
                })
        else:
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**品种:** {symbol}\n**决策:** {action_text}"
                }
            })

        if market_analysis:
            elements.append({"tag": "hr"})
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**市场分析:**\n"
                        f"Regime: {market_analysis.get('regime', '?')}\n"
                        f"H1 Bias: {market_analysis.get('h1_bias', '?')}\n"
                        f"Session: {market_analysis.get('session', '?')}\n"
                        f"M15: {market_analysis.get('m15_structure', '?')[:80]}\n"
                        f"M5: {market_analysis.get('m5_setup', '?')[:80]}"
                    )
                }
            })

        if risk_assessment:
            reversal_risk = risk_assessment.get("reversal_risk", "?")
            elements.append({"tag": "hr"})
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**风险评估:**\n"
                        f"反转风险: {reversal_risk}\n"
                        f"Confluence: {risk_assessment.get('confluence_score', 0)}/10\n"
                        f"HTF 对齐: {'是' if risk_assessment.get('htf_alignment') else '否'}"
                    )
                }
            })

            risk_alert = risk_assessment.get("risk_alert")
            if risk_alert:
                elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**风险提示:** {risk_alert}"
                    }
                })

        elements.append({"tag": "hr"})
        elements.append({
            "tag": "note",
            "elements": [{
                "tag": "plain_text",
                "content": f"AI Trading System v2 | {now.strftime('%Y-%m-%d %H:%M:%S')}"
            }]
        })

        card = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f" {action_text} {symbol} | {confidence:.0%}"
                    },
                    "template": color
                },
                "elements": elements
            }
        }

        return self._send(card)

    def send_order_confirm(self, order_result, signal):
        """
        发送订单执行确认通知
        order_result: dict with success, ticket, error, profit
        signal: dict with action, symbol, lot_size, entry_price, etc.
        """
        if not self.enabled or not self.webhook_url:
            return False

        now = datetime.now(CST)
        success = order_result.get("success", False)
        action = signal.get("action", "?")
        symbol = signal.get("symbol", "?")

        action_cn = {"BUY": "买入", "SELL": "卖出", "CLOSE": "平仓"}
        action_text = action_cn.get(action, action)

        color = "green" if success else "red"
        status = "成功" if success else "失败"

        elements = []

        if action in ("BUY", "SELL"):
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**品种:** {symbol}\n"
                        f"**方向:** {action_text}\n"
                        f"**手数:** {signal.get('lot_size', 0)}\n"
                        f"**入场:** {signal.get('entry_price', 0)}\n"
                        f"**止损:** {signal.get('stop_loss', 0)}\n"
                        f"**止盈:** {signal.get('take_profit', 0)}\n"
                        f"**盈亏比:** {signal.get('rr_ratio', 0)}\n"
                        f"**Ticket:** {order_result.get('ticket', 'N/A')}"
                    )
                }
            })

            reason_codes = signal.get("reason_codes", [])
            if reason_codes:
                elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**信号依据:** {', '.join(reason_codes)}"
                    }
                })
        elif action == "CLOSE":
            profit = order_result.get("profit", 0)
            profit_emoji = " " if profit >= 0 else " "
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**品种:** {symbol}\n"
                        f"**方向:** {action_text}\n"
                        f"**盈亏:** {profit_emoji} ${profit:,.2f}\n"
                        f"**Ticket:** {order_result.get('ticket', 'N/A')}"
                    )
                }
            })

        if not success:
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**错误:** {order_result.get('error', '未知错误')}"
                }
            })

        elements.append({"tag": "hr"})
        elements.append({
            "tag": "note",
            "elements": [{
                "tag": "plain_text",
                "content": f"AI Trading System v2 | {now.strftime('%Y-%m-%d %H:%M:%S')}"
            }]
        })

        card = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"{'  ' if success else '  '}{action_text} {symbol} | {status}"
                    },
                    "template": color
                },
                "elements": elements
            }
        }

        return self._send(card)

    def send_risk_alert(self, alert_type, details):
        """
        发送风控告警通知
        alert_type: daily_loss, consecutive_loss, equity_drawdown, margin_low
        details: dict with specific alert data
        """
        if not self.enabled or not self.webhook_url:
            return False

        # 告警去重：同一类型告警每小时最多发送一次
        now = datetime.now(CST)
        alert_key = f"{alert_type}_{now.strftime('%Y%m%d%H')}"
        if alert_key in self._last_alert_times:
            return False
        self._last_alert_times[alert_key] = now

        # 清理超过 24 小时的旧记录
        cutoff = now - timedelta(hours=24)
        self._last_alert_times = {
            k: v for k, v in self._last_alert_times.items() if v > cutoff
        }

        alert_titles = {
            "daily_loss": "  日亏损告警",
            "consecutive_loss": "  连续亏损告警",
            "equity_drawdown": "  净值回撤告警",
            "margin_low": "  保证金不足告警",
        }

        title = alert_titles.get(alert_type, "  风控告警")
        color = "red" if alert_type in ("equity_drawdown", "margin_low") else "orange"

        elements = []

        if alert_type == "daily_loss":
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**当前净值:** ${details.get('equity', 0):,.2f}\n"
                        f"**今日盈亏:** ${details.get('daily_pnl', 0):,.2f}\n"
                        f"**亏损比例:** {details.get('loss_pct', 0):.1%}\n"
                        f"**阈值:** {details.get('threshold', 0):.1%}\n"
                        f"**建议:** 减少开仓频率，控制风险"
                    )
                }
            })
        elif alert_type == "consecutive_loss":
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**连续亏损次数:** {details.get('count', 0)}\n"
                        f"**阈值:** {details.get('threshold', 0)}\n"
                        f"**累计亏损:** ${details.get('total_loss', 0):,.2f}\n"
                        f"**建议:** 暂停交易，等待市场明朗"
                    )
                }
            })
        elif alert_type == "equity_drawdown":
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**当前净值:** ${details.get('equity', 0):,.2f}\n"
                        f"**历史最高:** ${details.get('peak_equity', 0):,.2f}\n"
                        f"**回撤幅度:** {details.get('drawdown_pct', 0):.1%}\n"
                        f"**阈值:** {details.get('threshold', 0):.1%}\n"
                        f"**建议:** 暂停开新仓，等待市场明朗"
                    )
                }
            })
        elif alert_type == "margin_low":
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**当前净值:** ${details.get('equity', 0):,.2f}\n"
                        f"**可用保证金:** ${details.get('free_margin', 0):,.2f}\n"
                        f"**保证金比例:** {details.get('margin_pct', 0):.1%}\n"
                        f"**阈值:** {details.get('threshold', 0):.1%}\n"
                        f"**建议:** 平仓部分持仓释放保证金"
                    )
                }
            })

        elements.append({"tag": "hr"})
        elements.append({
            "tag": "note",
            "elements": [{
                "tag": "plain_text",
                "content": f"AI Trading System v2 | {now.strftime('%Y-%m-%d %H:%M:%S')}"
            }]
        })

        card = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": title
                    },
                    "template": color
                },
                "elements": elements
            }
        }

        return self._send(card)

    def send_summary(self, account_info, positions, stats=None):
        """
        发送账户摘要卡片
        stats: dict with daily_pnl, win_count, loss_count, etc.
        """
        if not self.enabled or not self.webhook_url:
            return False

        now = datetime.now(CST)
        pos_count = len(positions) if positions else 0
        equity = account_info.get("equity", 0)
        balance = account_info.get("balance", 0)
        profit = account_info.get("profit", 0)

        # 计算胜率
        win_count = stats.get("win_count", 0) if stats else 0
        loss_count = stats.get("loss_count", 0) if stats else 0
        total_trades = win_count + loss_count
        win_rate = (win_count / total_trades * 100) if total_trades > 0 else 0

        elements = []

        # 账户概览
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": (
                    f"**净值:** ${equity:,.2f}\n"
                    f"**余额:** ${balance:,.2f}\n"
                    f"**浮盈:** {' ' if profit >= 0 else ' '}${profit:,.2f}\n"
                    f"**持仓:** {pos_count} 个\n"
                    f"**今日盈亏:** {' ' if stats.get('daily_pnl', 0) >= 0 else ' '}${stats.get('daily_pnl', 0):,.2f}\n"
                    f"**今日胜率:** {win_rate:.1f}% ({win_count}W/{loss_count}L)"
                )
            }
        })

        # 当前持仓列表
        if positions:
            elements.append({"tag": "hr"})
            pos_lines = []
            for pos in positions:
                p_profit = pos.get("profit", 0)
                emoji = " " if p_profit >= 0 else " "
                pos_lines.append(
                    f"{emoji} {pos['symbol']} {pos['type']} {pos['volume']}手 | 盈亏: ${p_profit:,.2f}"
                )
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**当前持仓:**\n" + "\n".join(pos_lines)
                }
            })

        elements.append({"tag": "hr"})
        elements.append({
            "tag": "note",
            "elements": [{
                "tag": "plain_text",
                "content": f"AI Trading System v2 | {now.strftime('%Y-%m-%d %H:%M:%S')}"
            }]
        })

        card = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"  账户摘要 | {now.strftime('%Y-%m-%d %H:%M')}"
                    },
                    "template": "blue"
                },
                "elements": elements
            }
        }

        return self._send(card)

    def send_error(self, error_msg):
        """发送错误通知"""
        if not self.enabled or not self.webhook_url:
            return False

        now = datetime.now(CST)
        text = f"  系统错误 | {now.strftime('%H:%M:%S')}\n\n{error_msg}"
        return self.send_text(text)

    def _send(self, payload):
        """发送请求到飞书 Webhook"""
        try:
            response = self.session.post(
                self.webhook_url,
                headers=self.headers,
                json=payload,
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                if data.get("code") == 0 or data.get("StatusCode") == 0:
                    logger.info("Feishu notification sent")
                    return True
                else:
                    logger.warning("Feishu API error: %s", data)
                    return False
            else:
                logger.warning("Feishu HTTP error: %d", response.status_code)
                return False
        except Exception as e:
            logger.error("Feishu send failed: %s", e)
            return False
