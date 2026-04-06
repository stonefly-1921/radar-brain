# -*- coding: utf-8 -*-
"""
Agent Loop 主循环
整合：意图路由 + 记忆层 + 知识层 + Skill 执行
"""
import json
from typing import Any

from .llm import create_llm_provider, LLMProvider, LLMResponse
from .tools import ToolExecutor, get_executor
from .memory import Memory, get_memory
from .knowledge import get_knowledge, KnowledgeLayer
from .intent import IntentRouter, INTENT_GENERAL, INTENT_RADAR_COMMAND, INTENT_KNOWLEDGE
from .config import get_config


class AgentLoop:
    """
    Agent 主循环

    流程：
    1. 接收用户输入
    2. 意图识别（IntentRouter）
       - radar_command → 执行 Tool
       - knowledge → 查询知识层
       - general → 直接 LLM 对话
    3. 存储对话到 Memory
    4. 返回回复
    """

    def __init__(
        self,
        llm: LLMProvider | None = None,
        executor: ToolExecutor | None = None,
        memory: Memory | None = None,
        knowledge: KnowledgeLayer | None = None,
    ):
        self.llm = llm or create_llm_provider()
        self.executor = executor or get_executor()
        self.memory = memory or get_memory()
        self.knowledge = knowledge or get_knowledge()
        self.intent_router = IntentRouter(
            llm=self.llm,
            memory=self.memory,
            knowledge=self.knowledge,
        )

    def run(self, user_input: str) -> str:
        """
        处理一条用户输入，返回最终回复
        """
        # Step 1: 意图识别
        intent_result = self.intent_router.route(user_input)

        response_text = ""

        # Step 2: 根据意图类型处理
        if intent_result.intent == INTENT_RADAR_COMMAND:
            response_text = self._handle_radar_command(intent_result)
        elif intent_result.intent == INTENT_KNOWLEDGE:
            response_text = self._handle_knowledge(intent_result)
        else:
            response_text = self._handle_general(user_input)

        # Step 3: 存储对话
        self.memory.add_message("user", user_input)
        self.memory.add_message("assistant", response_text)

        return response_text

    def _handle_radar_command(self, intent_result) -> str:
        """处理雷达控制意图"""
        # 获取 Tools 定义
        tools = self.executor.get_all_tools()

        # 构建消息
        system_prompt = self._build_system_prompt()
        messages = self._build_messages_with_context(system_prompt, intent_result)

        # 首次 LLM 调用
        response = self.llm.chat(messages, tools=tools)

        # 如果有 Tool Calls，执行
        if response.tool_calls:
            tool_result = self._execute_tool_calls(response.tool_calls)

            # 将 Tool 结果注入上下文
            messages.append({
                "role": "assistant",
                "content": response.content,
            })
            messages.append({
                "role": "user",
                "content": f"Tool 执行结果：{json.dumps(tool_result, ensure_ascii=False)}",
            })

            # 再次 LLM 生成回复
            response = self.llm.chat(messages)

        return response.content if response.content else "操作完成。"

    def _handle_knowledge(self, intent_result) -> str:
        """处理知识查询意图"""
        knowledge_results = intent_result.knowledge_results or []

        if not knowledge_results:
            return "抱歉，知识库中没有找到相关内容。"

        # 构造知识上下文
        knowledge_text = "\n\n".join([
            f"【知识{i+1}】{r.content}"
            for i, r in enumerate(knowledge_results)
        ])

        # 构建消息，让 LLM 基于知识生成回答
        system_prompt = self._build_system_prompt()
        messages = [
            {"role": "system", "content": system_prompt + "\n\n" + knowledge_text},
        ]
        # 添加近期对话
        for msg in self.memory.get_recent_messages(10):
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": intent_result.params.get("query", "")})

        response = self.llm.chat(messages, temperature=0.7)

        return response.content if response.content else "基于知识库，我找到了相关信息。"

    def _handle_general(self, user_input: str) -> str:
        """处理通用对话意图"""
        system_prompt = self._build_system_prompt()
        messages = self._build_messages_with_context(system_prompt, None)
        messages.append({"role": "user", "content": user_input})

        response = self.llm.chat(messages)

        return response.content if response.content else "好的。"

    def _execute_tool_calls(self, tool_calls: list[dict]) -> list[dict]:
        """执行 Tool Calls"""
        results = []
        context = {
            "radar_state": self.memory.get_state(),
        }

        for tc in tool_calls:
            name = tc.get("name", "")
            arguments = tc.get("arguments", {})
            result = self.executor.execute_tool(name, arguments, context)
            results.append({
                "tool": name,
                "success": result.success,
                "output": result.output,
                "error": result.error,
            })

        return results

    def _build_system_prompt(self) -> str:
        """构建 System Prompt"""
        ctx = self.memory.build_context()
        parts = []

        if ctx.get("identity"):
            parts.append(f"【Identity】\n{ctx['identity']}")

        if ctx.get("protocol"):
            parts.append(f"【工作规范】\n{ctx['protocol']}")

        radar_state = ctx.get("radar_state", {})
        if radar_state:
            parts.append(f"【当前雷达状态】\n{json.dumps(radar_state, indent=2, ensure_ascii=False)}")

        if not parts:
            return "你是雷达智能控制助手。"

        return "\n\n".join(parts)

    def _build_messages_with_context(self, system_prompt: str, intent_result) -> list[dict]:
        """构建消息列表，包含上下文"""
        messages = [{"role": "system", "content": system_prompt}]

        # 添加近期对话历史
        for msg in self.memory.get_recent_messages(20):
            messages.append({"role": msg["role"], "content": msg["content"]})

        return messages


# ==================== 交互式运行 ====================

def run_interactive():
    """交互式运行 Agent"""
    agent = AgentLoop()

    print("=" * 50)
    print("雷达智能脑 Agent - 交互模式")
    print("输入 'quit' 退出")
    print("=" * 50)

    while True:
        try:
            user_input = input("\n用户: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n退出。")
            break

        if not user_input:
            continue

        if user_input.lower() in ["quit", "exit", "q"]:
            print("退出。")
            break

        try:
            response = agent.run(user_input)
            print(f"\n助手: {response}\n")
        except Exception as e:
            print(f"\n[错误] {str(e)}\n")


def run_once(user_input: str) -> str:
    """单次运行 Agent"""
    agent = AgentLoop()
    return agent.run(user_input)


if __name__ == "__main__":
    run_interactive()
