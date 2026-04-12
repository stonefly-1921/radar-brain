# -*- coding: utf-8 -*-
"""
RadarCommandSkill
雷达控制 Skill（进程内共享内存版本）
直接 import simulator，零 HTTP 开销
支持两种调用方式：
  1. Function Calling（大模型，MiniMax）
  2. Action Tag（小模型/0.5B千问）：<action>tool|key=value</action>
"""
import sys
import os
import re
from dataclasses import dataclass
from typing import Optional, Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from backend.simulator import get_simulator


# =============================================================================
# 基础抽象类
# =============================================================================

class Skill:
    @property
    def name(self) -> str:
        raise NotImplementedError

    @property
    def description(self) -> str:
        raise NotImplementedError

    def get_tools(self) -> list[dict]:
        raise NotImplementedError

    def execute(self, action: str, params: dict, context: dict) -> "ToolResult":
        raise NotImplementedError


@dataclass
class ToolResult:
    success: bool
    output: str
    error: Optional[str] = None
    data: Optional[Any] = None


# =============================================================================
# 辅助函数
# =============================================================================

def success(message: str, data=None) -> dict:
    return {"success": True, "message": message, "data": data}

def error(message: str) -> dict:
    return {"success": False, "message": message, "data": None}


# =============================================================================
# Action Tag 解析（小模型友好）
# =============================================================================

ACTION_TAG_RE = re.compile(r'<action>([^|>]+)(?:\|(.+?))?</action>', re.DOTALL)

def parse_action_tag(text: str) -> Optional[tuple[str, dict]]:
    """
    解析 <action>tool|key=value&key2=value2</action> 格式。
    小模型直接输出这个标签，Python侧解析执行。
    支持无参数格式：<action>power_on</action>
    返回 (tool_name, {param_dict}) 或 None。
    """
    m = ACTION_TAG_RE.search(text)
    if not m:
        return None
    tool = m.group(1).strip()
    raw_params = m.group(2) or ""
    params = {}
    for pair in raw_params.split('&'):
        if '=' not in pair:
            continue
        k, v = pair.split('=', 1)
        k, v = k.strip(), v.strip()
        if v.isdigit():
            v = int(v)
        elif v in ('true', 'false'):
            v = v == 'true'
        elif v.startswith('[') and v.endswith(']'):
            v = [int(x) for x in v[1:-1].split(',')]
        params[k] = v
    return tool, params


# =============================================================================
# 工具定义（OpenAI Function Calling 格式）
# =============================================================================




# =============================================================================
# 友好错误映射
# =============================================================================

_HINTS = {
    "tas_engage": {
        "mode": "当前雷达处于转动模式，不支持TAS跟踪功能。请先将雷达切换至停转模式后，再执行TAS跟踪操作。",
        "not_tracked": "该目标尚未起批，无法进入TAS跟踪。请先执行「全方位警戒」使雷达完成目标探测，再执行TAS跟踪。",
        "out_of_range": "该目标不在当前探测范围内（方位±60度、俯仰-5至70度、距离5至450km）。请调整雷达法线指向，或确认目标已进入雷达覆盖范围。",
        "tas_limit": "TAS跟踪目标数量已达到上限（10批），无法继续添加。",
        "hz_limit": "10Hz数据率目标数量已达到上限（10批），无法继续增加。",
    },
    "tas_disengage": {
        "not_in_tas": "该目标当前未处于TAS跟踪状态，无法执行取消操作。请确认该目标是否正在接受TAS跟踪。",
    },
    "set_steer": {
        "mode": "天线法线指向调整仅在停转模式下生效。请先将雷达切换至停转模式后，再执行该操作。",
    },
    "set_search_zone": {
        "mode": "搜索区参数配置仅在停转模式下生效。请先将雷达切换至停转模式后，再执行该操作。",
    },
}

def _friendly(tool: str, msg: str) -> str:
    h = _HINTS.get(tool, {})
    if "停转" in msg or "转动" in msg:
        return h.get("mode", msg)
    if "起批" in msg:
        return h.get("not_tracked", msg)
    if "探测范围" in msg or ("方位" in msg and "±60" in msg):
        return h.get("out_of_range", msg)
    if "TAS" in msg and "上限" in msg:
        return h.get("tas_limit", msg)
    if "10Hz" in msg and "上限" in msg:
        return h.get("hz_limit", msg)
    if "不在TAS" in msg:
        return h.get("not_in_tas", msg)
    if "不存在" in msg:
        return "该目标不存在或尚未起批。请先执行「有哪些目标」确认当前已起批目标列表后，再尝试操作。"
    return msg


# =============================================================================
# Skill 类
# =============================================================================

class RadarCommandSkill(Skill):

    @property
    def name(self) -> str:
        return "radar_command"

    @property
    def description(self) -> str:
        return "雷达控制：开关机、模式切换、天线转向、搜索区设置、TAS跟踪、目标识别等"

    def get_tools(self) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "filter_targets",
                    "description": "按方位角、距离、高度、跟踪模式等条件筛选目标，返回匹配目标列表",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "azimuth_lo": {"type": "number", "description": "方位角下限（度），0=正北，90=正东"},
                            "azimuth_hi": {"type": "number", "description": "方位角上限（度）"},
                            "min_distance_km": {"type": "number", "description": "最小距离（km）"},
                            "max_distance_km": {"type": "number", "description": "最大距离（km）"},
                            "min_altitude_km": {"type": "number", "description": "最低高度（km）"},
                            "max_altitude_km": {"type": "number", "description": "最高高度（km）"},
                            "target_type": {"type": "string", "description": "目标类型/型号（如F22、Su30）"},
                            "tracking_mode": {"type": "string", "description": "跟踪模式：tas（TAS跟踪中）/ tws（已起批非TAS）/ none（未起批）"},
                            "quadrant": {"type": "integer", "description": "象限：1=0-90°，2=90-180°，3=180-270°，4=270-360°"},
                            "has_tas": {"type": "boolean", "description": "是否在TAS跟踪中"},
                            "tracked": {"type": "boolean", "description": "是否已起批"},
                        },
                        "required": [],
                    },
                },
            },
        ]

    def _precheck(self, action: str, state: dict) -> Optional[str]:
        """前置检查。返回 None 表示通过，返回字符串表示拒绝原因。"""
        # ── 铁律：必须成功获取雷达状态才能执行任何操作 ──
        # state 必须包含 power 和 mode，否则认为状态无效
        if state is None or "power" not in state or "mode" not in state:
            return "无法获取雷达当前状态，请稍后重试。"
        power = state.get("power", False)
        mode = state.get("mode", "spin")
        # 状态查询类工具：任何时候都能查（不管雷达开没开）
        status_actions = {"get_radar_status", "get_tracks", "get_track_detail", "get_status"}
        if not power and action not in ("power_on", "power_off") and action not in status_actions:
            return "当前雷达处于关机状态，无法执行该操作。请先执行「开机」指令开启雷达。"
        stop_required = {"tas_engage", "tas_disengage", "set_steer", "set_search_zone"}
        if action in stop_required and mode == "spin":
            hints = {
                "tas_engage": "当前雷达处于转动模式，不支持TAS跟踪功能。请先将雷达切换至停转模式后，再执行TAS跟踪操作。",
                "tas_disengage": "当前雷达处于转动模式，不支持取消TAS跟踪操作。请先将雷达切换至停转模式后，再执行该操作。",
                "set_steer": "当前雷达处于转动模式，天线法线指向无法手动调整。请先将雷达切换至停转模式后，再执行法线调整操作。",
                "set_search_zone": "当前雷达处于转动模式，搜索区参数无法设置。请先将雷达切换至停转模式后，再执行搜索区配置。",
            }
            return hints[action]
        return None

    def execute(self, action: str, params: dict, context: dict) -> ToolResult:
        # 读配置不依赖雷达状态
        sim = get_simulator()
        state = sim.get_state_snapshot()

        # 前置检查
        pre = self._precheck(action, state)
        if pre:
            return self._result_to_tool_result(error(pre))

        try:
            # ---- 开关机 ----
            if action == "power_on":
                sim.set_power(True)
                return self._result_to_tool_result(success("雷达已开机，检测流程已启动。"))

            elif action == "power_off":
                sim.set_power(False)
                return self._result_to_tool_result(success("雷达已关机，检测流程已停止。"))

            # ---- 模式切换 ----
            elif action == "set_mode":
                mode = params.get("mode", "")
                if mode not in ("spin", "stop"):
                    return self._result_to_tool_result(error(f"模式必须是 spin（转动）或 stop（停转），当前：{mode}"))
                sim.set_mode(mode)
                names = {"spin": "转动（全方位搜索）", "stop": "停转（重点区域）"}
                return self._result_to_tool_result(success(f"雷达工作模式已切换为{names.get(mode, mode)}。"))

            # ---- 天线指向 ----
            elif action == "set_steer":
                azimuth = params.get("azimuth")
                elevation = params.get("elevation", 0)
                if azimuth is None:
                    return self._result_to_tool_result(error("请指定方位角，例如「指向45度」。"))
                sim.set_steer(float(azimuth), float(elevation))
                elev_str = f"，俯仰 {elevation}度" if elevation else ""
                return self._result_to_tool_result(success(f"天线法线已指向方位 {azimuth}度{elev_str}。"))

            # ---- 搜索区 ----
            elif action == "set_search_zone":
                p = params
                az_lo = p.get("azimuth_lo", -60)
                az_hi = p.get("azimuth_hi", 60)
                el_lo = p.get("elevation_lo", -5)
                el_hi = p.get("elevation_hi", 70)
                r_min = p.get("range_min", 5000)
                r_max = p.get("range_max", 450000)
                sim.set_search_zone(az_lo, az_hi, el_lo, el_hi, r_min, r_max)
                return self._result_to_tool_result(success(
                    f"搜索区已建立：方位 {az_lo}度～{az_hi}度，俯仰 {el_lo}度～{el_hi}度，"
                    f"距离 {r_min/1000:.0f}~{r_max/1000:.0f}km。"
                ))

            # ---- 高亮 ----
            elif action == "set_highlight":
                ids = params.get("target_ids", [])
                sim.set_highlight(ids)
                if not ids:
                    return self._result_to_tool_result(success("已清除目标高亮。"))
                return self._result_to_tool_result(success(f"已高亮目标：{', '.join(f'#{i}' for i in ids)}。"))

            # ---- 状态 ----
            elif action == "get_radar_status":
                state = sim.get_state_snapshot()
                mode_names = {"spin": "转动", "stop": "停转", "sleep": "休眠"}
                m = mode_names.get(state["mode"], state["mode"])
                power = "开启" if state["power"] else "关闭"
                angle = state.get("antenna_angle_deg", 0)
                targets = state.get("targets", [])
                tracked = [t for t in targets if t.get("tracked")]
                tas = [t for t in targets if t.get("tas_mode")]
                sz = state.get("search_zone", {})
                sz_set = state.get("search_zone_set", False)
                sz_info = ""
                if sz_set:
                    az = sz.get("azimuth", [])
                    sz_info = f"，搜索区方位 {az[0]}度～{az[1]}度"
                return self._result_to_tool_result(success(
                    f"雷达状态：模式={m}，功率={power}，天线={angle}度，"
                    f"跟踪目标={len(tracked)}批（其中TAS {len(tas)}批）{sz_info}。"
                ))

            # ---- 目标列表 ----
            elif action == "get_tracks":
                state = sim.get_state_snapshot()
                targets = state.get("targets", [])
                tas_tracking = state.get("tas_tracking", {})
                # 返回所有有检测记录的目标（detected 或 tracked 或 TAS跟踪中）
                tas_ids = set(tas_tracking.keys())
                active = [t for t in targets if t.get('tracked') or t.get('id') in tas_ids]
                if not active:
                    return self._result_to_tool_result(success("当前无跟踪目标。", {"tracks": []}))
                tas_t = [t for t in active if t.get("tas_mode")]
                tws_t = [t for t in active if not t.get("tas_mode")]
                parts = []
                if tas_t:
                    rates = {tid: tas_tracking.get(tid, "?") for tid in [t["id"] for t in tas_t]}
                    parts.append(f"TAS跟踪（{len(tas_t)}批）：" + "、".join(f"#{t['id']}({rates.get(t['id'], '?')}Hz)" for t in tas_t))
                if tws_t:
                    parts.append(f"TWS跟踪（{len(tws_t)}批）：" + "、".join(f"#{t['id']}" for t in tws_t))
                msg = "当前跟踪目标：" + "；".join(parts)
                data = {"tracks": [{"id": t["id"], "model": t.get("model", "未知"), "azimuth_deg": round(t.get("azimuth_deg", 0), 1), "range_km": round(t.get("distance_m", 0)/1000, 1), "elevation_deg": round(t.get("elevation_deg", 0), 1), "speed_mps": round(t.get("speed_mps", 0), 0), "heading_deg": round(t.get("heading_deg", 0), 0), "tas_mode": t.get("tas_mode", False), "data_rate": tas_tracking.get(t["id"]) if t.get("tas_mode") else None, "track_duration_s": t.get("track_duration_s", 0), "identified_model": t.get("identified_model", "")} for t in active]}
                return self._result_to_tool_result(success(msg, data))

            # ---- 识别 ----
            elif action == "identify_target":
                target_id = params.get("target_id")
                if target_id is None:
                    return self._result_to_tool_result(error("请指定目标批号，例如「识别2号目标」。"))
                state = sim.get_state_snapshot()
                target = next((t for t in state["targets"] if t["id"] == target_id), None)
                if not target:
                    return self._result_to_tool_result(error(f"目标 #{target_id} 不存在或尚未起批（用「有哪些目标」查看当前已起批的目标）。"))
                effective_model = target.get("model", "")
                target_obj = next((t for t in sim.targets if t.id == target_id), None)
                if target_obj:
                    # 同步完成识别（不等天线波束）
                    target_obj.identified_model = effective_model
                    target_obj.pending_identification = None
                current_ident = target.get("identified_model", "")
                if current_ident and current_ident != "未知":
                    return self._result_to_tool_result(success(f"目标 #{target_id} 已识别为 {current_ident}。"))
                return self._result_to_tool_result(success(f"已对目标 #{target_id} 完成识别，型号：{effective_model}。"))

            # ---- TAS ----
            elif action == "tas_engage":
                target_id = params.get("target_id")
                data_rate = params.get("data_rate", 1)
                if target_id is None:
                    return self._result_to_tool_result(error("请指定目标批号，例如「对1号目标进行TAS跟踪」。"))
                if data_rate not in (1, 5, 10):
                    return self._result_to_tool_result(error("数据率必须是 1、5 或 10（单位Hz）。"))
                ok, err_msg = sim.tas_engage(int(target_id), int(data_rate))
                if not ok:
                    return self._result_to_tool_result(error(_friendly("tas_engage", err_msg)))
                return self._result_to_tool_result(success(f"目标 #{target_id} 已进入 TAS 跟踪，数据率 {data_rate}Hz。"))

            elif action == "tas_disengage":
                target_id = params.get("target_id")
                if target_id is None:
                    return self._result_to_tool_result(error("请指定目标批号，例如「取消1号目标TAS跟踪」。"))
                ok, err_msg = sim.tas_disengage(int(target_id))
                if not ok:
                    return self._result_to_tool_result(error(_friendly("tas_disengage", err_msg)))
                return self._result_to_tool_result(success(f"目标 #{target_id} 已退出 TAS 跟踪，恢复 TWS 搜索检测。"))

            elif action == "tas_set_data_rate":
                target_id = params.get("target_id")
                data_rate = params.get("data_rate")
                if target_id is None or data_rate is None:
                    return self._result_to_tool_result(error("请指定目标批号和数据率，例如「批号一数据率调整为10Hz」。"))
                if data_rate not in (1, 5, 10):
                    return self._result_to_tool_result(error("数据率必须是 1、5 或 10（单位Hz）。"))
                ok, err_msg = sim.tas_set_data_rate(int(target_id), int(data_rate))
                if not ok:
                    return self._result_to_tool_result(error(err_msg))
                return self._result_to_tool_result(success(err_msg if err_msg else f"目标 #{target_id} 数据率已调整为 {data_rate}Hz。"))

            elif action == "filter_targets":
                valid_keys = {'azimuth_lo', 'azimuth_hi', 'min_distance_km', 'max_distance_km',
                              'min_altitude_km', 'max_altitude_km', 'target_type', 'tracking_mode',
                              'quadrant', 'has_tas', 'tracked'}
                args = {k: v for k, v in params.items() if k in valid_keys and v is not None}
                ok, msg = sim.filter_targets(**args)
                if ok:
                    # 构建 data 中的 tracks 列表（与 get_tracks 格式一致）
                    state = sim.get_state_snapshot()
                    tas_tracking = state.get('tas_tracking', {})
                    targets_all = state.get('targets', [])
                    # 手动复现 filter 逻辑，拿到 targets 列表
                    import re as _re
                    _results = targets_all
                    if 'azimuth_lo' in args or 'azimuth_hi' in args:
                        lo = args.get('azimuth_lo', 0)
                        hi = args.get('azimuth_hi', 360)
                        def _az_in_range(az):
                            return lo <= az <= hi or lo <= (az-360) <= hi or lo <= (az+360) <= hi
                        _results = [t for t in _results if _az_in_range(t.get('azimuth_deg', 0))]
                    if 'quadrant' in args:
                        _q = args['quadrant']
                        _qr = {1: (0,90), 2: (90,180), 3: (180,270), 4: (270,360)}
                        _lo, _hi = _qr.get(_q, (0,360))
                        _results = [t for t in _results if _lo <= t.get('azimuth_deg', 0) < _hi]
                    if 'target_type' in args:
                        _tt = args['target_type'].lower()
                        _results = [t for t in _results
                                   if (t.get('identified_model') and _tt in t.get('identified_model','').lower()) or
                                      (not t.get('identified_model') and t.get('model') and _tt in t.get('model','').lower())]
                    if 'has_tas' in args:
                        _tas_ids = set(tas_tracking.keys())
                        _results = [t for t in _results if t.get('id') in _tas_ids] if args['has_tas'] else \
                                   [t for t in _results if t.get('id') not in _tas_ids]
                    if 'tracked' in args:
                        _results = [t for t in _results if t.get('tracked') == args['tracked']]
                    tracks_data = [{
                        'id': t['id'], 'model': t.get('model','未知'),
                        'azimuth_deg': round(t.get('azimuth_deg',0),1),
                        'range_km': round(t.get('distance_m',0)/1000,1),
                        'elevation_deg': round(t.get('elevation_deg',0),1),
                        'speed_mps': round(t.get('speed_mps',0),0),
                        'heading_deg': round(t.get('heading_deg',0),0),
                        'tas_mode': t.get('id') in tas_tracking,
                        'data_rate': tas_tracking.get(t['id']),
                        'track_duration_s': t.get('track_duration_s',0),
                        'identified_model': t.get('identified_model') or t.get('model',''),
                    } for t in _results]
                    return self._result_to_tool_result(success(msg, {'tracks': tracks_data}))
                else:
                    return self._result_to_tool_result(error(msg))

            # ---- 目标数量 ----
            elif action == "set_target_count":
                count = params.get("count")
                if count is None:
                    return self._result_to_tool_result(error("请指定目标数量，例如「设置5个目标」。"))
                count = int(count)
                if count < 0:
                    return self._result_to_tool_result(error("目标数量不能为负数。"))
                sim.set_target_count(count)
                return self._result_to_tool_result(success(f"目标数量已设置为 {count} 批。"))

            # ---- 重置 ----
            elif action == "reset_simulation":
                sim.reset_targets()
                return self._result_to_tool_result(success("仿真已重置，所有目标跟踪和识别状态已清除。"))

            # ---- 单目标详情 ----
            elif action == "get_track_detail":
                target_id = params.get("target_id")
                field = params.get("field", "")
                if target_id is None:
                    return self._result_to_tool_result(error("请指定目标批号，例如「目标1的位置」。"))
                state = sim.get_state_snapshot()
                target = next((t for t in state["targets"] if t["id"] == target_id), None)
                if not target:
                    return self._result_to_tool_result(error(f"目标 #{target_id} 不存在或尚未起批（用「有哪些目标」查看当前已起批的目标）。"))
                tas_tracking = state.get("tas_tracking", {})
                FIELD_MAP = {
                    "方位": lambda t: f"{t['azimuth_deg']:.1f}度",
                    "距离": lambda t: f"{t['distance_m']/1000:.1f}km",
                    "高度": lambda t: f"{t['elevation_deg']:.1f}度",
                    "属性": lambda t: f"机型：{t.get('model','未知')}，类型：{t.get('track_type','未知')}",
                    "跟踪时长": lambda t: f"{t.get('track_duration_s', 0):.0f}秒",
                    "跟踪模式": lambda t: "TAS" if t.get("tas_mode") else "TWS",
                    "数据率": lambda t: f"{tas_tracking.get(t['id'], '无')}Hz",
                }
                if field not in FIELD_MAP:
                    return self._result_to_tool_result(error(f"未知字段：{field}，可用：{'/'.join(FIELD_MAP.keys())}"))
                value = FIELD_MAP[field](target)
                return self._result_to_tool_result(success(f"目标 #{target_id} {field}：{value}。"))

            else:
                return self._result_to_tool_result(error(f"未知动作：{action}"))

        except Exception as e:
            return self._result_to_tool_result(error(f"执行异常：{e}"))

    def _result_to_tool_result(self, result: dict) -> ToolResult:
        return ToolResult(
            success=result.get("success", False),
            output=result.get("message", ""),
            error=None if result.get("success") else result.get("message"),
            data=result.get("data"),  # 保留原始 data 供预处理层解析
        )

    def get_state(self) -> dict:
        sim = get_simulator()
        return sim.get_state_snapshot()
