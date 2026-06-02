# -*- coding: utf-8 -*-
"""
配置文件 - AI 接入 MT5 自动交易系统 (v2: M5/M15/H1 Scalp)
"""

# ==================== MT5 账户配置 ====================
MT5_LOGIN = 25329271
MT5_PASSWORD = "s6zw:K*US2-T"
MT5_SERVER = "Tickmill-Demo"
MT5_SERVER_ALT = "demo.mt5tickmill.com"
MT5_INVESTOR_PASSWORD = "8]4bhmkY:14#"

# ==================== DeepSeek API 配置 ====================
MIMO_API_KEY = "sk-7f44e150e1844fbcb8fb50ed5b969477"
MIMO_BASE_URL = "https://api.deepseek.com/v1"
MIMO_MODEL = "deepseek-reasoner"
MIMO_TEMPERATURE = 0.1
MIMO_MAX_TOKENS = 32000
MIMO_TIMEOUT = 120
MIMO_MAX_RETRIES = 3

# ==================== 交易品种配置 ====================
SYMBOLS = [
    "GBPUSD",
    "JP225",
    "BTCUSD",
    "US500",
    "NZDUSD",
    "GBPJPY",
    "EURUSD",
    "USDCHF",
    "USDCAD",
    "USDJPY",
    "AUDUSD",
    "DE40",
]

# K线时间周期
TIMEFRAMES = {
    "M5": 5,        # 入场信号
    "M15": 15,      # 结构确认
    "H1": 16385,    # 主趋势
}

CANDLE_COUNT = 100

# ==================== 风控配置 ====================
MAX_RISK_PER_TRADE = 0.01
MAX_OPEN_POSITIONS = 999       # 无持仓数上限
MAX_LOT_SIZE = 1.0
MIN_LOT_SIZE = 0.01
MAX_SLIPPAGE = 30
MAX_DAILY_LOSS_PCT = 0.05
MAX_CONSECUTIVE_LOSSES = 2
LOSS_REDUCTION_FACTOR = 0.5

# ==================== 信号文件配置 ====================
import os

MT5_COMMON_DATA = os.path.join(
    os.environ.get("APPDATA", ""),
    "MetaQuotes",
    "Terminal",
    "Common",
    "Files"
)
if not os.path.exists(MT5_COMMON_DATA):
    MT5_COMMON_DATA = os.path.dirname(os.path.abspath(__file__))

SIGNAL_FILE = os.path.join(MT5_COMMON_DATA, "ai_signal_out.csv")
STATUS_FILE = os.path.join(MT5_COMMON_DATA, "ai_status_in.csv")
VISUAL_DATA_FILE = os.path.join(MT5_COMMON_DATA, "ai_visual_data.csv")  # 新增：可视化数据文件

# ==================== 运行配置 ====================
POLL_INTERVAL_SECONDS = 300
LOG_LEVEL = "INFO"
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trading.log")

# ==================== 飞书通知配置 ====================
FEISHU_WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/9d8abe34-aa66-41ca-bcb2-89e4636b25f2"
FEISHU_ENABLED = True
FEISHU_SUMMARY_INTERVAL = 14400  # 4小时 = 14400秒
FEISHU_EQUITY_ALERT_PCT = 0.03   # 净值回撤 3% 告警
FEISHU_CONSECUTIVE_LOSS_ALERT = 3 # 连续亏损 3 次告警
FEISHU_MARGIN_ALERT_PCT = 0.2    # 可用保证金低于净值 20% 告警
