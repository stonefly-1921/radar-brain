"""
on_target_lost: 目标消批 → SSE 推送到浏览器
"""
import json as _json

from ..registry import REGISTRY
from ..state_cache import StateDiff

_REGISTERED = False


def _handle_target_lost(diff: StateDiff):
    if not diff.lost_targets:
        return
    ids_str = "、".join([f"批号{i}" for i in diff.lost_targets])
    msg = f"⚠️ 目标消批：{ids_str}"
    _push_sse("lost", msg)


def _push_sse(event: str, message: str):
    try:
        import urllib.request
        body = _json.dumps({"event": event, "message": message}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:8000/api/events/push",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def register():
    global _REGISTERED
    if not _REGISTERED:
        REGISTRY.on("target_lost", _handle_target_lost)
        _REGISTERED = True
