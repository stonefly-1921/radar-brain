# -*- coding: utf-8 -*-
"""
记忆层 Memory 模块
存储：对话历史、雷达状态、Identity、Protocol
"""
import json
import sqlite3
import os
from pathlib import Path
from datetime import datetime
from typing import Any

from .config import get_config


class Memory:
    """
    记忆层统一接口
    包含：对话历史、雷达状态、Identity、Protocol
    """

    def __init__(
        self,
        db_path: str | None = None,
        state_path: str | None = None,
        identity_path: str | None = None,
        protocol_path: str | None = None,
    ):
        cfg = get_config()
        self.db_path = db_path or cfg.memory.db_path
        self.state_path = state_path or cfg.memory.state_path
        self.identity_path = identity_path or cfg.memory.identity_path
        self.protocol_path = protocol_path or cfg.memory.protocol_path

        self._ensure_dirs()
        self._init_db()
        self._load_identity()
        self._load_protocol()
        self._load_state()

    def _ensure_dirs(self):
        """确保目录存在"""
        for path in [self.db_path, self.state_path, self.identity_path, self.protocol_path]:
            if path:
                dir_path = os.path.dirname(path)
                if dir_path:
                    os.makedirs(dir_path, exist_ok=True)

    def _init_db(self):
        """初始化 SQLite 数据库"""
        self.db = sqlite3.connect(self.db_path, check_same_thread=False)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                tool_calls TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS memory_entries (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.db.commit()

    # ==================== 对话历史 ====================

    def add_message(
        self,
        role: str,
        content: str,
        tool_calls: list[dict] | None = None,
    ):
        """
        添加一条对话消息

        Args:
            role: "user" | "assistant" | "system"
            content: 消息内容
            tool_calls: Tool Call 列表（如果有）
        """
        tool_calls_json = json.dumps(tool_calls, ensure_ascii=False) if tool_calls else None
        self.db.execute(
            "INSERT INTO messages (role, content, tool_calls) VALUES (?, ?, ?)",
            (role, content, tool_calls_json),
        )
        self.db.commit()

    def get_recent_messages(self, limit: int = 20) -> list[dict]:
        """
        获取最近的对话消息

        Args:
            limit: 返回条数

        Returns:
            [{"role": "...", "content": "...", "tool_calls": [...], "timestamp": "..."}]
        """
        cursor = self.db.execute(
            "SELECT role, content, tool_calls, timestamp FROM messages ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        rows = cursor.fetchall()
        result = []
        for row in reversed(rows):
            result.append({
                "role": row[0],
                "content": row[1],
                "tool_calls": json.loads(row[2]) if row[2] else None,
                "timestamp": row[3],
            })
        return result

    def clear_messages(self):
        """清空对话历史"""
        self.db.execute("DELETE FROM messages")
        self.db.commit()

    # ==================== 雷达状态 ====================

    def get_state(self) -> dict:
        """获取雷达状态"""
        return self._state.copy() if hasattr(self, "_state") else {}

    def update_state(self, **kwargs):
        """更新雷达状态"""
        self._state.update(kwargs)
        self._save_state()

    def set_state(self, state: dict):
        """设置完整雷达状态"""
        self._state = state.copy()
        self._save_state()

    def _load_state(self):
        """从文件加载雷达状态"""
        self._state = {}
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    self._state = json.load(f)
            except Exception:
                self._state = {}

    def _save_state(self):
        """保存雷达状态到文件"""
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump(self._state, f, indent=2, ensure_ascii=False)

    # ==================== Identity ====================

    def get_identity(self) -> str:
        """获取 Identity 内容（SOUL.md 加载后）"""
        return self._identity or ""

    def set_identity(self, identity: str):
        """设置 Identity"""
        self._identity = identity
        with open(self.identity_path, "w", encoding="utf-8") as f:
            f.write(identity)

    def _load_identity(self):
        """从文件加载 Identity"""
        if os.path.exists(self.identity_path):
            try:
                with open(self.identity_path, "r", encoding="utf-8") as f:
                    self._identity = f.read()
            except Exception:
                self._identity = ""
        else:
            self._identity = ""

    # ==================== Protocol ====================

    def get_protocol(self) -> str:
        """获取 Protocol 内容（AGENTS.md 加载后）"""
        return self._protocol or ""

    def set_protocol(self, protocol: str):
        """设置 Protocol"""
        self._protocol = protocol
        with open(self.protocol_path, "w", encoding="utf-8") as f:
            f.write(protocol)

    def _load_protocol(self):
        """从文件加载 Protocol"""
        if os.path.exists(self.protocol_path):
            try:
                with open(self.protocol_path, "r", encoding="utf-8") as f:
                    self._protocol = f.read()
            except Exception:
                self._protocol = ""
        else:
            self._protocol = ""

    # ==================== 通用 Memory 存储 ====================

    def set(self, key: str, value: Any):
        """存储任意值到 memory_entries"""
        value_json = json.dumps(value, ensure_ascii=False)
        self.db.execute(
            "INSERT OR REPLACE INTO memory_entries (key, value) VALUES (?, ?)",
            (key, value_json),
        )
        self.db.commit()

    def get(self, key: str, default: Any = None) -> Any:
        """从 memory_entries 读取值"""
        cursor = self.db.execute(
            "SELECT value FROM memory_entries WHERE key = ?",
            (key,),
        )
        row = cursor.fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except Exception:
            return row[0]

    def delete(self, key: str):
        """删除 memory_entries 中的值"""
        self.db.execute("DELETE FROM memory_entries WHERE key = ?", (key,))
        self.db.commit()

    # ==================== 上下文构建 ====================

    def build_context(self) -> dict:
        """
        构建完整上下文，供推理层使用

        Returns:
            {
                "identity": "...",
                "protocol": "...",
                "radar_state": {...},
                "recent_messages": [...],
            }
        """
        return {
            "identity": self.get_identity(),
            "protocol": self.get_protocol(),
            "radar_state": self.get_state(),
            "recent_messages": self.get_recent_messages(20),
        }

    def close(self):
        """关闭数据库连接"""
        if hasattr(self, "db"):
            self.db.close()


# ==================== 全局实例 ====================

_memory: Memory | None = None


def get_memory() -> Memory:
    global _memory
    if _memory is None:
        _memory = Memory()
    return _memory
