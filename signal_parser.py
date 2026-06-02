# -*- coding: utf-8 -*-
"""
信号解析模块 - 解析和校验 AI 返回的交易信号
v2: 支持 SMC 结构 + 新 JSON 字段
"""

import logging

logger = logging.getLogger(__name__)

VALID_ACTIONS = {"BUY", "SELL", "HOLD", "CLOSE"}
VALID_ENTRY_TYPES = {"market", "limit"}
VALID_REGIMES = {"trending_up", "trending_down", "ranging", "volatile"}
VALID_BIASES = {"bullish", "bearish", "neutral"}
VALID_SESSIONS = {"london", "new_york", "overlap", "asian"}
VALID_RISK_LEVELS = {"low", "medium", "high"}


class SignalParser:
    """信号解析器 v2"""

    def __init__(self, symbols):
        self.valid_symbols = set(s.upper() for s in symbols)

    def parse(self, ai_data):
        """
        解析 AI 返回的 JSON 数据
        返回: {
            "market_analysis": {...},
            "smc_structures": {...},
            "signals": [valid_signal, ...],
            "risk_assessment": {...},
            "errors": [str, ...]
        }
        """
        result = {
            "market_analysis": {},
            "smc_structures": {},
            "signals": [],
            "risk_assessment": {},
            "errors": [],
        }

        if not isinstance(ai_data, dict):
            result["errors"].append("AI 返回数据不是有效的字典")
            return result

        # 解析 market_analysis
        result["market_analysis"] = self._parse_market_analysis(ai_data.get("market_analysis", {}))

        # 解析 smc_structures
        result["smc_structures"] = self._parse_smc_structures(ai_data.get("smc_structures", {}))

        # 解析 risk_assessment
        result["risk_assessment"] = self._parse_risk_assessment(ai_data.get("risk_assessment", {}))

        # 解析 signals
        signals = ai_data.get("signals", [])
        if not isinstance(signals, list):
            result["errors"].append("signals 字段不是数组")
            return result

        for i, sig in enumerate(signals):
            parsed = self._parse_single_signal(sig, i)
            if parsed:
                result["signals"].append(parsed)

        return result

    def _parse_market_analysis(self, analysis):
        """解析市场分析"""
        if not isinstance(analysis, dict):
            return {}

        return {
            "regime": self._validate_enum(analysis.get("regime", ""), VALID_REGIMES, "ranging"),
            "h1_bias": self._validate_enum(analysis.get("h1_bias", ""), VALID_BIASES, "neutral"),
            "m15_structure": str(analysis.get("m15_structure", "")),
            "m5_setup": str(analysis.get("m5_setup", "")),
            "session": self._validate_enum(analysis.get("session", ""), VALID_SESSIONS, "asian"),
            "spread_ok": bool(analysis.get("spread_ok", True)),
            "confidence": self._clamp_float(analysis.get("confidence", 0), 0, 1),
        }

    def _parse_smc_structures(self, smc):
        """解析 SMC 结构"""
        if not isinstance(smc, dict):
            return {}

        result = {
            "order_blocks": [],
            "fair_value_gaps": [],
            "structure_breaks": [],
        }

        # Order Blocks
        for ob in smc.get("order_blocks", []):
            if isinstance(ob, dict):
                result["order_blocks"].append({
                    "type": self._validate_enum(ob.get("type", ""), {"bullish", "bearish"}, "bullish"),
                    "timeframe": str(ob.get("timeframe", "M15")),
                    "price_range": self._parse_price_range(ob.get("price_range", [])),
                    "status": self._validate_enum(ob.get("status", ""), {"fresh", "tested", "invalidated"}, "fresh"),
                })

        # Fair Value Gaps
        for fvg in smc.get("fair_value_gaps", []):
            if isinstance(fvg, dict):
                result["fair_value_gaps"].append({
                    "type": self._validate_enum(fvg.get("type", ""), {"bullish", "bearish"}, "bullish"),
                    "timeframe": str(fvg.get("timeframe", "M15")),
                    "price_range": self._parse_price_range(fvg.get("price_range", [])),
                    "status": self._validate_enum(fvg.get("status", ""), {"open", "filled", "partial"}, "open"),
                })

        # Structure Breaks
        for brk in smc.get("structure_breaks", []):
            if isinstance(brk, dict):
                result["structure_breaks"].append({
                    "type": self._validate_enum(brk.get("type", ""), {"BOS", "CHoCH"}, "BOS"),
                    "direction": self._validate_enum(brk.get("direction", ""), {"bullish", "bearish"}, "bullish"),
                    "timeframe": str(brk.get("timeframe", "M15")),
                    "price": self._to_float(brk.get("price", 0)),
                })

        return result

    def _parse_risk_assessment(self, risk):
        """解析风险评估"""
        if not isinstance(risk, dict):
            return {}

        return {
            "reversal_risk": self._validate_enum(risk.get("reversal_risk", ""), VALID_RISK_LEVELS, "medium"),
            "reversal_reasons": self._parse_string_array(risk.get("reversal_reasons", [])),
            "confluence_score": int(self._clamp_float(risk.get("confluence_score", 0), 0, 10)),
            "htf_alignment": bool(risk.get("htf_alignment", True)),
            "risk_alert": str(risk.get("risk_alert", "")) if risk.get("risk_alert") else None,
        }

    def _parse_single_signal(self, sig, index):
        """解析单个交易信号"""
        prefix = f"Signal[{index}]"

        if not isinstance(sig, dict):
            logger.warning("%s: not a valid dict", prefix)
            return None

        # 必需字段检查
        symbol = str(sig.get("symbol", "")).upper().strip()
        action = str(sig.get("action", "")).upper().strip()

        if not symbol:
            logger.warning("%s: missing symbol", prefix)
            return None

        # 品种名称标准化
        if symbol not in self.valid_symbols:
            matched = False
            for valid_sym in self.valid_symbols:
                if valid_sym.startswith(symbol) or symbol.startswith(valid_sym):
                    symbol = valid_sym
                    matched = True
                    break
            if not matched:
                logger.warning("%s: symbol %s not in monitoring list", prefix, symbol)
                return None

        if action not in VALID_ACTIONS:
            logger.warning("%s: invalid action: %s", prefix, action)
            return None

        # HOLD 和 CLOSE 不需要价格字段
        if action in ("HOLD", "CLOSE"):
            return {
                "symbol": symbol,
                "action": action,
                "entry_type": "market",
                "entry_price": 0.0,
                "stop_loss": 0.0,
                "take_profit": 0.0,
                "lot_size": 0.0,
                "sl_pips": 0,
                "tp_pips": 0,
                "rr_ratio": 0.0,
                "confidence": 0.0,
                "reason_codes": [],
                "invalidation": [],
                "ttl_minutes": 30,
            }

        # BUY/SELL 信号
        entry_type = self._validate_enum(sig.get("entry_type", "market"), VALID_ENTRY_TYPES, "market")
        entry_price = self._to_float(sig.get("entry_price", 0))
        stop_loss = self._to_float(sig.get("stop_loss", 0))
        take_profit = self._to_float(sig.get("take_profit", 0))
        lot_size = self._to_float(sig.get("lot_size", 0))
        sl_pips = int(self._to_float(sig.get("sl_pips", 0)))
        tp_pips = int(self._to_float(sig.get("tp_pips", 0)))
        rr_ratio = self._to_float(sig.get("rr_ratio", 0))
        confidence = self._clamp_float(sig.get("confidence", 0), 0, 1)
        reason_codes = self._parse_string_array(sig.get("reason_codes", []))
        invalidation = self._parse_string_array(sig.get("invalidation", []))
        ttl_minutes = int(self._to_float(sig.get("ttl_minutes", 30)))

        if entry_price <= 0:
            logger.warning("%s: entry_price invalid: %s", prefix, sig.get("entry_price"))
            return None

        if stop_loss <= 0:
            logger.warning("%s: stop_loss invalid or missing", prefix)
            return None

        # 止损方向检查
        if action == "BUY" and stop_loss >= entry_price:
            logger.warning("%s: BUY but stop_loss >= entry_price", prefix)
            return None
        if action == "SELL" and stop_loss <= entry_price:
            logger.warning("%s: SELL but stop_loss <= entry_price", prefix)
            return None

        # 置信度检查
        if confidence < 0.6:
            logger.warning("%s: confidence too low: %.2f", prefix, confidence)
            return None

        return {
            "symbol": symbol,
            "action": action,
            "entry_type": entry_type,
            "entry_price": round(entry_price, 5),
            "stop_loss": round(stop_loss, 5),
            "take_profit": round(take_profit, 5),
            "lot_size": round(lot_size, 2),
            "sl_pips": sl_pips,
            "tp_pips": tp_pips,
            "rr_ratio": round(rr_ratio, 2),
            "confidence": round(confidence, 2),
            "reason_codes": reason_codes,
            "invalidation": invalidation,
            "ttl_minutes": ttl_minutes,
        }

    @staticmethod
    def _validate_enum(value, valid_set, default):
        """验证枚举值"""
        if value in valid_set:
            return value
        return default

    @staticmethod
    def _to_float(val):
        """安全转换为 float"""
        try:
            return float(val)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _clamp_float(val, min_val, max_val):
        """将浮点数限制在范围内"""
        try:
            return max(min_val, min(max_val, float(val)))
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _parse_price_range(val):
        """解析价格区间 [low, high]"""
        if isinstance(val, list) and len(val) == 2:
            try:
                return [float(val[0]), float(val[1])]
            except (TypeError, ValueError):
                pass
        return [0.0, 0.0]

    @staticmethod
    def _parse_string_array(val):
        """解析字符串数组"""
        if isinstance(val, list):
            return [str(item) for item in val if item]
        return []
