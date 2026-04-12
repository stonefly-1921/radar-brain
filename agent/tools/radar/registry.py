"""
事件 → 回调 注册表
提供 on/off/run 三个接口
"""
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, List

_executor = ThreadPoolExecutor(max_workers=8)


class EventRegistry:
    """事件注册表，存储 'event_type' -> [callback_list]"""

    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}

    def on(self, event: str, handler: Callable):
        """注册事件回调"""
        if event not in self._handlers:
            self._handlers[event] = []
        if handler not in self._handlers[event]:
            self._handlers[event].append(handler)

    def off(self, event: str, handler: Callable):
        """注销事件回调"""
        if event in self._handlers and handler in self._handlers[event]:
            self._handlers[event].remove(handler)

    def emit(self, event: str, **kwargs):
        """触发事件，异步并行调用所有注册的处理函数"""
        handlers = self._handlers.get(event, [])
        for handler in handlers:
            _executor.submit(self._safe_run, handler, kwargs)

    def _safe_run(self, handler: Callable, kwargs: dict):
        """在线程池中安全执行回调"""
        try:
            handler(**kwargs)
        except Exception:
            import traceback
            traceback.print_exc()


# 全局单例
REGISTRY = EventRegistry()
