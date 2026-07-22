# -*- coding: utf-8 -*-
"""
信号文件写入模块 - 将交易信号写入 CSV 供 EA 读取
"""

import csv
import os
import time
import logging

logger = logging.getLogger(__name__)


class SignalWriter:
    """信号文件写入器"""

    def __init__(self, signal_file, status_file):
        self.signal_file = signal_file
        self.status_file = status_file
        self._ensure_dir(signal_file)
        self._ensure_dir(status_file)

    @staticmethod
    def _ensure_dir(filepath):
        """确保目录存在"""
        dir_path = os.path.dirname(filepath)
        if dir_path and not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)

    def write_signals(self, signals):
        """
        将信号写入 CSV 文件
        写入方式：先写临时文件再重命名，避免 EA 读到不完整文件
        """
        if not signals:
            # 写入空信号（HOLD）
            signals = [{"action": "HOLD", "symbol": "", "entry_price": 0,
                         "stop_loss": 0, "take_profit": 0, "lot_size": 0,
                         "reason": "", "timeframe": ""}]

        tmp_file = self.signal_file + ".tmp"
        try:
            with open(tmp_file, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                # 表头
                writer.writerow([
                    "timestamp", "action", "symbol", "entry_price",
                    "stop_loss", "take_profit", "lot_size", "reason", "timeframe"
                ])
                # 数据行
                ts = time.strftime("%Y-%m-%d %H:%M:%S")
                for sig in signals:
                    writer.writerow([
                        ts,
                        sig.get("action", "HOLD"),
                        sig.get("symbol", ""),
                        sig.get("entry_price", 0),
                        sig.get("stop_loss", 0),
                        sig.get("take_profit", 0),
                        sig.get("lot_size", 0),
                        sig.get("reason", ""),
                        sig.get("timeframe", "H1"),
                    ])

            # 原子替换
            if os.path.exists(self.signal_file):
                os.remove(self.signal_file)
            os.rename(tmp_file, self.signal_file)

            logger.info("信号文件已写入: %d 条信号 -> %s", len(signals), self.signal_file)
            return True

        except Exception as e:
            logger.error("写入信号文件失败: %s", e)
            # 清理临时文件
            if os.path.exists(tmp_file):
                try:
                    os.remove(tmp_file)
                except OSError:
                    pass
            return False

    def read_status(self):
        """
        从 EA 端读取状态文件
        返回 dict 或 None
        """
        if not os.path.exists(self.status_file):
            return None

        try:
            # 检查文件修改时间，超过 60 秒认为过期
            mtime = os.path.getmtime(self.status_file)
            if time.time() - mtime > 60:
                logger.warning("状态文件超过 60 秒未更新")
                return {"stale": True}

            with open(self.status_file, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    return dict(row)
            return None

        except Exception as e:
            logger.error("读取状态文件失败: %s", e)
            return None

    def clean_signal_file(self):
        """清理信号文件（系统启动时调用）"""
        try:
            if os.path.exists(self.signal_file):
                os.remove(self.signal_file)
                logger.info("已清理旧信号文件")
        except OSError as e:
            logger.warning("清理信号文件失败: %s", e)
