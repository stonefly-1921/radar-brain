# -*- coding: utf-8 -*-
"""
LLM 接口抽象层
支持 Ollama 本地模型和 MiniMax 云端 API
"""
import json
import time
import requests
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from .config import get_config


@dataclass
class LLMResponse:
    """LLM 响应"""
    content: str                          # 文本内容
    tool_calls: list[dict] | None = None  # Tool Call 列表（如果有）
    raw: dict | None = None               # 原始响应


@dataclass
class ToolCall:
    """Tool Call 定义"""
    name: str
    arguments: dict


class LLMProvider(ABC):
    """LLM Provider 抽象接口"""

    @abstractmethod
    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """
        发送对话请求

        Args:
            messages: [{"role": "user/assistant/system", "content": "..."}]
            tools: OpenAI 格式的 tool 定义列表
            temperature: 温度参数

        Returns:
            LLMResponse
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        pass


class OllamaProvider(LLMProvider):
    """Ollama 本地模型 Provider"""

    def __init__(
        self,
        model: str = "gemma4:e4b",
        base_url: str = "http://127.0.0.1:11434",
        timeout: int = 120,
    ):
        self.model = model
        self.base_url = base_url
        self.timeout = timeout

    def get_name(self) -> str:
        return f"ollama/{self.model}"

    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        # 构建请求
        payload = {
            "model": self.model,
            "messages": messages,
            "options": {
                "temperature": temperature,
            },
            "stream": False,
        }

        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/api/chat"

        try:
            resp = requests.post(url, json=payload, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.RequestException as e:
            return LLMResponse(
                content=f"[Ollama 请求失败] {str(e)}",
                tool_calls=None,
                raw=None,
            )

        # 解析响应
        assistant_msg = data.get("message", {})
        content = assistant_msg.get("content", "")

        # 检查 tool_calls
        tool_calls = None
        if "tool_calls" in assistant_msg and assistant_msg["tool_calls"]:
            tool_calls = []
            for tc in assistant_msg["tool_calls"]:
                func = tc.get("function", {})
                tool_calls.append({
                    "name": func.get("name", ""),
                    "arguments": func.get("arguments", {}),
                })

        return LLMResponse(content=content, tool_calls=tool_calls, raw=data)


class MiniMaxProvider(LLMProvider):
    """MiniMax API Provider"""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.minimax.chat/v1",
        model: str = "MiniMax-Text-01",
        timeout: int = 120,
    ):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout = timeout

    def get_name(self) -> str:
        return f"minimax/{self.model}"

    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        if not self.api_key:
            return LLMResponse(
                content="[MiniMax API] 未配置 API Key，请在 config.yaml 中设置",
                tool_calls=None,
                raw=None,
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }

        if tools:
            payload["tools"] = tools

        try:
            resp = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.RequestException as e:
            return LLMResponse(
                content=f"[MiniMax API 请求失败] {str(e)}",
                tool_calls=None,
                raw=None,
            )

        # 解析响应
        choices = data.get("choices", [])
        if not choices:
            return LLMResponse(content="[MiniMax API] 无有效响应", tool_calls=None, raw=data)

        delta = choices[0].get("message", {})
        content = delta.get("content", "")

        # 检查 tool_calls
        tool_calls = None
        if "tool_calls" in delta and delta["tool_calls"]:
            tool_calls = []
            for tc in delta["tool_calls"]:
                func = tc.get("function", {})
                tool_calls.append({
                    "name": func.get("name", ""),
                    "arguments": json.loads(func.get("arguments", "{}")),
                })

        return LLMResponse(content=content, tool_calls=tool_calls, raw=data)


# ==================== Provider 工厂 ====================

def create_llm_provider(provider: str | None = None) -> LLMProvider:
    """
    创建 LLM Provider 实例

    Args:
        provider: "ollama" | "minimax"，None 则从配置读取

    Returns:
        LLMProvider 实例
    """
    if provider is None:
        cfg = get_config()
        provider = cfg.model_provider

    if provider == "ollama":
        cfg = get_config()
        return OllamaProvider(
            model=cfg.ollama.model,
            base_url=cfg.ollama.base_url,
            timeout=cfg.ollama.timeout,
        )
    elif provider == "minimax":
        cfg = get_config()
        return MiniMaxProvider(
            api_key=cfg.minimax.api_key,
            base_url=cfg.minimax.base_url,
            model=cfg.minimax.model,
            timeout=cfg.minimax.timeout,
        )
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")
