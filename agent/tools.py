# -*- coding: utf-8 -*-
"""
Tool 定义和执行器
"""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """Tool 执行结果"""
    success: bool
    output: str
    error: str | None = None


class Skill(ABC):
    """Skill 抽象基类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Skill 名称"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Skill 描述"""
        pass

    @abstractmethod
    def get_tools(self) -> list[dict]:
        """
        返回可用工具定义（OpenAI Function Calling 格式）
        供 LLM 理解有哪些工具可用
        """
        pass

    @abstractmethod
    def execute(self, action: str, params: dict, context: dict) -> ToolResult:
        """
        执行具体动作

        Args:
            action: 动作名称（对应 tool name）
            params: 参数字典
            context: 上下文（包含 radar_state 等）

        Returns:
            ToolResult
        """
        pass

    def get_state(self) -> dict:
        """获取当前状态（可选实现）"""
        return {}


class ToolExecutor:
    """
    Tool 执行器
    负责管理所有 Skill 并执行 Tool 调用
    """

    def __init__(self):
        self.skills: dict[str, Skill] = {}

    def register_skill(self, skill: Skill):
        """注册一个 Skill"""
        self.skills[skill.name] = skill

    def get_all_tools(self) -> list[dict]:
        """获取所有 Skill 的工具定义"""
        tools = []
        for skill in self.skills.values():
            tools.extend(skill.get_tools())
        return tools

    def get_skill(self, name: str) -> Skill | None:
        """根据名称获取 Skill"""
        return self.skills.get(name)

    def execute_tool(
        self,
        tool_name: str,
        arguments: dict,
        context: dict,
    ) -> ToolResult:
        """
        执行一个 Tool 调用

        Args:
            tool_name: 工具名称（格式："skill_name.action" 或直接 action 名）
            arguments: 工具参数
            context: 执行上下文

        Returns:
            ToolResult
        """
        # 尝试从 tool_name 中解析 skill 和 action
        # tool_name 可能是 "skill_name_action" 或直接是 action 名
        skill_name = None
        action = None

        for name, skill in self.skills.items():
            if tool_name.startswith(name):
                skill_name = name
                action = tool_name[len(name):].lstrip("_")
                break

        # 如果没找到，按 action 名称匹配
        if skill_name is None:
            for name, skill in self.skills.items():
                for tool in skill.get_tools():
                    if tool.get("function", {}).get("name") == tool_name:
                        skill_name = name
                        # action 就是 tool_name
                        action = tool_name
                        break

        # 如果还是没找到，直接按 action 名称查找
        if skill_name is None:
            for name, skill in self.skills.items():
                for tool in skill.get_tools():
                    func = tool.get("function", {})
                    if func.get("name") == tool_name:
                        skill_name = name
                        action = tool_name
                        break

        if skill_name is None:
            return ToolResult(
                success=False,
                output="",
                error=f"Unknown tool: {tool_name}",
            )

        skill = self.skills[skill_name]

        try:
            result = skill.execute(action, arguments, context)
            return result
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Tool execution error: {str(e)}",
            )

    def list_skills(self) -> list[str]:
        """列出所有已注册的 Skill"""
        return list(self.skills.keys())


# ==================== 全局工具注册表 ====================

_executor: ToolExecutor | None = None


def get_executor() -> ToolExecutor:
    global _executor
    if _executor is None:
        _executor = ToolExecutor()
    return _executor


def register_skill(skill: Skill):
    get_executor().register_skill(skill)
