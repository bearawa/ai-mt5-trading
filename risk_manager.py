# -*- coding: utf-8 -*-
"""
风控管理模块 - 二次风控过滤
"""

import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

CST = timezone(timedelta(hours=8))


class RiskManager:
    """风控管理器"""

    def __init__(self, config):
        self.max_risk_per_trade = config.MAX_RISK_PER_TRADE
        self.max_lot_size = config.MAX_LOT_SIZE
        self.min_lot_size = config.MIN_LOT_SIZE
        self.max_daily_loss_pct = config.MAX_DAILY_LOSS_PCT
        self.max_consecutive_losses = config.MAX_CONSECUTIVE_LOSSES
        self.loss_reduction_factor = config.LOSS_REDUCTION_FACTOR

        self.consecutive_losses = 0
        self.daily_pnl = 0.0
        self.daily_pnl_reset_date = None
        self._batch_symbols = set()

    def filter_signals(self, signals, account_info, positions, symbol_infos):
        """
        过滤和调整交易信号
        返回: (filtered_signals, reason_str)
        """
        now = datetime.now(CST)
        today = now.date()

        if self.daily_pnl_reset_date != today:
            self.daily_pnl = 0.0
            self.daily_pnl_reset_date = today

        if self._check_daily_loss(account_info):
            logger.warning("Daily loss limit exceeded, stop opening")
            return [s for s in signals if s["action"] == "CLOSE"], "日亏损超限"

        filtered = []
        open_symbols = {p["symbol"] for p in positions}
        self._batch_symbols = set()

        for sig in signals:
            result = self._check_single_signal(sig, account_info, positions, open_symbols, symbol_infos)
            if result:
                filtered.append(result)

        return filtered, "通过"

    def _check_daily_loss(self, account_info):
        equity = account_info.get("equity", 0)
        if equity <= 0:
            return True
        return self.daily_pnl < -(equity * self.max_daily_loss_pct)

    def _check_single_signal(self, sig, account_info, positions, open_symbols, symbol_infos):
        symbol = sig["symbol"]
        action = sig["action"]

        if action == "CLOSE":
            return sig
        if action == "HOLD":
            return None

        # 批量内去重
        if symbol in self._batch_symbols and action in ("BUY", "SELL"):
            logger.info("%s duplicate in batch, skip", symbol)
            return None
        self._batch_symbols.add(symbol)

        # 同品种同方向重复检查
        for pos in positions:
            if pos["symbol"] == symbol:
                if pos["type"] == action:
                    logger.info("%s %s already open, skip", symbol, action)
                    return None
                # 反向持仓允许（可以对冲）

        # 手数限制和调整
        lot_size = self._adjust_lot_size(sig["lot_size"], account_info, symbol_infos.get(symbol))
        if lot_size <= 0:
            return None
        sig["lot_size"] = lot_size

        # 连续亏损后降低仓位
        if self.consecutive_losses >= self.max_consecutive_losses:
            reduced = round(lot_size * self.loss_reduction_factor, 2)
            if reduced >= self.min_lot_size:
                sig["lot_size"] = reduced
                logger.info("Consecutive loss %d, reduce lot: %.2f -> %.2f", self.consecutive_losses, lot_size, reduced)

        # 止损距离合理性检查
        if not self._check_sl_distance(sig, symbol_infos.get(symbol)):
            return None

        return sig

    def _adjust_lot_size(self, requested_lot, account_info, symbol_info):
        equity = account_info.get("equity", 0)
        if equity <= 0 or not symbol_info:
            return 0.0
        lot = min(requested_lot, self.max_lot_size)
        lot = max(lot, self.min_lot_size)
        volume_step = symbol_info.get("volume_step", 0.01)
        if volume_step > 0:
            lot = round(round(lot / volume_step) * volume_step, 2)
        return lot

    def _check_sl_distance(self, sig, symbol_info):
        if not symbol_info or sig["stop_loss"] <= 0:
            return False
        point = symbol_info.get("point", 0.00001)
        entry = sig["entry_price"]
        sl = sig["stop_loss"]
        sl_distance = abs(entry - sl)
        min_sl = 5 * point * 10
        max_sl = 500 * point * 10
        if sl_distance < min_sl:
            logger.warning("%s SL too close: %.5f", sig["symbol"], sl_distance)
            return False
        if sl_distance > max_sl:
            logger.warning("%s SL too far: %.5f", sig["symbol"], sl_distance)
            return False
        return True

    def record_trade_result(self, profit):
        self.daily_pnl += profit
        if profit < 0:
            self.consecutive_losses += 1
            logger.info("Loss %.2f | Consecutive: %d", profit, self.consecutive_losses)
        else:
            self.consecutive_losses = 0
            logger.info("Profit %.2f | Consecutive reset", profit)
