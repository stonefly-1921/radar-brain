# -*- coding: utf-8 -*-
"""
意图识别 + Skill 路由
"""
import json
from dataclasses import dataclass

from .llm import LLMProvider, LLMResponse
from .memory import Memory
from .knowledge import KnowledgeLayer, get_knowledge


# 预定义的 Intent 类型
INTENT_GENERAL = "general"           # 通用对话（闲聊、问候等）
INTENT_RADAR_COMMAND = "radar_command"  # 雷达控制
INTENT_KNOWLEDGE = "knowledge"        # 领域知识查询


SYSTEM_PROMPT = """你是一个雷达智能控制助手。用户输入后，先判断用户意图：

- radar_command: 雷达操作相关（设置模式、天线角度、查询状态、跟踪目标等）
- knowledge: 询问雷达领域知识（操作手册、战术规则、设备参数等）
- general: 闲聊、问候、天气等无关内容

只返回 JSON，不要其他内容：
{"intent": "intent_type", "params": {...}}

params 根据 intent 类型不同：
- radar_command: 提取关键参数（如模式、角度、扇区等）
- knowledge: 提取查询关键词
- general: {}"""


class IntentRouter:
    """
    意图识别 + Skill 路由
    """

    def __init__(
        self,
        llm: LLMProvider,
        memory: Memory | None = None,
        knowledge: KnowledgeLayer | None = None,
    ):
        self.llm = llm
        self.memory = memory
        self.knowledge = knowledge or get_knowledge()

    def route(self, user_input: str) -> "IntentResult":
        """
        路由用户输入

        Returns:
            IntentResult {
                intent: str,      # intent 类型
                skill: str,       # 匹配的 skill
                action: str | None,
                params: dict,
                knowledge_results: list | None,  # 如果是 knowledge intent
                confidence: float,
            }
        """
        # Step 1: LLM 意图分类
        intent_data = self._classify_intent(user_input)

        intent = intent_data.get("intent", INTENT_GENERAL)
        params = intent_data.get("params", {})

        # Step 2: 根据 intent 类型处理
        if intent == INTENT_RADAR_COMMAND:
            return IntentResult(
                intent=intent,
                skill="radar_command",
                action=params.get("action"),
                params=params,
                knowledge_results=None,
                confidence=0.9,
            )

        elif intent == INTENT_KNOWLEDGE:
            # 从知识层查询
            query = params.get("query", user_input)
            knowledge_results = self.knowledge.query(query, top_k=5)
            return IntentResult(
                intent=intent,
                skill="knowledge",
                action="query",
                params={"query": query},
                knowledge_results=knowledge_results,
                confidence=0.8,
            )

        else:
            return IntentResult(
                intent=intent,
                skill="general",
                action=None,
                params={},
                knowledge_results=None,
                confidence=0.7,
            )

    def _classify_intent(self, user_input: str) -> dict:
        """
        调用 LLM 进行意图分类
        """
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_input},
        ]

        try:
            response = self.llm.chat(messages, temperature=0)
            text = response.content.strip()

            # 尝试解析 JSON
            try:
                # 去掉可能的 markdown 代码块
                if text.startswith("```"):
                    text = text.split("```")[1]
                    if text.startswith("json"):
                        text = text[4:]
                return json.loads(text)
            except json.JSONDecodeError:
                # 解析失败，降级为 general
                return {"intent": INTENT_GENERAL, "params": {}}

        except Exception as e:
            # LLM 调用失败，降级为 general
            return {"intent": INTENT_GENERAL, "params": {}}


@dataclass
class IntentResult:
    """意图识别结果"""
    intent: str
    skill: str
    action: str | None
    params: dict
    knowledge_results: list | None
    confidence: float


@dataclass
class IntentResult:
    """意图识别结果"""
    intent: str
    skill: str
    action: str | None
    params: dict
    knowledge_results: list | None
    confidence: float
