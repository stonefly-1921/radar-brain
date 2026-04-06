# -*- coding: utf-8 -*-
"""
配置管理模块
"""
import json
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class OllamaConfig:
    model: str = "gemma4:e4b"
    base_url: str = "http://127.0.0.1:11434"
    timeout: int = 120


@dataclass
class MiniMaxConfig:
    api_key: str = ""
    base_url: str = "https://api.minimax.chat/v1"
    model: str = "MiniMax-Text-01"


@dataclass
class RadarConfig:
    cli_path: str = "E:\\radar-brain\\radar.bat"


@dataclass
class MemoryConfig:
    db_path: str = "E:\\radar-brain\\memories\\conversation.db"
    state_path: str = "E:\\radar-brain\\memories\\radar_state.json"
    identity_path: str = "E:\\radar-brain\\memories\\identity.json"
    protocol_path: str = "E:\\radar-brain\\memories\\protocol.json"


@dataclass
class Config:
    model_provider: str = "ollama"  # "ollama" | "minimax"
    ollama: OllamaConfig = field(default_factory=OllamaConfig)
    minimax: MiniMaxConfig = field(default_factory=MiniMaxConfig)
    radar: RadarConfig = field(default_factory=RadarConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)

    @classmethod
    def load(cls, path: str = "E:\\radar-brain\\config.yaml") -> "Config":
        """从 YAML 配置文件加载（暂用 JSON）"""
        if not os.path.exists(path):
            return cls()  # 返回默认配置

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        cfg = cls()
        if "model_provider" in data:
            cfg.model_provider = data["model_provider"]

        if "ollama" in data:
            for k, v in data["ollama"].items():
                setattr(cfg.ollama, k, v)

        if "minimax" in data:
            for k, v in data["minimax"].items():
                setattr(cfg.minimax, k, v)

        if "radar" in data:
            for k, v in data["radar"].items():
                setattr(cfg.radar, k, v)

        if "memory" in data:
            for k, v in data["memory"].items():
                setattr(cfg.memory, k, v)

        return cfg

    def save(self, path: str = "E:\\radar-brain\\config.yaml"):
        """保存配置到文件"""
        data = {
            "model_provider": self.model_provider,
            "ollama": self.ollama.__dict__,
            "minimax": self.minimax.__dict__,
            "radar": self.radar.__dict__,
            "memory": self.memory.__dict__,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# 全局配置实例
_config: Optional[Config] = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config.load()
    return _config


def reload_config(path: str = "E:\\radar-brain\\config.yaml") -> Config:
    global _config
    _config = Config.load(path)
    return _config
