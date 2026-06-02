# AI + MT5 智能交易系统 v1.0

基于 Python + MQL5 的混合架构自动交易系统，使用 DeepSeek Reasoner AI 模型进行量化交易决策。

## 系统架构

`
[MT5 终端] <-> [MQL5 EA] <-> CSV 通信 <-> [Python 主程序]
                                            |
                                      [数据采集模块]
                                      [技术指标计算]
                                      [SMC 结构识别]
                                            |
                                      [DeepSeek AI 推理]
                                            |
                                      [信号解析 & 风控]
                                            |
                                      [信号文件 -> EA 执行]
                                      [飞书通知推送]
`

## 核心功能

- **多时间框架分析**: M5 入场 + M15 结构确认 + H1 主趋势
- **SMC 识别**: Order Block / Fair Value Gap / BOS / CHoCH
- **AI 决策引擎**: DeepSeek Reasoner 模型，带推理链
- **三层风控**: Prompt 层 + Python 层 + MQL5 层
- **飞书通知**: 实时信号推送、订单确认、定期摘要、风控告警
- **可视化面板**: MT5 图表暗黑科技风格信息面板

## 交易品种

GBPUSD, EURUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD, GBPJPY, BTCUSD, US500, DE40, JP225

## 文件结构

| 文件 | 说明 |
|------|------|
| main.py | 主程序入口 |
| config.py | 配置文件 (API/MT5/风控) |
| i_client.py | DeepSeek API 客户端 |
| prompt_builder.py | AI System Prompt 构建 |
| indicator.py | 技术指标 + SMC 检测 |
| signal_parser.py | AI 返回 JSON 解析 |
| isk_manager.py | 风控过滤 |
| signal_writer.py | 信号文件写入 |
| isual_data_writer.py | 可视化数据写入 |
| 
otifier.py | 飞书通知 |
| mt5_connector.py | MT5 连接器 |
| AI_Trading_EA.mq5 | MQL5 EA (交易 + 面板) |

## 快速开始

1. 安装依赖: `pip install -r requirements.txt`
2. 修改 config.py 中的 MT5 账号和 API Key
3. 编译 AI_Trading_EA.mq5 并附加到 MT5 图表
4. 运行: `python main.py`

## 技术栈

- Python 3.12 + MetaTrader5 + pandas + requests
- MQL5 EA (图形面板 + 交易执行)
- DeepSeek Reasoner API
- 飞书 Webhook 通知
