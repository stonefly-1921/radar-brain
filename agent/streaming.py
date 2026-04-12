# -*- coding: utf-8 -*-
"""
Streaming - 流式输出支持（轻量版，用于实时日志输出）
"""
import asyncio
import logging
from typing import AsyncGenerator, Callable, Optional
import json

logger = logging.getLogger("uvicorn")


class StreamEvent:
    """流式事件"""
    STEP_START = "step_start"
    STEP_COMPLETE = "step_complete"
    STEP_FAILED = "step_failed"
    PLAN_COMPLETE = "plan_complete"
    ERROR = "error"


class StreamingCallback:
    """流式回调接口"""

    def __init__(self, send_func: Callable[[str], None] = None):
        self.send_func = send_func or (lambda x: None)

    async def on_event(self, event: str, data: dict):
        """事件回调"""
        payload = json.dumps({"event": event, "data": data}, ensure_ascii=False)
        self.send_func(payload)


class StreamingEmitter:
    """
    发射流式事件。
    用法：
    ```python
    emitter = StreamingEmitter(callback)
    await emitter.emit_step_start("tas_engage", {"target_id": 1})
    ```
    """

    def __init__(self, callback: Optional[StreamingCallback] = None):
        self.callback = callback or StreamingCallback()

    async def emit(self, event: str, data: dict):
        await self.callback.on_event(event, data)

    async def emit_step_start(self, step_id: str, params: dict):
        await self.emit(StreamEvent.STEP_START, {"step_id": step_id, "params": params})

    async def emit_step_complete(self, step_id: str, result: dict):
        await self.emit(StreamEvent.STEP_COMPLETE, {"step_id": step_id, "result": result})

    async def emit_step_failed(self, step_id: str, error: str):
        await self.emit(StreamEvent.STEP_FAILED, {"step_id": step_id, "error": error})

    async def emit_plan_complete(self, summary: dict):
        await self.emit(StreamEvent.PLAN_COMPLETE, {"summary": summary})
