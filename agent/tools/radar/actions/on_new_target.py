"""
on_new_target: 发现新目标 → 推送发现事件（与 on_batch 二选一，仅保留推送逻辑）
"""
import json as _json

from ..registry import REGISTRY
from ..state_cache import StateDiff, TargetSnapshot

_REGISTERED = False


def _format_target(t: TargetSnapshot) -> str:
    az = round(t.azimuth_deg, 1)
    dist = round(t.distance_m / 1000, 1)
    return f"批号{t.id} 方位{az}° 距离{dist}km"


def _handle_target_new(diff: StateDiff):
    """收到 target_new 事件，推送到前端对话框"""
    if not diff.new_targets:
        return
    lines = [_format_target(t) for t in diff.new_targets]
    msg = "🆕 发现新目标：" + "、".join(lines)
    _push_event("new", diff.new_targets[0].id, msg)


def _push_event(kind: str, target_id: int, message: str):
    try:
        import urllib.request
        data = _json.dumps({"kind": kind, "target_id": target_id, "message": message}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:8000/api/events/push",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def register():
    global _REGISTERED
    # target_new 与 target_batched 触发条件相同，仅注册 batch（避免重复）
    # if not _REGISTERED:
    #     REGISTRY.on("target_new", _handle_target_new)
    #     _REGISTERED = True
    pass
