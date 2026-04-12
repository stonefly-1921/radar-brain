# -*- coding: utf-8 -*-
"""
Step Registry - 从 SKILL.md 动态解析生成步骤
"""
import re
import os

import asyncio
import logging

logger = logging.getLogger("uvicorn")


def load_skill_md() -> str:
    """加载 SKILL.md 内容"""
    path = os.path.join(os.path.dirname(__file__), "skills", "radar_command", "SKILL.md")
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse_steps_from_skill(skill_md: str) -> dict[str, dict]:
    """
    从 SKILL.md 解析工具定义。
    格式：### tool: {name}\n...参数/前置条件/返回...
    """
    steps = {}
    # 匹配 ### tool: get_tracks 等
    pattern = r'### tool: (\w+)\s+(.*?)(?=\n### tool:|\Z)'
    for match in re.finditer(pattern, skill_md, re.DOTALL):
        name = match.group(1)
        body = match.group(2)
        steps[name] = {
            "name": name,
            "description": _extract_description(body),
            "params": _extract_params(body),
            "preconditions": _extract_preconditions(body),
            "returns": _extract_returns(body),
            "requires_radar_on": "执行条件" in body and "雷达已开机" in body,
            "requires_stop_mode": "停转模式" in body or "必须先停转" in body,
            "async_supported": "异步支持" in body and "是" in body,
            "async_wait_seconds": _extract_async_wait_seconds(body),
        }
    return steps


def _extract_description(body: str) -> str:
    """提取执行条件作为description"""
    lines = body.strip().split("\n")
    desc_lines = []
    for line in lines:
        if line.startswith("执行条件："):
            desc_lines.append(line)
        elif line.startswith("参数："):
            break
    return "\n".join(desc_lines) if desc_lines else body.strip()[:100]


def _extract_params(body: str) -> dict:
    """提取参数定义"""
    params = {}
    in_params = False
    for line in body.split("\n"):
        if line.startswith("参数："):
            in_params = True
            continue
        if in_params and line.strip() and not line.startswith("前置") and not line.startswith("返回"):
            # 格式: - param_name: 说明
            m = re.match(r"- (\w+)\s*\(([^)]+)\)", line)
            if m:
                params[m.group(1)] = m.group(2)
        if line.startswith("前置") or line.startswith("返回"):
            in_params = False
    return params


def _extract_preconditions(body: str) -> list[str]:
    """提取前置条件"""
    pres = []
    for line in body.split("\n"):
        if line.startswith("前置条件："):
            pres.append(line.replace("前置条件：", "").strip())
    return pres


def _extract_returns(body: str) -> dict:
    """提取返回格式"""
    returns = {}
    in_returns = False
    for line in body.split("\n"):
        if line.startswith("返回："):
            in_returns = True
            continue
        if in_returns and line.strip() and line.startswith("-"):
            m = re.match(r"- (\w+)：(.+)", line)
            if m:
                returns[m.group(1)] = m.group(2)
        if in_returns and line.startswith("错误处理"):
            in_returns = False
    return returns


def _extract_async_wait_seconds(body: str) -> int:
    """提取异步等待秒数"""
    m = re.search(r"异步等待时间[：:]\s*(\d+)", body)
    return int(m.group(1)) if m else 30


def parse_orchestration_rules(skill_md: str) -> list[dict]:
    """
    从 SKILL.md 的 ## 编排规则 部分解析步骤序列。
    返回 [{"rule": "TAS跟踪", "steps": ["get_tracks", "set_mode", "set_steer", "tas_engage"]}, ...]
    """
    rules = []
    # 找到 ## 编排规则 section
    section_match = re.search(r'## 编排规则\n', skill_md)
    if not section_match:
        return rules

    content = skill_md[section_match.end():]
    # 找到下一个 ## 标题来限定范围
    next_section = re.search(r'\n## ', content)
    section = content[:next_section.start()] if next_section else content

    # 按 ### 规则N： 标题分割各规则块
    rule_blocks = re.split(r'\n(?=### 规则\d+：)', section)

    for block in rule_blocks:
        block = block.strip()
        if not block:
            continue
        # 提取规则标题
        header_match = re.match(r'### 规则\d+：(.*)$', block, re.MULTILINE)
        if not header_match:
            continue
        rule_name = header_match.group(1).strip()

        # 提取步骤名 [tool_name]（可能带参数如 [tool(param)]）
        step_names = re.findall(r'\[(\w+)', block)
        if step_names:
            rules.append({
                "name": rule_name,
                "steps": step_names
            })

    return rules


# 全局：首次加载时解析
_SKILL_MD = load_skill_md()
TOOL_DEFINITIONS = parse_steps_from_skill(_SKILL_MD)
ORCHESTRATION_RULES = parse_orchestration_rules(_SKILL_MD)


# =============================================================================
# Step 实现（从 TOOL_DEFINITIONS 动态读取 description/preconditions）
# =============================================================================

def _sync_to_async(sync_fn, *args, **kwargs):
    """将同步函数包装为 async 函数"""
    loop = asyncio.get_event_loop()
    return loop.run_in_executor(None, lambda: sync_fn(*args, **kwargs))


class Step:
    id: str
    name: str
    description: str
    preconditions: list[str]
    requires_radar_on: bool
    tool_name: str

    async def execute(self, context: dict, skill_executor) -> dict:
        raise NotImplementedError

    def _fetch_fresh_radar_state(self) -> dict:
        """获取最新雷达状态（各 Step 子类按需调用，避免用 orchestrator 传入的旧快照）"""
        try:
            import urllib.request, json as _json
            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=2)
            return _json.loads(req.read().decode())
        except Exception:
            return None


class GetTracksStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("get_tracks", {})
        self.id = "get_tracks"
        self.name = info.get("name", "获取目标列表")
        self.description = info.get("description", "获取当前所有跟踪目标列表")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "get_tracks"

    async def execute(self, context: dict, skill_executor) -> dict:
        try:
            # 获取最新状态（避免用 orchestrator 传入的旧快照）
            fresh = self._fetch_fresh_radar_state()
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, lambda: skill_executor.execute_tool(self.tool_name, {})
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[GetTracksStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class SetModeStopStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("set_mode", {})
        self.id = "set_mode_stop"
        self.name = "切换停转模式"
        self.description = "将雷达切换到停转模式"
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "set_mode"

    async def execute(self, context: dict, skill_executor) -> dict:
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, lambda: skill_executor.execute_tool(self.tool_name, {"mode": "stop"})
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[SetModeStopStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class SetSteerStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("set_steer", {})
        self.id = "set_steer"
        self.name = info.get("name", "天线转向")
        self.description = info.get("description", "将雷达天线转向指定方位")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "set_steer"

    async def execute(self, context: dict, skill_executor) -> dict:
        params = context.get("params", {})
        azimuth = params.get("azimuth", 0)
        elevation = params.get("elevation", 0)
        # 尝试从最新状态重新获取目标方位（避免用 orchestrator 传入的旧快照）
        fresh = self._fetch_fresh_radar_state()
        if fresh:
            target_id = params.get("target_id")
            if target_id:
                tgt = next((t for t in fresh.get("targets", []) if t.get("id") == target_id), None)
                if tgt:
                    azimuth = tgt.get("azimuth_deg", azimuth)
                    logger.info(f"[SetSteerStep] 刷新目标#{target_id}方位: {azimuth:.1f}度")
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: skill_executor.execute_tool(self.tool_name, {"azimuth": azimuth, "elevation": elevation}),
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[SetSteerStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class TasEngageStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("tas_engage", {})
        self.id = "tas_engage"
        self.name = info.get("name", "启动TAS跟踪")
        self.description = info.get("description", "对目标启动TAS跟踪")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "tas_engage"

    async def execute(self, context: dict, skill_executor) -> dict:
        # 执行前重新拉取最新雷达状态（避免用 orchestrator 传入的旧快照）
        fresh = self._fetch_fresh_radar_state()
        if fresh is None:
            return {"success": False, "error": "无法获取雷达状态，请检查雷达连接"}
        if not fresh.get("power"):
            return {"success": False, "error": "雷达未开机，请先执行开机指令"}
        
        params = context.get("params", {})
        target_id = params.get("target_id", 1)
        data_rate = params.get("data_rate", 1)
        
        # 若当前不是停转模式，先切换到停转
        if fresh.get("mode") != "stop":
            logger.info("[TasEngageStep] 当前非停转模式，先切换...")
            loop = asyncio.get_event_loop()
            stop_result = await loop.run_in_executor(
                None, lambda: skill_executor.execute_tool("set_mode", {"mode": "stop"})
            )
            if not stop_result.get("success"):
                return {"success": False, "error": f"切换停转模式失败：{stop_result.get('error', '未知原因')}"}
        
        # 获取目标最新方位
        try:
            loop = asyncio.get_event_loop()
            tracks_result = await loop.run_in_executor(
                None, lambda: skill_executor.execute_tool("get_tracks", {})
            )
            if tracks_result.get("success"):
                import json
                tracks_data = tracks_result.get("output", "")
                if isinstance(tracks_data, str):
                    tracks_data = json.loads(tracks_data)
                targets = tracks_data.get("tracks", []) if isinstance(tracks_data, dict) else []
                tgt = next((t for t in targets if str(t.get("id")) == str(target_id)), None)
                if tgt and tgt.get("tracked"):
                    az = tgt.get("azimuth_deg", 0)
                    logger.info(f"[TasEngageStep] 目标#{target_id}方位={az:.1f}度，先指向...")
                    steer_result = await loop.run_in_executor(
                        None, lambda: skill_executor.execute_tool("set_steer", {"azimuth": az, "elevation": 0})
                    )
                    if not steer_result.get("success"):
                        return {"success": False, "error": f"天线指向失败：{steer_result.get('error', '未知原因')}"}
        except Exception as e:
            logger.warning(f"[TasEngageStep] 获取目标方位异常: {e}")
        
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: skill_executor.execute_tool(
                    self.tool_name, {"target_id": target_id, "data_rate": data_rate}
                ),
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[TasEngageStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class TasDisengageStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("tas_disengage", {})
        self.id = "tas_disengage"
        self.name = info.get("name", "取消TAS跟踪")
        self.description = info.get("description", "取消TAS跟踪")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "tas_disengage"

    async def execute(self, context: dict, skill_executor) -> dict:
        params = context.get("params", {})
        target_id = params.get("target_id")
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: skill_executor.execute_tool(self.tool_name, {"target_id": target_id} if target_id else {}),
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[TasDisengageStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class IdentifyTargetStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("identify_target", {})
        self.id = "identify_target"
        self.name = info.get("name", "目标识别")
        self.description = info.get("description", "向目标发送识别请求")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "identify_target"
        self.async_supported = info.get("async_supported", False)
        self.async_wait_seconds = info.get("async_wait_seconds", 0)

    async def execute(self, context: dict, skill_executor) -> dict:
        params = context.get("params", {})
        target_id = params.get("target_id", 1)
        # 用最新状态验证目标仍存在（避免用 orchestrator 传入的旧快照）
        fresh = self._fetch_fresh_radar_state()
        if fresh:
            tgt = next((t for t in fresh.get("targets", []) if t.get("id") == target_id), None)
            if not tgt:
                logger.warning(f"[IdentifyTargetStep] 目标#{target_id}在当前状态中不存在，跳过识别")
                return {"success": False, "error": f"目标 #{target_id} 不存在"}
            logger.info(f"[IdentifyTargetStep] 目标#{target_id} 当前方位={tgt.get('azimuth_deg',0):.1f}度")
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: skill_executor.execute_tool(self.tool_name, {"target_id": target_id}),
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[IdentifyTargetStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class SetSearchZoneStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("set_search_zone", {})
        self.id = "set_search_zone"
        self.name = info.get("name", "设置搜索区")
        self.description = info.get("description", "设置雷达搜索区")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "set_search_zone"

    async def execute(self, context: dict, skill_executor) -> dict:
        params = context.get("params", {})
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, lambda: skill_executor.execute_tool(self.tool_name, params)
            )
            if result.get("success"):
                return {"success": True, "data": result.get("output", "")}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[SetSearchZoneStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


class FilterTargetsStep(Step):
    def __init__(self):
        info = TOOL_DEFINITIONS.get("filter_targets", {})
        self.id = "filter_targets"
        self.name = info.get("name", "筛选目标")
        self.description = info.get("description", "按方位/距离/高度/跟踪模式等条件筛选目标")
        self.preconditions = info.get("preconditions", [])
        self.requires_radar_on = info.get("requires_radar_on", True)
        self.tool_name = "filter_targets"

    async def execute(self, context: dict, skill_executor) -> dict:
        params = context.get("params", {})
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, lambda: skill_executor.execute_tool(self.tool_name, params)
            )
            if result.get("success"):
                return {"success": True, "data": {"message": result.get("output", "")}}
            else:
                return {"success": False, "error": result.get("error", "未知错误")}
        except Exception as e:
            logger.error(f"[FilterTargetsStep] 执行异常: {e}")
            return {"success": False, "error": str(e)}


STEP_REGISTRY: dict[str, Step] = {}


def register_step(step: Step):
    STEP_REGISTRY[step.id] = step


def register_all_steps():
    """注册所有步骤到注册表"""
    steps = [
        GetTracksStep(),
        SetModeStopStep(),
        SetSteerStep(),
        TasEngageStep(),
        TasDisengageStep(),
        IdentifyTargetStep(),
        SetSearchZoneStep(),
        FilterTargetsStep(),
    ]
    for step in steps:
        register_step(step)
    logger.info(f"[StepRegistry] 已注册 {len(steps)} 个步骤: {list(STEP_REGISTRY.keys())}")
