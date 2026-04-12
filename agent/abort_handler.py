# -*- coding: utf-8 -*-
"""
AbortHandler - 处理用户中断请求
"""
import asyncio
import logging
import threading
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field

logger = logging.getLogger("uvicorn")


class AbortScope(Enum):
    STEP = "step"       # 中断当前步骤
    PLAN = "plan"       # 中断整个计划
    ALL = "all"         # 中断所有操作


@dataclass
class AbortRequest:
    scope: AbortScope
    reason: str = ""
    timestamp: float = 0.0


class AbortHandler:
    """
    管理中断请求。
    - set_abort(scope): 设置中断标记
    - check_abort(scope): 检查是否需要中断
    - reset(): 重置中断状态
    """

    def __init__(self):
        self._aborts: dict[AbortScope, AbortRequest] = {}
        self._lock = threading.Lock()

    def set_abort(self, scope: AbortScope, reason: str = ""):
        import time
        with self._lock:
            self._aborts[scope] = AbortRequest(
                scope=scope,
                reason=reason,
                timestamp=time.time()
            )
        logger.info(f"[AbortHandler] 中断设置: {scope.value} reason={reason}")

    def check_abort(self, scope: AbortScope) -> tuple[bool, str]:
        """返回 (是否需要中断, 原因)"""
        with self._lock:
            req = self._aborts.get(scope)
            if req is None:
                return False, ""

            # ALL scope 总是触发中断
            if scope == AbortScope.ALL:
                return True, req.reason

            # STEP scope 触发 STEP 和 PLAN 中断
            if scope == AbortScope.STEP:
                return True, req.reason

            # 其他 scope 只触发自身
            return True, req.reason

    def is_aborted(self, scope: AbortScope) -> bool:
        with self._lock:
            return scope in self._aborts

    def reset(self, scope: Optional[AbortScope] = None):
        """重置中断状态，scope=None 时重置所有"""
        with self._lock:
            if scope is None:
                self._aborts.clear()
            elif scope in self._aborts:
                del self._aborts[scope]
        logger.info(f"[AbortHandler] 重置中断: {scope or 'all'}")
