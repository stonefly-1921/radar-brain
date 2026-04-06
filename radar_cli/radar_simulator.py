#!/usr/bin/env python3
"""
雷达 HTTP 客户端 - 对接真实雷达后端
所有接口完全兼容旧版同进程 Simulator，调用方无需修改
"""
import json
import time
import requests
from dataclasses import dataclass, asdict
from typing import List, Optional

# 本地开发用 localhost，公网用下面的地址
# BASE_URL = "http://localhost:8000"
BASE_URL = "http://u29dc5a6.natappfree.cc"
LOCAL_URL = "http://localhost:8000"
TIMEOUT = 5


# ─────────────────────────────────────────────
# 数据结构（兼容旧接口）
# ─────────────────────────────────────────────

@dataclass
class Track:
    id: int
    range_km: float
    azimuth_deg: float
    elevation_deg: float
    speed_kmh: float
    confidence: float
    track_type: str  # "aircraft" / "drone" / "ground" / "unknown"


# ─────────────────────────────────────────────
# HTTP 雷达客户端
# ─────────────────────────────────────────────

class RadarSimulator:
    """
    雷达 HTTP 客户端
    透明替换旧版同进程 Simulator，接口完全兼容
    """

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.mode = "sleep"
        self.antenna_angle = 0.0
        self.antenna_moving = False
        self.scan_sector_start = 0
        self.scan_sector_end = 360
        self.prf = 1000
        self.power_on = True
        self._tracks: List[Track] = []
        self._fetch_state()

    def _post(self, path: str, data: dict = None) -> dict:
        try:
            resp = requests.post(f"{self.base_url}{path}", json=data or {}, timeout=TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _get(self, path: str) -> dict:
        try:
            resp = requests.get(f"{self.base_url}{path}", timeout=TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _fetch_state(self):
        """拉取真实状态，同步本地字段"""
        state = self._get("/api/state")
        if state and "mode" in state:
            self.power_on = state.get("power", False)
            self.mode = state.get("mode", "spin")  # spin | stop
            self.antenna_angle = state.get("antenna_angle_deg", 0.0)
            steer_az = state.get("steer_azimuth_deg", 0.0)
            # 反算 scan_sector（相对法线）
            sz_lo = state.get("search_zone", {}).get("azimuth", [-60, 60])
            self.scan_sector_start = steer_az + (sz_lo[0] if isinstance(sz_lo, list) else -60)
            self.scan_sector_end = steer_az + (sz_lo[1] if isinstance(sz_lo, list) else 60)
            self.antenna_moving = (state.get("mode") == "spin")
            # 同步 tracks
            self._tracks = []
            for t in state.get("targets", []):
                if t.get("tracked"):
                    self._tracks.append(Track(
                        id=t["id"],
                        range_km=round(t["distance_m"] / 1000, 2),
                        azimuth_deg=round(t["azimuth_deg"], 1),
                        elevation_deg=round(t["elevation_deg"], 1),
                        speed_kmh=round(t["speed_mps"] * 3.6, 1) if t.get("speed_mps") else 0.0,
                        confidence=0.95,
                        track_type="aircraft" if t.get("identified_model") else "unknown"
                    ))

    def set_mode(self, mode: str) -> dict:
        """设置雷达模式：search → spin，track → stop"""
        if mode not in ("search", "track", "sleep"):
            return {"status": "error", "message": f"Unknown mode: {mode}"}
        if mode == "sleep":
            r = self._post("/api/power", {"state": "off"})
        else:
            api_mode = "spin" if mode == "search" else "stop"
            r = self._post("/api/mode", {"mode": api_mode})
        ok = r.get("ok", False)
        if ok:
            self.mode = mode
        return {"status": "ok" if ok else "error", "mode": self.mode, "message": r.get("error", "")}

    def set_angle(self, degrees: float) -> dict:
        """设置天线法线方位角（停转模式）"""
        if not 0 <= degrees <= 360:
            return {"status": "error", "message": "Angle must be 0-360"}
        r = self._post("/api/steer", {"azimuth": degrees, "elevation": 0.0})
        ok = r.get("ok", False)
        if ok:
            self.antenna_angle = degrees
            self.antenna_moving = False
        return {"status": "ok" if ok else "error", "angle": self.antenna_angle, "message": r.get("error", "")}

    def stop(self) -> dict:
        """停止天线转动"""
        self.antenna_moving = False
        return {"status": "ok", "angle": self.antenna_angle, "moving": False}

    def set_sector(self, start: float, end: float) -> dict:
        """设置搜索扇区"""
        if not (0 <= start <= 360 and 0 <= end <= 360):
            return {"status": "error", "message": "Sector angles must be 0-360"}
        # 从当前法线计算相对偏移
        steer_az = self._get("/api/state").get("steer_azimuth_deg", 0.0)
        az_lo = start - steer_az
        az_hi = end - steer_az
        r = self._post("/api/search_zone", {
            "azimuth_lo": az_lo,
            "azimuth_hi": az_hi,
            "elevation_lo": -5.0,
            "elevation_hi": 70.0,
            "range_min": 5000.0,
            "range_max": 450000.0,
        })
        ok = r.get("ok", False)
        if ok:
            self.scan_sector_start = start
            self.scan_sector_end = end
        return {"status": "ok" if ok else "error", "sector": f"{start}-{end}", "message": r.get("error", "")}

    def set_prf(self, prf: int) -> dict:
        """PRF 控制（静默兼容）"""
        if prf < 100 or prf > 10000:
            return {"status": "error", "message": "PRF must be 100-10000 Hz"}
        self.prf = prf
        return {"status": "ok", "prf": self.prf}

    def get_status(self) -> dict:
        """获取雷达状态"""
        self._fetch_state()
        return {
            "status": "ok",
            "mode": self.mode,
            "antenna_angle": round(self.antenna_angle, 1),
            "antenna_moving": self.antenna_moving,
            "scan_sector": f"{self.scan_sector_start}-{self.scan_sector_end}",
            "prf": self.prf,
            "power_on": self.power_on,
            "track_count": len(self._tracks),
            "timestamp": time.time()
        }

    def get_tracks(self) -> dict:
        """获取跟踪目标"""
        self._fetch_state()
        return {
            "status": "ok",
            "count": len(self._tracks),
            "tracks": [asdict(t) for t in self._tracks],
            "timestamp": time.time()
        }

    def to_dict(self) -> dict:
        """导出状态字典"""
        return {
            "mode": self.mode,
            "antenna_angle": self.antenna_angle,
            "antenna_moving": self.antenna_moving,
            "scan_sector_start": self.scan_sector_start,
            "scan_sector_end": self.scan_sector_end,
            "prf": self.prf,
            "power_on": self.power_on,
            "tracks": [asdict(t) for t in self._tracks]
        }


# ─────────────────────────────────────────────
# 进程内单例
# ─────────────────────────────────────────────

_instance: Optional[RadarSimulator] = None


def get_radar_instance() -> RadarSimulator:
    global _instance
    if _instance is None:
        _instance = RadarSimulator()
    return _instance


def reset_radar_instance():
    global _instance
    _instance = None


# ─────────────────────────────────────────────
# CLI 入口
# ─────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="雷达 CLI（HTTP版）")
    subparsers = parser.add_subparsers(dest="command", help="命令")

    p = subparsers.add_parser("set-mode", help="设置雷达模式")
    p.add_argument("mode", choices=["search", "track", "sleep"])

    p = subparsers.add_parser("set-angle", help="设置天线角度")
    p.add_argument("degrees", type=float)

    subparsers.add_parser("stop", help="停止天线转动")

    p = subparsers.add_parser("set-sector", help="设置搜索扇区")
    p.add_argument("start", type=float)
    p.add_argument("end", type=float)

    p = subparsers.add_parser("set-prf", help="设置 PRF")
    p.add_argument("value", type=int)

    subparsers.add_parser("get-status", help="获取雷达状态")
    subparsers.add_parser("get-tracks", help="获取跟踪目标列表")

    args = parser.parse_args()
    radar = get_radar_instance()

    result = {"status": "error", "message": f"Unknown command: {args.command}"}

    if args.command == "set-mode":
        result = radar.set_mode(args.mode)
    elif args.command == "set-angle":
        result = radar.set_angle(args.degrees)
    elif args.command == "stop":
        result = radar.stop()
    elif args.command == "set-sector":
        result = radar.set_sector(args.start, args.end)
    elif args.command == "set-prf":
        result = radar.set_prf(args.value)
    elif args.command == "get-status":
        result = radar.get_status()
    elif args.command == "get-tracks":
        result = radar.get_tracks()
    else:
        result = {"status": "error", "message": "No command provided"}

    print(json.dumps(result, ensure_ascii=False))
