# -*- coding: utf-8 -*-
"""
LoopDetector - 检测同一指令的重复执行，防止死循环
"""
import time
from collections import defaultdict


class LoopDetector:
    """检测同一指令的重复执行，防止死循环"""

    def __init__(self, max_calls_per_window: int = 3, window_seconds: float = 60.0):
        self.max_calls = max_calls_per_window
        self.window = window_seconds
        self._calls: dict[str, list[float]] = defaultdict(list)

    def record(self, command_key: str):
        """记录一次调用"""
        now = time.time()
        self._calls[command_key] = [
            t for t in self._calls[command_key] if now - t < self.window
        ]
        self._calls[command_key].append(now)

    def is_looping(self, command_key: str) -> bool:
        """是否在循环中"""
        now = time.time()
        recent = [t for t in self._calls[command_key] if now - t < self.window]
        return len(recent) > self.max_calls

    def reset(self, command_key: str):
        self._calls[command_key] = []
