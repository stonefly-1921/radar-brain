"""
on_identify: 目标识别完成 → SSE 推送识别结果
"""
import json as _json

from ..registry import REGISTRY
from ..state_cache import StateDiff

_REGISTERED = False


def _handle_target_identified(diff: StateDiff):
    from ..monitor import get_monitor
    monitor = get_monitor()

    for tid in diff.identified:
        for t in monitor._prev_targets:
            if t.id == tid and t.identified_model not in (None, "未知"):
                model = t.identified_model
                # 机型说明
                model_desc = {
                    "F35": "F-35A 闪电II（美五代中型）",
                    "F22": "F-22A 猛禽（美五代重型）",
                    "J20": "歼-20 威龙（中共五代重型）",
                    "Su57": "Su-57 苏霍伊（俄五代）",
                    "B2": "B-2A 幽灵（美隐身轰炸）",
                }.get(model, model)
                az = t.azimuth_deg
                dist_m = t.distance_m
                dist_km = dist_m / 1000.0
                msg = (f"🎯 识别完成：批号{tid}\n"
                       f"   型号：{model}（{model_desc}）\n"
                       f"   方位 {az:.1f}°  距离 {dist_km:.0f}km")
                _push_sse("identify", msg)
                break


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
        REGISTRY.on("target_identified", _handle_target_identified)
        _REGISTERED = True
