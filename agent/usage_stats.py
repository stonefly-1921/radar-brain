# -*- coding: utf-8 -*-
"""
UsageStats - Token 用量统计
"""
import json
import threading
import time
import os
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional

STATS_FILE = "/root/.openclaw/agents/radar-brain/agent/usage_stats.json"


@dataclass
class TurnStats:
    input_tokens: int
    output_tokens: int
    total_tokens: int
    model: str
    timestamp: str
    command: str  # 用户指令前30字


class UsageStats:
    """
    统计 LLM 调用量。
    - record(input_tokens, output_tokens, model, command)
    - get_total()
    - get_by_model(model)
    - get_recent(n=10)
    """

    def __init__(self, stats_file: str = STATS_FILE):
        self.stats_file = stats_file
        self._lock = threading.Lock()
        self._today_key = datetime.now().strftime("%Y-%m-%d")
        self._data: dict = self._load()

    def _load(self) -> dict:
        try:
            if os.path.exists(self.stats_file):
                with open(self.stats_file) as f:
                    return json.load(f)
        except:
            pass
        return {"turns": [], "daily": {}}

    def _save(self):
        with open(self.stats_file, "w") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def record(self, input_tokens: int, output_tokens: int, model: str, command: str = ""):
        """记录一次 LLM 调用"""
        with self._lock:
            today = datetime.now().strftime("%Y-%m-%d")

            turn: dict = {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "model": model,
                "timestamp": datetime.now().isoformat(),
                "command": command[:30]
            }
            self._data["turns"].append(turn)

            # 按日统计
            if today not in self._data["daily"]:
                self._data["daily"][today] = {"input": 0, "output": 0, "total": 0, "calls": 0}
            self._data["daily"][today]["input"] += input_tokens
            self._data["daily"][today]["output"] += output_tokens
            self._data["daily"][today]["total"] += input_tokens + output_tokens
            self._data["daily"][today]["calls"] += 1

            self._save()

    def get_total(self) -> dict:
        """获取总用量"""
        with self._lock:
            total = sum(t["total_tokens"] for t in self._data["turns"])
            return {"total_tokens": total, "total_turns": len(self._data["turns"])}

    def get_today(self) -> dict:
        """获取今日用量"""
        with self._lock:
            today = datetime.now().strftime("%Y-%m-%d")
            return self._data["daily"].get(today, {"input": 0, "output": 0, "total": 0, "calls": 0})

    def get_recent(self, n: int = 10) -> list[dict]:
        """获取最近 N 次调用"""
        with self._lock:
            return self._data["turns"][-n:]

    def get_summary(self) -> str:
        """获取摘要字符串"""
        today = self.get_today()
        total = self.get_total()
        return (f"今日：{today['calls']}次调用，"
                f"{today['total']:,} tokens "
                f"(输入{today['input']:,} / 输出{today['output']:,})")
