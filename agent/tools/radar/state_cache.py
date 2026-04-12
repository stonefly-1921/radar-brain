"""
雷达状态缓存 + diff 工具
对比新旧状态，返回变化量
"""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TargetSnapshot:
    id: int
    azimuth_deg: float
    elevation_deg: float
    distance_m: float
    speed_mps: float
    heading_deg: float
    identified_model: Optional[str] = None
    tracked: bool = False


@dataclass
class StateDiff:
    new_targets: List[TargetSnapshot] = field(default_factory=list)
    lost_targets: List[int] = field(default_factory=list)
    newly_tracked: List[int] = field(default_factory=list)
    identified: List[int] = field(default_factory=list)


def parse_targets(raw) -> List[TargetSnapshot]:
    """从 API 返回的 targets 列表构建 TargetSnapshot"""
    if not raw:
        return []
    if isinstance(raw, dict):
        targets = raw.get("targets", [])
    else:
        targets = raw if isinstance(raw, list) else []
    result = []
    for t in targets:
        if not t.get("tracked"):
            continue
        result.append(TargetSnapshot(
            id=t.get("id"),
            azimuth_deg=t.get("azimuth_deg", 0),
            elevation_deg=t.get("elevation_deg", 0),
            distance_m=t.get("distance_m", 0),
            speed_mps=t.get("speed_mps", 0),
            heading_deg=t.get("heading_deg", 0),
            identified_model=t.get("identified_model"),
            tracked=t.get("tracked", False),
        ))
    return result


def diff(old_snapshots: List[TargetSnapshot],
         new_snapshots: List[TargetSnapshot]) -> StateDiff:
    """对比新旧快照，返回变化量"""
    old_map = {s.id: s for s in old_snapshots}
    new_map = {s.id: s for s in new_snapshots}

    old_ids = set(old_map.keys())
    new_ids = set(new_map.keys())

    newly_tracked_ids = new_ids - old_ids
    lost_ids = old_ids - new_ids
    # 新出现的目标（已起批）
    new_target_list = [new_map[i] for i in newly_tracked_ids]

    # 识别结果更新的目标
    identified_ids = [
        i for i in new_ids & old_ids
        if old_map[i].identified_model in (None, "未知")
        and new_map[i].identified_model not in (None, "未知")
    ]

    result = StateDiff(
        new_targets=new_target_list,
        lost_targets=list(lost_ids),
        newly_tracked=list(newly_tracked_ids),
        identified=identified_ids,
    )
    return result
