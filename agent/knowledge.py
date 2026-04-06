# -*- coding: utf-8 -*-
"""
知识层 Knowledge 模块
RAG 预留接口，当前版本暂不实现向量检索
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class KnowledgeEntry:
    """知识条目"""
    id: str
    content: str
    metadata: dict = None


class KnowledgeLayer(ABC):
    """
    知识层抽象接口
    预留 RAG 升级点
    """

    @abstractmethod
    def query(self, query_str: str, top_k: int = 5) -> list[KnowledgeEntry]:
        """
        查询知识库

        Args:
            query_str: 查询字符串
            top_k: 返回前 k 条

        Returns:
            匹配的知识条目列表
        """
        pass

    @abstractmethod
    def add(self, entry: KnowledgeEntry):
        """添加知识条目"""
        pass

    @abstractmethod
    def search(self, keyword: str) -> list[KnowledgeEntry]:
        """关键词搜索"""
        pass


class SimpleKnowledgeLayer(KnowledgeLayer):
    """
    简化版知识层（第一阶段实现）
    基于关键词匹配，不使用向量检索
    """

    def __init__(self):
        self.entries: list[KnowledgeEntry] = []
        self._init_default_knowledge()

    def _init_default_knowledge(self):
        """初始化默认知识"""
        # Radar 操作手册基础知识
        self.entries.extend([
            KnowledgeEntry(
                id="radar-mode-001",
                content="雷达有三种工作模式：search（搜索）、track（跟踪）、sleep（休眠）。搜索模式用于大范围探测，跟踪模式用于精确锁定目标，休眠模式用于节能。",
                metadata={"category": "radar_operation", "topic": "mode"}
            ),
            KnowledgeEntry(
                id="prf-001",
                content="PRF（脉冲重复频率）范围通常是 100-10000 Hz。高 PRF 适合近距离目标检测，低 PRF 适合远距离目标检测。",
                metadata={"category": "radar_operation", "topic": "prf"}
            ),
            KnowledgeEntry(
                id="sector-001",
                content="搜索扇区定义：start 是扇区起始角度，end 是扇区结束角度。扇区范围建议不超过 120 度以保证更新率。",
                metadata={"category": "radar_operation", "topic": "sector"}
            ),
            KnowledgeEntry(
                id="angle-001",
                content="天线方位角范围是 0-360 度。0 度是正北，90 度是正东，180 度是正南，270 度是正西。",
                metadata={"category": "radar_operation", "topic": "angle"}
            ),
            KnowledgeEntry(
                id="track-001",
                content="跟踪模式下，雷达会持续追踪指定目标，输出目标的距离、方位角、速度等信息。",
                metadata={"category": "radar_operation", "topic": "track"}
            ),
        ])

    def query(self, query_str: str, top_k: int = 5) -> list[KnowledgeEntry]:
        """
        查询知识库（简化版：关键词匹配）
        """
        if not query_str:
            return []

        # 中文字符串按字符拆分（不做空格 split）
        keywords = list(query_str.lower())
        scores = []

        for entry in self.entries:
            score = 0
            content_lower = entry.content.lower()
            for kw in keywords:
                if kw in content_lower:
                    score += 1
            if score > 0:
                scores.append((entry, score))

        # 按分数排序
        scores.sort(key=lambda x: x[1], reverse=True)
        return [entry for entry, score in scores[:top_k]]

    def add(self, entry: KnowledgeEntry):
        """添加知识条目"""
        self.entries.append(entry)

    def search(self, keyword: str) -> list[KnowledgeEntry]:
        """关键词搜索"""
        return self.query(keyword, top_k=10)


# ==================== 全局实例 ====================

_knowledge: KnowledgeLayer | None = None


def get_knowledge() -> KnowledgeLayer:
    global _knowledge
    if _knowledge is None:
        _knowledge = SimpleKnowledgeLayer()
    return _knowledge
