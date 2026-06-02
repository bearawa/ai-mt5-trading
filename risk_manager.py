# -*- coding: utf-8 -*-
"""
风控管理模块 v3 - 精简版
仅保留信号去重和置信度/盈亏比检查，使用固定手数
"""

import logging

logger = logging.getLogger(__name__)


class RiskManager:
    """风控管理器 - 精简版"""

    def __init__(self, config):
        self.lot_sizes = config.LOT_SIZES
        self.min_rr_ratio = config.MIN_RR_RATIO
        self.min_confidence = config.MIN_CONFIDENCE
        self._batch_symbols = set()

    def filter_signals(self, signals, account_info, positions, symbol_infos):
        """
        过滤交易信号
        仅做：信号去重、置信度检查、盈亏比检查、固定手数覆盖
        返回: (filtered_signals, reason_str)
        """
        filtered = []
        self._batch_symbols = set()

        for sig in signals:
            result = self._check_single_signal(sig, positions)
            if result:
                filtered.append(result)

        return filtered, "通过"

    def _check_single_signal(self, sig, positions):
        symbol = sig["symbol"]
        action = sig["action"]

        # CLOSE 直接通过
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
            if pos["symbol"] == symbol and pos["type"] == action:
                logger.info("%s %s already open, skip", symbol, action)
                return None

        # 置信度检查
        confidence = sig.get("confidence", 0)
        if confidence < self.min_confidence:
            logger.info("%s confidence %.2f < %.2f, skip", symbol, confidence, self.min_confidence)
            return None

        # 盈亏比检查
        rr_ratio = sig.get("rr_ratio", 0)
        if rr_ratio > 0 and rr_ratio < self.min_rr_ratio:
            logger.info("%s rr_ratio %.2f < %.2f, skip", symbol, rr_ratio, self.min_rr_ratio)
            return None

        # 使用固定手数覆盖 AI 输出的 lot_size
        if symbol in self.lot_sizes:
            sig["lot_size"] = self.lot_sizes[symbol]
        else:
            logger.warning("%s not in LOT_SIZES config, using AI lot_size: %.2f", symbol, sig["lot_size"])

        return sig

    def record_trade_result(self, profit):
        """记录交易结果（仅用于日志，不做任何风控动作）"""
        if profit >= 0:
            logger.info("Profit %.2f", profit)
        else:
            logger.info("Loss %.2f", profit)
