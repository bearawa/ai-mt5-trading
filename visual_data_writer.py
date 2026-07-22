# -*- coding: utf-8 -*-
"""
可视化数据写入模块 - 将 AI 运行状态写入 CSV 供 EA 面板读取
"""

import csv
import os
import time
import logging

logger = logging.getLogger(__name__)


class VisualDataWriter:
    """可视化数据写入器"""

    def __init__(self, visual_file):
        self.visual_file = visual_file
        self._ensure_dir(visual_file)

    @staticmethod
    def _ensure_dir(filepath):
        """确保目录存在"""
        dir_path = os.path.dirname(filepath)
        if dir_path and not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)

    def write_visual_data(self, data):
        """
        将可视化数据写入 CSV 文件
        写入方式：先写临时文件再重命名，避免 EA 读到不完整文件
        
        Args:
            data: dict 包含以下字段:
                - system_status: str ("running", "idle", "error")
                - signal: dict (action, symbol, entry_price, stop_loss, take_profit, confidence, reason)
                - indicators: dict (rsi, macd, atr, trend, etc.)
                - smc: dict (ob, fvg, bos, etc.)
                - account: dict (balance, equity, profit, positions_count)
                - risk: dict (level, drawdown, consecutive_losses)
        """
        tmp_file = self.visual_file + ".tmp"
        try:
            # 提取数据
            signal = data.get("signal", {})
            indicators = data.get("indicators", {})
            smc = data.get("smc", {})
            account = data.get("account", {})
            risk = data.get("risk", {})

            # 构建 key-value 对
            rows = [
                ("system_status", data.get("system_status", "idle")),
                ("last_update", time.strftime("%Y-%m-%d %H:%M:%S")),
                
                # 信号数据
                ("signal_action", signal.get("action", "HOLD")),
                ("signal_symbol", signal.get("symbol", "")),
                ("signal_entry", signal.get("entry_price", 0)),
                ("signal_sl", signal.get("stop_loss", 0)),
                ("signal_tp", signal.get("take_profit", 0)),
                ("signal_confidence", signal.get("confidence", 0)),
                ("signal_reason", signal.get("reason", "")),
                ("signal_lot_size", signal.get("lot_size", 0)),
                ("signal_timeframe", signal.get("timeframe", "")),
                
                # 技术指标 (取 H1 时间框架的主要指标)
                ("rsi", indicators.get("rsi", 0)),
                ("macd", indicators.get("macd", 0)),
                ("macd_signal", indicators.get("macd_signal", 0)),
                ("atr", indicators.get("atr", 0)),
                ("trend", indicators.get("trend", "neutral")),
                ("ema_fast", indicators.get("ema_fast", 0)),
                ("ema_slow", indicators.get("ema_slow", 0)),
                
                # SMC 结构
                ("smc_ob", smc.get("ob", 0)),
                ("smc_fvg", smc.get("fvg", 0)),
                ("smc_bos", smc.get("bos", 0)),
                ("smc_choch", smc.get("choch", 0)),
                ("smc_mss", smc.get("mss", 0)),
                
                # 账户信息
                ("account_balance", account.get("balance", 0)),
                ("account_equity", account.get("equity", 0)),
                ("account_profit", account.get("profit", 0)),
                ("account_positions", account.get("positions_count", 0)),
                ("account_free_margin", account.get("free_margin", 0)),
                
                # 风控状态
                ("risk_level", risk.get("level", "low")),
                ("risk_drawdown", risk.get("drawdown", 0)),
                ("risk_consecutive_losses", risk.get("consecutive_losses", 0)),
                ("risk_daily_pnl", risk.get("daily_pnl", 0)),
            ]

            # 写入文件
            with open(tmp_file, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["key", "value"])  # 表头
                for key, value in rows:
                    writer.writerow([key, value])

            # 原子替换
            if os.path.exists(self.visual_file):
                os.remove(self.visual_file)
            os.rename(tmp_file, self.visual_file)

            logger.debug("Visual data written to %s", self.visual_file)
            return True

        except Exception as e:
            logger.error("Failed to write visual data: %s", e)
            # 清理临时文件
            if os.path.exists(tmp_file):
                try:
                    os.remove(tmp_file)
                except OSError:
                    pass
            return False

    def clean_visual_file(self):
        """清理可视化数据文件（系统启动时调用）"""
        try:
            if os.path.exists(self.visual_file):
                os.remove(self.visual_file)
                logger.info("Cleaned old visual data file")
        except OSError as e:
            logger.warning("Failed to clean visual data file: %s", e)
