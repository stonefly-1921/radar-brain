"""
雷达状态监控线程
常驻内存，持续轮询后端状态，检测变化并触发事件
"""
import threading
import time
import json as _json
from typing import Optional

from .state_cache import parse_targets, diff, StateDiff, TargetSnapshot
from .registry import REGISTRY

# 轮询间隔（毫秒）
_POLL_INTERVAL_MS = 500


class RadarMonitor:
    """雷达监控线程"""

    def __init__(self, api_base: str = "http://127.0.0.1:8000"):
        self._api_base = api_base.rstrip("/")
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._prev_targets: list[TargetSnapshot] = []

    def _fetch_targets(self) -> list[TargetSnapshot]:
        """从后端获取当前目标列表"""
        import urllib.request
        try:
            req = urllib.request.urlopen(
                f"{self._api_base}/api/state",
                timeout=2,
            )
            raw = _json.loads(req.read())
            return parse_targets(raw.get("targets", []))
        except Exception:
            return []

    def _poll(self):
        """一次轮询：获取状态 → diff → 触发事件"""
        new_targets = self._fetch_targets()
        d = diff(self._prev_targets, new_targets)

        # 触发事件（所有回调传入相同 diff 对象）
        if d.newly_tracked:
            REGISTRY.emit("target_batched", diff=d)
        if d.identified:
            REGISTRY.emit("target_identified", diff=d)
        if d.lost_targets:
            REGISTRY.emit("target_lost", diff=d)
        if d.new_targets:
            REGISTRY.emit("target_new", diff=d)

        self._prev_targets = new_targets

    def _loop(self):
        """监控主循环"""
        while self._running:
            self._poll()
            time.sleep(_POLL_INTERVAL_MS / 1000.0)

    def start(self):
        """启动监控线程"""
        if self._running:
            return
        self._running = True
        self._prev_targets = self._fetch_targets()  # 初始化快照
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        """停止监控线程"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
            self._thread = None


# 全局单例（惰性启动）
_monitor: Optional[RadarMonitor] = None
_lock = threading.Lock()


def get_monitor() -> RadarMonitor:
    global _monitor
    with _lock:
        if _monitor is None:
            _monitor = RadarMonitor()
        return _monitor


def start():
    get_monitor().start()


def stop():
    global _monitor
    with _lock:
        if _monitor:
            _monitor.stop()
            _monitor = None
