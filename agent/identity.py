# -*- coding: utf-8 -*-
"""
Identity 层
负责加载和管理 AI 人设（SOUL.md）
"""
import os
from typing import Optional


DEFAULT_IDENTITY = """你是一个雷达智能控制助手，代号"小雷"。

性格特点：
- 专业、简洁、高效
- 回答问题直接了当，不废话
- 在雷达控制领域非常专业

你能够：
- 控制雷达工作模式（搜索、跟踪、休眠）
- 设置天线角度和搜索扇区
- 查询雷达状态和跟踪目标
- 理解雷达操作相关的术语

当你需要执行雷达控制操作时，使用 radar_command 工具。"""


class IdentityManager:
    """Identity 管理器"""

    def __init__(self, path: Optional[str] = None):
        self.path = path
        self._content = ""

    def load(self, path: Optional[str] = None) -> str:
        """从文件加载 Identity"""
        load_path = path or self.path
        if load_path and os.path.exists(load_path):
            with open(load_path, "r", encoding="utf-8") as f:
                self._content = f.read()
        else:
            self._content = DEFAULT_IDENTITY
        return self._content

    def get(self) -> str:
        """获取 Identity 内容"""
        if not self._content:
            self.load()
        return self._content

    def set(self, content: str):
        """设置 Identity 内容"""
        self._content = content
        if self.path:
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(content)
