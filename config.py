# -*- coding: utf-8 -*-
"""
配置文件 - AI 接入 MT5 自动交易系统 (v3: M5/M15 Scalp, 无风控限制)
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
MIMO_MODEL = "deepseek-chat"
MIMO_TEMPERATURE = 0.1
MIMO_MAX_TOKENS = 32000
MIMO_TIMEOUT = 120
MIMO_MAX_RETRIES = 3

# ==================== 交易品种配置 ====================
SYMBOLS = [
    "XAUUSD",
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
    "DE40",
]

# 每个品种的固定手数
LOT_SIZES = {
    "XAUUSD": 0.1,
    "GBPUSD": 0.8,
    "JP225": 50,
    "BTCUSD": 0.3,
    "US500": 8,
    "NZDUSD": 1,
    "GBPJPY": 1,
    "EURUSD": 0.8,
    "USDCHF": 1,
    "USDCAD": 1,
    "USDJPY": 1,
    "DE40": 1.5,
}

# K线时间周期 - 仅 M5/M15
TIMEFRAMES = {
    "M5": 5,
    "M15": 15,
}

CANDLE_COUNT = 100

# 每个时间框架传给 AI 的最近 K 线数量
RECENT_CANDLE_COUNTS = {
    "M15": 20,
    "M5": 18,
}

# ==================== 交易参数 ====================
MAX_SLIPPAGE = 30
MIN_RR_RATIO = 1.0
MIN_CONFIDENCE = 0.6
MAX_PARALLEL_WORKERS = 12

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
VISUAL_DATA_FILE = os.path.join(MT5_COMMON_DATA, "ai_visual_data.csv")

# ==================== 运行配置 ====================
POLL_INTERVAL_SECONDS = 180
LOG_LEVEL = "INFO"
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trading.log")

# ==================== 飞书通知配置 ====================
FEISHU_WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/9d8abe34-aa66-41ca-bcb2-89e4636b25f2"
FEISHU_ENABLED = True
FEISHU_SUMMARY_INTERVAL = 14400
FEISHU_EQUITY_ALERT_PCT = 0.03
FEISHU_MARGIN_ALERT_PCT = 0.2
