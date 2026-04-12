"""
on_batch: 目标起批 → SSE 推送批号（带方位/距离详情）
"""
import threading
import time as _time
import json as _json

from ..registry import REGISTRY
from ..state_cache import StateDiff

_REGISTERED = False


def _handle_target_batched(diff: StateDiff):
    for target_id in diff.newly_tracked:
        _report_batched(target_id)


def _report_batched(target_id: int):
    _target_id = target_id

    def _run():
        _time.sleep(2)  # 等天线扫过
        try:
            import urllib.request
            req = urllib.request.urlopen("http://127.0.0.1:8000/api/state", timeout=3)
            state = _json.loads(req.read())
            targets = state.get("targets", [])
            target = next((t for t in targets if t.get("id") == _target_id), None)
            if target:
                az = target.get("azimuth_deg", 0)
                dist = target.get("distance_m", 0)
                dist_km = dist / 1000.0
                speed = target.get("speed_mps", 0)
                heading = target.get("heading_deg", 0)
                # 判断象限
                if 0 <= az < 90:
                    quadrant = "第一象限(N-E)"
                elif 90 <= az < 180:
                    quadrant = "第二象限(S-E)"
                elif -180 <= az < -90:
                    quadrant = "第三象限(S-W)"
                else:
                    quadrant = "第四象限(N-W)"
                msg = (f"📡 目标起批：批号{_target_id}\n"
                       f"   方位 {az:.1f}°（{quadrant}）\n"
                       f"   距离 {dist_km:.0f}km  速度 {speed:.0f}m/s  航向 {heading:.0f}°")
            else:
                msg = f"📡 目标起批：批号{_target_id}"
        except Exception:
            msg = f"📡 目标起批：批号{_target_id}"

        # SSE 推送
        try:
            import urllib.request
            body = _json.dumps({"event": "batch", "message": msg}).encode()
            req = urllib.request.Request(
                "http://127.0.0.1:8000/api/events/push",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def register():
    global _REGISTERED
    if not _REGISTERED:
        REGISTRY.on("target_batched", _handle_target_batched)
        _REGISTERED = True
