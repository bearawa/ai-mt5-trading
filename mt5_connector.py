# -*- coding: utf-8 -*-
"""
MT5 数据连接模块 - 负责与 MetaTrader 5 终端通信
"""

import MetaTrader5 as mt5
import pandas as pd
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class MT5Connector:
    """MT5 连接器，封装所有 MT5 交互"""

    def __init__(self, login, password, server, server_alt=None):
        self.login = login
        self.password = password
        self.server = server
        self.server_alt = server_alt
        self.connected = False

    def connect(self):
        """初始化并登录 MT5"""
        if not mt5.initialize():
            logger.error("MT5 初始化失败: %s", mt5.last_error())
            return False

        # 尝试主服务器登录
        authorized = mt5.login(self.login, password=self.password, server=self.server)
        if not authorized and self.server_alt:
            logger.warning("主服务器登录失败，尝试备用服务器: %s", self.server_alt)
            authorized = mt5.login(self.login, password=self.password, server=self.server_alt)

        if not authorized:
            logger.error("MT5 登录失败: %s", mt5.last_error())
            mt5.shutdown()
            return False

        self.connected = True
        account = mt5.account_info()
        logger.info("MT5 连接成功 | 账户: %d | 服务器: %s | 净值: %.2f",
                     account.login, account.server, account.equity)
        return True

    def disconnect(self):
        """断开 MT5 连接"""
        if self.connected:
            mt5.shutdown()
            self.connected = False
            logger.info("MT5 已断开连接")

    def get_account_info(self):
        """获取账户信息"""
        if not self.connected:
            return None
        info = mt5.account_info()
        if info is None:
            logger.error("获取账户信息失败: %s", mt5.last_error())
            return None
        return {
            "login": info.login,
            "balance": info.balance,
            "equity": info.equity,
            "free_margin": info.margin_free,
            "margin_level": info.margin_level,
            "profit": info.profit,
            "currency": info.currency,
            "leverage": info.leverage,
        }

    def get_positions(self):
        """获取当前持仓"""
        if not self.connected:
            return []
        positions = mt5.positions_get()
        if positions is None:
            return []
        result = []
        for pos in positions:
            result.append({
                "ticket": pos.ticket,
                "symbol": pos.symbol,
                "type": "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL",
                "volume": pos.volume,
                "open_price": pos.price_open,
                "current_price": pos.price_current,
                "stop_loss": pos.sl,
                "take_profit": pos.tp,
                "profit": pos.profit,
                "swap": pos.swap,
                "open_time": datetime.fromtimestamp(pos.time).isoformat(),
                "magic": pos.magic,
                "comment": pos.comment,
            })
        return result

    def get_candles(self, symbol, timeframe_name, timeframe_const, count=50):
        """获取K线数据，返回 DataFrame"""
        if not self.connected:
            return None
        rates = mt5.copy_rates_from_pos(symbol, timeframe_const, 0, count)
        if rates is None or len(rates) == 0:
            logger.error("获取 %s %s K线失败: %s", symbol, timeframe_name, mt5.last_error())
            return None
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df.rename(columns={
            "open": "Open",
            "high": "High",
            "low": "Low",
            "close": "Close",
            "tick_volume": "Volume",
        }, inplace=True)
        return df[["time", "Open", "High", "Low", "Close", "Volume"]]

    def get_symbol_info(self, symbol):
        """获取品种信息（点差、最小手数等）"""
        if not self.connected:
            return None
        info = mt5.symbol_info(symbol)
        if info is None:
            logger.error("获取品种 %s 信息失败: %s", symbol, mt5.last_error())
            return None
        return {
            "symbol": info.name,
            "point": info.point,
            "digits": info.digits,
            "spread": info.spread,
            "volume_min": info.volume_min,
            "volume_max": info.volume_max,
            "volume_step": info.volume_step,
            "trade_contract_size": info.trade_contract_size,
            "bid": info.bid,
            "ask": info.ask,
        }

    def send_order(self, symbol, action, volume, sl=0.0, tp=0.0, comment="AI_Signal"):
        """
        发送交易订单
        action: "BUY" 或 "SELL"
        返回订单结果 dict
        """
        if not self.connected:
            return {"success": False, "error": "MT5 未连接"}

        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            return {"success": False, "error": f"品种 {symbol} 不存在"}

        if not symbol_info.visible:
            mt5.symbol_select(symbol, True)

        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return {"success": False, "error": f"获取 {symbol} 报价失败"}

        if action == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        elif action == "SELL":
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            return {"success": False, "error": f"无效的交易方向: {action}"}

        from config import MAX_SLIPPAGE

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": MAX_SLIPPAGE,
            "magic": 202606,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None:
            return {"success": False, "error": f"订单发送失败: {mt5.last_error()}"}

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {"success": False, "error": f"订单失败: code={result.retcode} msg={result.comment}"}

        logger.info("订单成功 | %s %s %.2f手 @ %.5f SL=%.5f TP=%.5f | ticket=%d",
                     symbol, action, volume, price, sl, tp, result.order)
        return {"success": True, "ticket": result.order, "price": result.price, "volume": result.volume}

    def close_position(self, ticket):
        """平仓指定持仓"""
        if not self.connected:
            return {"success": False, "error": "MT5 未连接"}

        position = mt5.positions_get(ticket=ticket)
        if position is None or len(position) == 0:
            return {"success": False, "error": f"持仓 {ticket} 不存在"}

        pos = position[0]
        tick = mt5.symbol_info_tick(pos.symbol)
        if tick is None:
            return {"success": False, "error": f"获取 {pos.symbol} 报价失败"}

        if pos.type == mt5.ORDER_TYPE_BUY:
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask

        from config import MAX_SLIPPAGE

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": order_type,
            "position": ticket,
            "price": price,
            "deviation": MAX_SLIPPAGE,
            "magic": 202606,
            "comment": "AI_Close",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None:
            return {"success": False, "error": f"平仓失败: {mt5.last_error()}"}
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {"success": False, "error": f"平仓失败: code={result.retcode} msg={result.comment}"}

        logger.info("平仓成功 | ticket=%d | %.2f", ticket, pos.profit)
        return {"success": True, "profit": pos.profit}

    def modify_position(self, ticket, sl=None, tp=None):
        """修改持仓的止损止盈"""
        if not self.connected:
            return {"success": False, "error": "MT5 未连接"}

        position = mt5.positions_get(ticket=ticket)
        if position is None or len(position) == 0:
            return {"success": False, "error": f"持仓 {ticket} 不存在"}

        pos = position[0]
        new_sl = sl if sl is not None else pos.sl
        new_tp = tp if tp is not None else pos.tp

        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": pos.symbol,
            "position": ticket,
            "sl": new_sl,
            "tp": new_tp,
        }

        result = mt5.order_send(request)
        if result is None:
            return {"success": False, "error": f"修改失败: {mt5.last_error()}"}
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {"success": False, "error": f"修改失败: code={result.retcode}"}

        logger.info("修改成功 | ticket=%d SL=%.5f TP=%.5f", ticket, new_sl, new_tp)
        return {"success": True}
