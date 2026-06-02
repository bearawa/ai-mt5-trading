# -*- coding: utf-8 -*-
"""
AI 客户端模块 - 封装 DeepSeek API 调用（OpenAI 兼容格式）
v3: 适配 deepseek-reasoner 模型（支持 reasoning_content）
"""

import requests
import json
import time
import re
import logging

logger = logging.getLogger(__name__)


class MiMoClient:
    """DeepSeek API 客户端"""

    def __init__(self, api_key, base_url, model, temperature=0.1,
                 max_tokens=4000, timeout=60, max_retries=3):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_retries = max_retries
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        self.conversation_history = []

        # 使用 Session 显式设置代理，避免 Windows 注册表代理格式问题
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.proxies = {
            "http": "http://127.0.0.1:7893",
            "https": "http://127.0.0.1:7893",
        }

    def reset_conversation(self):
        """重置对话历史（每轮交易决策独立）"""
        self.conversation_history = []

    def chat(self, system_prompt, user_message):
        """
        调用 AI API
        返回: (success: bool, content: str, error: str|None)
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
        }

        # deepseek-reasoner 不支持 temperature 参数
        if "reasoner" not in self.model:
            payload["temperature"] = self.temperature

        # DeepSeek 可能不支持 response_format，不添加该参数
        # 在 System Prompt 中已强调只输出 JSON

        url = f"{self.base_url}/chat/completions"

        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info("AI call attempt %d...", attempt)
                response = self.session.post(
                    url,
                    headers=self.headers,
                    json=payload,
                    timeout=self.timeout,
                )

                if response.status_code == 200:
                    data = response.json()
                    message = data["choices"][0]["message"]
                    content = message.get("content", "") or ""
                    reasoning = message.get("reasoning_content", "")

                    usage = data.get("usage", {})
                    logger.info("AI response OK | prompt=%s completion=%s reasoning=%s",
                                usage.get("prompt_tokens", "?"),
                                usage.get("completion_tokens", "?"),
                                usage.get("reasoning_tokens", "?"))

                    # reasoner 模型的思考链
                    if reasoning:
                        logger.info("AI reasoning: %d chars", len(reasoning))
                        logger.debug("AI reasoning: %s", reasoning[:500])

                    # content 为空时从 reasoning 提取
                    if not content and reasoning:
                        logger.warning("Content empty, extracting from reasoning")
                        content = reasoning

                    return True, content, None

                elif response.status_code == 401:
                    error_msg = "API Key invalid"
                    logger.error(error_msg)
                    return False, None, error_msg

                elif response.status_code == 429:
                    wait_time = min(2 ** attempt * 5, 60)
                    logger.warning("Rate limited, waiting %d seconds...", wait_time)
                    time.sleep(wait_time)
                    continue

                else:
                    logger.warning("API returned %d: %s", response.status_code, response.text[:200])
                    if attempt < self.max_retries:
                        time.sleep(2 ** attempt)
                        continue
                    return False, None, f"API error: HTTP {response.status_code}"

            except requests.exceptions.Timeout:
                logger.warning("API timeout (attempt %d)", attempt)
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt)
                    continue
                return False, None, "API call timeout"

            except requests.exceptions.ConnectionError as e:
                logger.error("API connection error: %s", e)
                if attempt < self.max_retries:
                    time.sleep(5)
                    continue
                return False, None, f"API connection failed: {e}"

            except Exception as e:
                logger.error("API call exception: %s", e)
                return False, None, f"Unknown error: {e}"

        return False, None, "Max retries reached"

    def parse_json_response(self, content):
        """
        解析 AI 返回的 JSON 内容（增强鲁棒性）
        返回: (success: bool, data: dict|None, error: str|None)
        """
        if not content:
            return False, None, "AI response is empty"

        # 清理内容
        content = content.strip()

        # 方法 1: 直接解析
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                return True, data, None
            if isinstance(data, list) and len(data) > 0:
                # reasoner 模型可能返回数组, 尝试合并为标准格式
                return True, self._merge_array_response(data), None
        except json.JSONDecodeError:
            pass

        # 方法 2: 提取 markdown 代码块
        json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1).strip())
                if isinstance(data, dict):
                    return True, data, None
                if isinstance(data, list) and len(data) > 0:
                    return True, self._merge_array_response(data), None
            except json.JSONDecodeError:
                # 尝试修复截断的 JSON
                json_text = json_match.group(1).strip()
                open_b = json_text.count('{') - json_text.count('}')
                open_s = json_text.count('[') - json_text.count(']')
                if open_b > 0 or open_s > 0:
                    json_text += ']' * max(0, open_s)
                    json_text += '}' * max(0, open_b)
                    try:
                        data = json.loads(json_text)
                        if isinstance(data, (dict, list)):
                            if isinstance(data, list):
                                data = self._merge_array_response(data)
                            return True, data, None
                    except json.JSONDecodeError:
                        pass

        # 方法 3: 找第一个 { 和最后一个 }
        first_brace = content.find("{")
        last_brace = content.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            json_str = content[first_brace:last_brace + 1]
            try:
                data = json.loads(json_str)
                if isinstance(data, dict):
                    return True, data, None
            except json.JSONDecodeError:
                pass

        # 方法 3b: 修复被截断的 JSON (reasoner 模型 token 限制)
        if first_brace != -1:
            json_str = content[first_brace:]
            # 移除尾部不完整的内容
            json_str = re.sub(r'"[^"]*$', '"', json_str)  # 截断的字符串
            json_str = re.sub(r',\s*$', '', json_str)       # 尾部逗号
            # 补全缺失的括号
            open_braces = json_str.count('{') - json_str.count('}')
            open_brackets = json_str.count('[') - json_str.count(']')
            if open_braces > 0 or open_brackets > 0:
                json_str += ']' * max(0, open_brackets)
                json_str += '}' * max(0, open_braces)
                logger.warning("Repaired truncated JSON: added %d braces, %d brackets", open_braces, open_brackets)
                try:
                    data = json.loads(json_str)
                    if isinstance(data, (dict, list)):
                        if isinstance(data, list) and len(data) > 0:
                            data = self._merge_array_response(data)
                        return True, data, None
                except json.JSONDecodeError:
                    pass

        # 方法 4: 尝试修复常见 JSON 错误
        # 移除尾部逗号
        cleaned = re.sub(r",\s*}", "}", content)
        cleaned = re.sub(r",\s*]", "]", cleaned)
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                return True, data, None
        except json.JSONDecodeError:
            pass

        # 方法 5: 从代码块中提取并修复
        if json_match:
            json_content = json_match.group(1).strip()
            json_content = re.sub(r",\s*}", "}", json_content)
            json_content = re.sub(r",\s*]", "]", json_content)
            try:
                data = json.loads(json_content)
                if isinstance(data, dict):
                    return True, data, None
            except json.JSONDecodeError:
                pass

        return False, None, f"Cannot parse JSON from AI response: {content[:300]}..."

    def _merge_array_response(self, data):
        """将 reasoner 返回的数组格式合并为标准 dict 格式"""
        # 情况1: 第一个元素已有完整结构
        if isinstance(data[0], dict) and "signals" in data[0] and "market_analysis" in data[0]:
            # 合并所有元素的 signals
            all_signals = []
            for item in data:
                if isinstance(item, dict) and "signals" in item:
                    all_signals.extend(item["signals"])
                elif isinstance(item, dict) and "symbol" in item:
                    # 每个元素本身就是一个信号
                    all_signals.append(item)
            result = dict(data[0])
            result["signals"] = all_signals
            return result

        # 情况2: 每个元素是一个品种的独立分析
        all_signals = []
        first_analysis = {}
        first_risk = {}
        for item in data:
            if not isinstance(item, dict):
                continue
            if not first_analysis and "market_analysis" in item:
                first_analysis = item.get("market_analysis", {})
            if not first_risk and "risk_assessment" in item:
                first_risk = item.get("risk_assessment", {})
            # 提取信号
            if "signals" in item:
                all_signals.extend(item["signals"])
            elif "action" in item:
                all_signals.append(item)

        return {
            "market_analysis": first_analysis,
            "smc_structures": data[0].get("smc_structures", {}),
            "signals": all_signals,
            "risk_assessment": first_risk,
        }
