//+------------------------------------------------------------------+
//|                                            AI_Trading_EA.mq5     |
//|                              AI + MT5 智能交易系统               |
//|                   CSV 文件通信 + 可视化面板                       |
//+------------------------------------------------------------------+
#property copyright "AI Trading System"
#property link      ""
#property version   "2.00"
#property strict

//--- 交易参数
input string   SignalFile    = "ai_signal_out.csv";   // 信号文件名
input string   StatusFile    = "ai_status_in.csv";     // 状态文件名
input string   VisualFile    = "ai_visual_data.csv";   // 可视化数据文件名
input int      CheckInterval = 10;                      // 检查间隔(秒)
input int      MaxSlippage   = 30;                      // 最大滑点(点)
input double   MaxLotSize    = 1.0;                     // 最大手数
input double   MinLotSize    = 0.01;                    // 最小手数
input int      MagicNumber   = 202606;                  // EA 标识码
input bool     AutoTrade     = true;                    // 启用自动交易

//--- 面板参数
input bool     ShowPanel     = true;                    // 显示可视化面板
input int      PanelX        = 10;                      // 面板X坐标
input int      PanelY        = 30;                      // 面板Y坐标
input int      PanelWidth    = 300;                     // 面板宽度
input string   PanelFont     = "Microsoft YaHei";       // 面板字体

//--- 颜色方案 (暗黑科技风)
#define CLR_BG          C'26,26,46'      // 主背景 - 深蓝黑
#define CLR_BORDER      C'22,33,62'      // 边框 - 深蓝
#define CLR_TITLE_BG    C'15,52,96'      // 标题栏背景
#define CLR_NEON_BLUE   C'0,212,255'     // 霓虹蓝
#define CLR_NEON_GREEN  C'0,255,136'     // 霓虹绿
#define CLR_NEON_RED    C'255,51,102'    // 霓虹红
#define CLR_NEON_PURPLE C'168,85,247'    // 霓虹紫
#define CLR_ORANGE      C'255,149,0'     // 橙色
#define CLR_GOLD        C'255,215,0'     // 金色
#define CLR_WHITE       C'255,255,255'   // 白色
#define CLR_GRAY        C'120,120,140'   // 灰色
#define CLR_SECTION_BG  C'20,20,38'      // 分区背景

//--- 全局变量
datetime lastCheckTime = 0;
string   lastSignalHash = "";
int      statusTimer = 0;
bool     blinkState = false;
int      blinkCounter = 0;
string   PANEL_PREFIX = "AI_Panel_";
int      rowY = 0;

//+------------------------------------------------------------------+
//| EA 初始化函数                                                      |
//+------------------------------------------------------------------+
int OnInit()
{
   Print("AI 智能交易系统 v2.0 启动中...");
   Print("信号文件: ", SignalFile, " | 状态: ", StatusFile, " | 可视化: ", VisualFile);
   Print("检查间隔: ", CheckInterval, " 秒 | 自动交易: ", AutoTrade ? "开启" : "关闭");
   EventSetTimer(CheckInterval);
   if(ShowPanel) CreateVisualPanel();
   WriteStatus();
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//| EA 反初始化函数                                                     |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   DestroyVisualPanel();
   Print("AI 交易系统已停止, 原因: ", reason);
}

//+------------------------------------------------------------------+
//| 定时器函数                                                         |
//+------------------------------------------------------------------+
void OnTimer()
{
   blinkCounter++;
   if(blinkCounter >= 2) { blinkState = !blinkState; blinkCounter = 0; }
   statusTimer++;
   if(statusTimer >= 6) { WriteStatus(); statusTimer = 0; }
   CheckSignalFile();
   if(ShowPanel) UpdateVisualPanel();
}

//+------------------------------------------------------------------+
//| Tick 函数                                                          |
//+------------------------------------------------------------------+
void OnTick()
{
   if(ShowPanel) UpdateVisualPanel();
}

//+------------------------------------------------------------------+
//| 创建可视化面板                                                      |
//+------------------------------------------------------------------+
void CreateVisualPanel()
{
   DestroyVisualPanel();
   int x = PanelX; int y = PanelY; int w = PanelWidth;
   rowY = y;

   CreateRect(PANEL_PREFIX+"BG", x, y, w, 750, CLR_BG, BORDER_FLAT);
   CreateRect(PANEL_PREFIX+"Border", x, y, w, 750, CLR_BORDER, BORDER_RAISED);

   CreateRect(PANEL_PREFIX+"TitleBG", x+2, rowY+2, w-4, 48, CLR_TITLE_BG, BORDER_FLAT);
   CreateLabel(PANEL_PREFIX+"Title1", x+10, rowY+6, "AI 智能交易系统", CLR_NEON_BLUE, 14);
   CreateLabel(PANEL_PREFIX+"Title2", x+10, rowY+30, "v2.0 | M5/M15/H1 SMC", CLR_GRAY, 9);
   rowY += 60;

   DrawSection("系统状态", x, w);
   CreateLabel(PANEL_PREFIX+"StatusDot", x+12, rowY+3, "●", CLR_NEON_GREEN, 13);
   CreateLabel(PANEL_PREFIX+"StatusText", x+30, rowY+3, "初始化中...", CLR_WHITE, 11);
   CreateLabel(PANEL_PREFIX+"LastUpdate", x+12, rowY+28, "更新: --:--", CLR_GRAY, 9);
   rowY += 56;

   DrawSection("AI 交易信号", x, w);
   CreateLabel(PANEL_PREFIX+"SigAction", x+12, rowY+3, "观望", CLR_GRAY, 16);
   CreateLabel(PANEL_PREFIX+"SigSymbol", x+90, rowY+8, "--", CLR_WHITE, 12);
   CreateLabel(PANEL_PREFIX+"SigEntry", x+12, rowY+30, "入场: --", CLR_WHITE, 10);
   CreateLabel(PANEL_PREFIX+"SigSL", x+12, rowY+50, "止损: --", CLR_NEON_RED, 10);
   CreateLabel(PANEL_PREFIX+"SigTP", x+150, rowY+50, "止盈: --", CLR_NEON_GREEN, 10);
   CreateLabel(PANEL_PREFIX+"SigConf", x+12, rowY+70, "置信度: --", CLR_NEON_PURPLE, 10);
   rowY += 90;

   DrawSection("技术指标", x, w);
   CreateLabel(PANEL_PREFIX+"RSI_L", x+12, rowY+3, "RSI:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"RSI_V", x+55, rowY+3, "--", CLR_NEON_PURPLE, 10);
   CreateLabel(PANEL_PREFIX+"MACD_L", x+155, rowY+5, "MACD:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"MACD_V", x+200, rowY+5, "--", CLR_NEON_PURPLE, 10);
   CreateLabel(PANEL_PREFIX+"ATR_L", x+12, rowY+30, "ATR:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"ATR_V", x+55, rowY+30, "--", CLR_NEON_PURPLE, 10);
   CreateLabel(PANEL_PREFIX+"Trend_L", x+155, rowY+30, "趋势:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"Trend_V", x+200, rowY+30, "--", CLR_NEON_BLUE, 10);
   rowY += 58;

   DrawSection("SMC 结构", x, w);
   CreateLabel(PANEL_PREFIX+"OB_L", x+12, rowY+3, "OB:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"OB_V", x+48, rowY+3, "--", CLR_ORANGE, 10);
   CreateLabel(PANEL_PREFIX+"FVG_L", x+155, rowY+5, "FVG:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"FVG_V", x+190, rowY+5, "--", CLR_ORANGE, 10);
   CreateLabel(PANEL_PREFIX+"BOS_L", x+12, rowY+30, "BOS:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"BOS_V", x+52, rowY+30, "--", CLR_NEON_BLUE, 10);
   CreateLabel(PANEL_PREFIX+"CHoCH_L", x+155, rowY+30, "CHoCH:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"CHoCH_V", x+208, rowY+30, "--", CLR_NEON_RED, 10);
   rowY += 58;

   DrawSection("账户信息", x, w);
   CreateLabel(PANEL_PREFIX+"Bal_L", x+12, rowY+3, "余额:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"Bal_V", x+65, rowY+3, "--", CLR_WHITE, 10);
   CreateLabel(PANEL_PREFIX+"Eq_L", x+12, rowY+30, "净值:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"Eq_V", x+65, rowY+30, "--", CLR_WHITE, 10);
   CreateLabel(PANEL_PREFIX+"PnL_L", x+12, rowY+55, "浮盈:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"PnL_V", x+65, rowY+55, "--", CLR_NEON_GREEN, 10);
   CreateLabel(PANEL_PREFIX+"Pos_L", x+175, rowY+3, "持仓:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"Pos_V", x+215, rowY+3, "0", CLR_NEON_BLUE, 10);
   CreateLabel(PANEL_PREFIX+"Margin_L", x+175, rowY+30, "可用:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"Margin_V", x+215, rowY+30, "--", CLR_WHITE, 10);
   rowY += 78;

   DrawSection("风控状态", x, w);
   CreateRect(PANEL_PREFIX+"RiskBG", x+4, rowY+2, w-8, 58, CLR_SECTION_BG, BORDER_FLAT);
   CreateLabel(PANEL_PREFIX+"RiskLvl", x+12, rowY+5, "风险: 低", CLR_NEON_GREEN, 12);
   CreateLabel(PANEL_PREFIX+"DD_L", x+12, rowY+36, "回撤:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"DD_V", x+65, rowY+36, "0.0%", CLR_NEON_GREEN, 10);
   CreateLabel(PANEL_PREFIX+"CL_L", x+175, rowY+36, "连亏:", CLR_GRAY, 10);
   CreateLabel(PANEL_PREFIX+"CL_V", x+215, rowY+36, "0", CLR_NEON_GREEN, 10);

   ChartRedraw();
   Print("可视化面板创建完成");
}

//+------------------------------------------------------------------+
//| 绘制分区标题                                                       |
//+------------------------------------------------------------------+
void DrawSection(string title, int x, int w)
{
   string n = PANEL_PREFIX+"S_"+title;
   CreateRect(n, x+2, rowY, w-4, 16, CLR_SECTION_BG, BORDER_FLAT);
   CreateLabel(n+"T", x+10, rowY+1, title, CLR_NEON_BLUE, 10);
   CreateRect(n+"L", x+6, rowY+23, w-12, 1, CLR_NEON_BLUE, BORDER_FLAT);
   rowY += 26;
}

//+------------------------------------------------------------------+
//| 更新面板数据                                                       |
//+------------------------------------------------------------------+
void UpdateVisualPanel()
{
   string data[];
   int count = ReadVisualData(data);
   if(count == 0) return;

   string status = GetVal(data, count, "system_status");
   string lastUpd = GetVal(data, count, "last_update");
   string sigAct = GetVal(data, count, "signal_action");
   string sigSym = GetVal(data, count, "signal_symbol");
   string sigEnt = GetVal(data, count, "signal_entry");
   string sigSL = GetVal(data, count, "signal_sl");
   string sigTP = GetVal(data, count, "signal_tp");
   string sigConf = GetVal(data, count, "signal_confidence");
   string rsi = GetVal(data, count, "rsi");
   string macd = GetVal(data, count, "macd");
   string atr = GetVal(data, count, "atr");
   string trend = GetVal(data, count, "trend");
   string smcOB = GetVal(data, count, "smc_ob");
   string smcFVG = GetVal(data, count, "smc_fvg");
   string smcBOS = GetVal(data, count, "smc_bos");
   string smcCH = GetVal(data, count, "smc_choch");
   string accBal = GetVal(data, count, "account_balance");
   string accEq = GetVal(data, count, "account_equity");
   string accPnL = GetVal(data, count, "account_profit");
   string accPos = GetVal(data, count, "account_positions");
   string accMarg = GetVal(data, count, "account_free_margin");
   string rLvl = GetVal(data, count, "risk_level");
   string rDD = GetVal(data, count, "risk_drawdown");
   string rCL = GetVal(data, count, "risk_consecutive_losses");

   // 系统状态
   color sc = CLR_NEON_GREEN; string st = "运行中";
   if(status=="error") { sc = CLR_NEON_RED; st = "异常"; }
   else if(status=="idle") { sc = CLR_GRAY; st = "空闲"; }
   if(status=="running")
      UpdLabel(PANEL_PREFIX+"StatusDot", "●", blinkState ? CLR_NEON_GREEN : CLR_TITLE_BG);
   else
      UpdLabel(PANEL_PREFIX+"StatusDot", "●", sc);
   UpdLabel(PANEL_PREFIX+"StatusText", st, sc);
   string ts = "--:--";
   if(StringLen(lastUpd) >= 16) ts = StringSubstr(lastUpd, 11, 5);
   UpdLabel(PANEL_PREFIX+"LastUpdate", "更新: "+ts, CLR_GRAY);

   // AI 信号
   color ac = CLR_GRAY; string at2 = sigAct;
   if(sigAct=="BUY") { ac=CLR_NEON_GREEN; at2="买入"; }
   else if(sigAct=="SELL") { ac=CLR_NEON_RED; at2="卖出"; }
   else if(sigAct=="CLOSE") { ac=CLR_GOLD; at2="平仓"; }
   else { at2="观望"; }
   UpdLabel(PANEL_PREFIX+"SigAction", at2, ac, 16);
   UpdLabel(PANEL_PREFIX+"SigSymbol", sigSym, CLR_WHITE);
   double entry=StringToDouble(sigEnt), sl=StringToDouble(sigSL), tp=StringToDouble(sigTP), conf=StringToDouble(sigConf);
   UpdLabel(PANEL_PREFIX+"SigEntry", entry>0 ? "入场: "+FmtP(entry) : "入场: --", entry>0 ? CLR_WHITE : CLR_GRAY);
   UpdLabel(PANEL_PREFIX+"SigSL", sl>0 ? "止损: "+FmtP(sl) : "止损: --", sl>0 ? CLR_NEON_RED : CLR_GRAY);
   UpdLabel(PANEL_PREFIX+"SigTP", tp>0 ? "止盈: "+FmtP(tp) : "止盈: --", tp>0 ? CLR_NEON_GREEN : CLR_GRAY);
   UpdLabel(PANEL_PREFIX+"SigConf", conf>0 ? "置信度: "+DoubleToString(conf*100,0)+"%" : "置信度: --", conf>0 ? CLR_NEON_PURPLE : CLR_GRAY);

   // 技术指标
   double rv=StringToDouble(rsi);
   color rc=CLR_NEON_PURPLE; if(rv>70)rc=CLR_NEON_RED; else if(rv<30)rc=CLR_NEON_GREEN;
   UpdLabel(PANEL_PREFIX+"RSI_V", DoubleToString(rv,1), rc);
   double mv=StringToDouble(macd);
   UpdLabel(PANEL_PREFIX+"MACD_V", DoubleToString(mv,5), mv>=0?CLR_NEON_GREEN:CLR_NEON_RED);
   UpdLabel(PANEL_PREFIX+"ATR_V", DoubleToString(StringToDouble(atr),5), CLR_NEON_PURPLE);
   color tc=CLR_GRAY; string tt=trend;
   if(trend=="bullish"){tc=CLR_NEON_GREEN;tt="看涨";} else if(trend=="bearish"){tc=CLR_NEON_RED;tt="看跌";} else{tt="中性";tc=CLR_GOLD;}
   UpdLabel(PANEL_PREFIX+"Trend_V", tt, tc);

   // SMC
   double ov=StringToDouble(smcOB); UpdLabel(PANEL_PREFIX+"OB_V", ov>0?FmtP(ov):"--", ov>0?CLR_ORANGE:CLR_GRAY);
   double fv=StringToDouble(smcFVG); UpdLabel(PANEL_PREFIX+"FVG_V", fv>0?FmtP(fv):"--", fv>0?CLR_ORANGE:CLR_GRAY);
   double bv=StringToDouble(smcBOS); UpdLabel(PANEL_PREFIX+"BOS_V", bv>0?FmtP(bv):"--", bv>0?CLR_NEON_BLUE:CLR_GRAY);
   double cv=StringToDouble(smcCH); UpdLabel(PANEL_PREFIX+"CHoCH_V", cv>0?FmtP(cv):"--", cv>0?CLR_NEON_RED:CLR_GRAY);

   // 账户
   double bal=StringToDouble(accBal), eq=StringToDouble(accEq), pnl=StringToDouble(accPnL), marg=StringToDouble(accMarg);
   int pos=(int)StringToInteger(accPos);
   UpdLabel(PANEL_PREFIX+"Bal_V", "$"+FmtN(bal), CLR_WHITE);
   UpdLabel(PANEL_PREFIX+"Eq_V", "$"+FmtN(eq), CLR_WHITE);
   color pc2=pnl>=0?CLR_NEON_GREEN:CLR_NEON_RED;
   UpdLabel(PANEL_PREFIX+"PnL_V", (pnl>=0?"+":"")+"$"+DoubleToString(MathAbs(pnl),2), pc2);
   UpdLabel(PANEL_PREFIX+"Pos_V", IntegerToString(pos), CLR_NEON_BLUE);
   UpdLabel(PANEL_PREFIX+"Margin_V", "$"+FmtN(marg), CLR_WHITE);

   // 风控
   color rlc=CLR_NEON_GREEN; string rlt="风险: 低";
   if(rLvl=="high"){rlc=CLR_NEON_RED;rlt="风险: 高";} else if(rLvl=="medium"){rlc=CLR_GOLD;rlt="风险: 中";}
   UpdLabel(PANEL_PREFIX+"RiskLvl", rlt, rlc, 12);
   double dd=StringToDouble(rDD);
   color ddc=CLR_NEON_GREEN; if(dd>=0.05)ddc=CLR_NEON_RED; else if(dd>=0.02)ddc=CLR_GOLD;
   UpdLabel(PANEL_PREFIX+"DD_V", DoubleToString(dd*100,1)+"%", ddc);
   int cl2=(int)StringToInteger(rCL);
   color clc=CLR_NEON_GREEN; if(cl2>=3)clc=CLR_NEON_RED; else if(cl2>=2)clc=CLR_GOLD;
   UpdLabel(PANEL_PREFIX+"CL_V", IntegerToString(cl2), clc);

   ChartRedraw();
}

//+------------------------------------------------------------------+
//| 销毁面板                                                           |
//+------------------------------------------------------------------+
void DestroyVisualPanel()
{
   ObjectsDeleteAll(0, PANEL_PREFIX);
   ChartRedraw();
}

//+------------------------------------------------------------------+
//| 读取可视化 CSV 数据                                                |
//+------------------------------------------------------------------+
int ReadVisualData(string &data[])
{
   if(!FileIsExist(VisualFile, FILE_COMMON)) return 0;
   int fh = FileOpen(VisualFile, FILE_READ|FILE_CSV|FILE_COMMON|FILE_ANSI, ',');
   if(fh == INVALID_HANDLE) return 0;
   int count = 0;
   ArrayResize(data, 200);
   if(!FileIsEnding(fh)) { FileReadString(fh); FileReadString(fh); }
   while(!FileIsEnding(fh) && count < 198)
   {
      data[count] = FileReadString(fh);
      data[count+1] = FileReadString(fh);
      count += 2;
   }
   FileClose(fh);
   return count;
}

//+------------------------------------------------------------------+
//| 从数组获取值                                                       |
//+------------------------------------------------------------------+
string GetVal(string &data[], int count, string key)
{
   for(int i = 0; i < count-1; i += 2)
      if(data[i] == key) return data[i+1];
   return "";
}

//+------------------------------------------------------------------+
//| 创建矩形                                                           |
//+------------------------------------------------------------------+
void CreateRect(string name, int x, int y, int w, int h, color clr, ENUM_BORDER_TYPE border)
{
   if(ObjectFind(0,name) >= 0) ObjectDelete(0, name);
   ObjectCreate(0, name, OBJ_RECTANGLE_LABEL, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetInteger(0, name, OBJPROP_XSIZE, w);
   ObjectSetInteger(0, name, OBJPROP_YSIZE, h);
   ObjectSetInteger(0, name, OBJPROP_BGCOLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_BORDER_TYPE, border);
   ObjectSetInteger(0, name, OBJPROP_COLOR, CLR_BORDER);
   ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_BACK, false);
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
}

//+------------------------------------------------------------------+
//| 创建标签                                                           |
//+------------------------------------------------------------------+
void CreateLabel(string name, int x, int y, string text, color clr, int fontSize, string font = "")
{
   if(font == "") font = PanelFont;
   if(ObjectFind(0,name) >= 0) ObjectDelete(0, name);
   ObjectCreate(0, name, OBJ_LABEL, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetString(0, name, OBJPROP_FONT, font);
   ObjectSetInteger(0, name, OBJPROP_FONTSIZE, fontSize);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_ANCHOR, ANCHOR_LEFT_UPPER);
   ObjectSetInteger(0, name, OBJPROP_BACK, false);
   ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
}

//+------------------------------------------------------------------+
//| 更新标签                                                           |
//+------------------------------------------------------------------+
void UpdLabel(string name, string text, color clr, int fontSize = 0, string font = "")
{
   ObjectSetString(0, name, OBJPROP_TEXT, text);
   ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
   if(fontSize > 0) ObjectSetInteger(0, name, OBJPROP_FONTSIZE, fontSize);
   if(font != "") ObjectSetString(0, name, OBJPROP_FONT, font);
}

//+------------------------------------------------------------------+
//| 格式化价格                                                         |
//+------------------------------------------------------------------+
string FmtP(double price)
{
   if(price <= 0) return "--";
   if(price > 1000) return DoubleToString(price, 2);
   if(price > 100) return DoubleToString(price, 3);
   return DoubleToString(price, 5);
}

//+------------------------------------------------------------------+
//| 格式化数字                                                         |
//+------------------------------------------------------------------+
string FmtN(double val)
{
   if(val >= 1000000) return DoubleToString(val/1000000,2)+"M";
   return DoubleToString(val, 2);
}

//+------------------------------------------------------------------+
//| 检查信号文件                                                       |
//+------------------------------------------------------------------+
void CheckSignalFile()
{
   if(!AutoTrade) return;
   if(!FileIsExist(SignalFile, FILE_COMMON)) return;
   int fh = FileOpen(SignalFile, FILE_READ|FILE_CSV|FILE_COMMON|FILE_ANSI, ',');
   if(fh == INVALID_HANDLE) { Print("信号文件打开失败: ", GetLastError()); return; }
   for(int i=0; i<9; i++) FileReadString(fh);
   while(!FileIsEnding(fh))
   {
      string ts = FileReadString(fh);
      string act = FileReadString(fh);
      string sym = FileReadString(fh);
      double ep = FileReadDouble(fh);
      double sl = FileReadDouble(fh);
      double tp = FileReadDouble(fh);
      double lot = FileReadDouble(fh);
      string reason = FileReadString(fh);
      string tf = FileReadString(fh);
      string hash = sym+"_"+act+"_"+DoubleToString(ep)+"_"+ts;
      if(hash == lastSignalHash) continue;
      if(act=="BUY"||act=="SELL") { OpenOrder(sym,act,lot,sl,tp,reason); lastSignalHash=hash; }
      else if(act=="CLOSE") { CloseOrder(sym); lastSignalHash=hash; }
      else if(act=="HOLD") { lastSignalHash=hash; }
   }
   FileClose(fh);
   FileDelete(SignalFile, FILE_COMMON);
}

//+------------------------------------------------------------------+
//| 开仓                                                               |
//+------------------------------------------------------------------+
void OpenOrder(string symbol, string action, double lots, double sl, double tp, string reason)
{
   lots = MathMax(lots, MinLotSize);
   lots = MathMin(lots, MaxLotSize);
   if(HasPos(symbol)) { Print("跳过: ", symbol, " 已有持仓"); return; }
   if(!SymbolSelect(symbol, true)) { Print("跳过: ", symbol, " 不可用"); return; }
   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   MqlTradeRequest req; MqlTradeResult res;
   ZeroMemory(req); ZeroMemory(res);
   req.action = TRADE_ACTION_DEAL;
   req.symbol = symbol;
   req.volume = lots;
   req.deviation = MaxSlippage;
   req.magic = MagicNumber;
   req.comment = StringFormat("AI_%s", StringSubstr(reason, 0, 10));
   if(action=="BUY") { req.type=ORDER_TYPE_BUY; req.price=SymbolInfoDouble(symbol,SYMBOL_ASK); }
   else { req.type=ORDER_TYPE_SELL; req.price=SymbolInfoDouble(symbol,SYMBOL_BID); }
   if(sl > 0) req.sl = NormalizeDouble(sl, digits);
   if(tp > 0) req.tp = NormalizeDouble(tp, digits);
   if(!OrderSend(req, res))
      Print("下单失败 | ", symbol, " ", action, " ", lots, "手 | 错误: ", GetLastError());
   else
      Print("下单成功 | ", symbol, " ", action, " ", lots, "手 @ ", res.price, " | 单号: ", res.order);
}

//+------------------------------------------------------------------+
//| 平仓                                                               |
//+------------------------------------------------------------------+
void CloseOrder(string symbol)
{
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != MagicNumber) continue;
      MqlTradeRequest req; MqlTradeResult res;
      ZeroMemory(req); ZeroMemory(res);
      req.action = TRADE_ACTION_DEAL;
      req.symbol = symbol;
      req.volume = PositionGetDouble(POSITION_VOLUME);
      req.deviation = MaxSlippage;
      req.magic = MagicNumber;
      req.position = ticket;
      req.comment = "AI_平仓";
      if(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)
         { req.type=ORDER_TYPE_SELL; req.price=SymbolInfoDouble(symbol,SYMBOL_BID); }
      else
         { req.type=ORDER_TYPE_BUY; req.price=SymbolInfoDouble(symbol,SYMBOL_ASK); }
      if(!OrderSend(req, res))
         Print("平仓失败 | 单号: ", ticket, " | 错误: ", GetLastError());
      else
         Print("平仓成功 | 单号: ", ticket, " | 盈亏: ", PositionGetDouble(POSITION_PROFIT));
   }
}

//+------------------------------------------------------------------+
//| 检查是否有持仓                                                     |
//+------------------------------------------------------------------+
bool HasPos(string symbol)
{
   for(int i=0; i<PositionsTotal(); i++)
      if(PositionGetSymbol(i)==symbol && PositionGetInteger(POSITION_MAGIC)==MagicNumber) return true;
   return false;
}

//+------------------------------------------------------------------+
//| 写入账户状态                                                       |
//+------------------------------------------------------------------+
void WriteStatus()
{
   int fh = FileOpen(StatusFile, FILE_WRITE|FILE_CSV|FILE_COMMON|FILE_ANSI, ',');
   if(fh == INVALID_HANDLE) { Print("状态文件写入失败: ", GetLastError()); return; }
   FileWrite(fh, "timestamp","balance","equity","free_margin","margin_level","profit","positions_count","positions_detail");
   double bal=AccountInfoDouble(ACCOUNT_BALANCE), eq=AccountInfoDouble(ACCOUNT_EQUITY);
   double fm=AccountInfoDouble(ACCOUNT_MARGIN_FREE), ml=AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
   double pf=AccountInfoDouble(ACCOUNT_PROFIT);
   int pc=0; string pd="";
   for(int i=0; i<PositionsTotal(); i++)
   {
      ulong t=PositionGetTicket(i); if(t==0) continue;
      if(PositionGetInteger(POSITION_MAGIC)!=MagicNumber) continue;
      pc++;
      if(pd!="") pd += "|";
      pd += StringFormat("%s_%s_%s_%s_%s",
         PositionGetString(POSITION_SYMBOL),
         (PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)?"BUY":"SELL",
         DoubleToString(PositionGetDouble(POSITION_VOLUME),2),
         DoubleToString(PositionGetDouble(POSITION_PRICE_CURRENT),5),
         DoubleToString(PositionGetDouble(POSITION_PROFIT),2));
   }
   if(pd=="") pd="无";
   FileWrite(fh, TimeToString(TimeCurrent(),TIME_DATE|TIME_SECONDS),
      DoubleToString(bal,2), DoubleToString(eq,2), DoubleToString(fm,2),
      DoubleToString(ml,1), DoubleToString(pf,2), IntegerToString(pc), pd);
   FileClose(fh);
}
//+------------------------------------------------------------------+
