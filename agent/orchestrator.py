# -*- coding: utf-8 -*-
"""
Orchestrator - 主编排器，协调 PlanParser + StepExecutor
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))  # 确保同目录模块可互导入

import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass

import yaml

from step_registry import STEP_REGISTRY, register_all_steps
from step_executor import StepExecutor, ExecutionPlan
from plan_parser import PlanParser
from loop_detection import LoopDetector
from abort_handler import AbortHandler, AbortScope
from streaming import StreamingEmitter
from usage_stats import UsageStats

logger = logging.getLogger("uvicorn")

# 配置文件路径
_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "plan_config.yaml")


def _load_config() -> dict:
    """从 plan_config.yaml 加载配置"""
    try:
        with open(_CONFIG_PATH) as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.warning(f"[Orchestrator] 加载配置文件失败: {e}，使用硬编码默认值")
        return {}


@dataclass
class OrchestrationResult:
    success: bool
    reply: str
    plan_summary: dict
    steps_executed: int
    steps_failed: int
    async_task_id: str | None = None


class Orchestrator:
    """
    主编排器。
    接收用户输入 → PlanParser 拆解 → StepExecutor 执行 → 返回结果
    """

    def __init__(self, skill_executor, llm_client):
        self.skill_executor = skill_executor
        self.llm_client = llm_client
        self.plan_parser = PlanParser()
        self.plan_parser.set_client(llm_client)

        # P2 模块：abort、streaming、usage_stats
        self.abort_handler = AbortHandler()
        self.stream_emitter = StreamingEmitter()
        self.usage_stats = UsageStats()

        self.step_executor = StepExecutor(
            skill_executor,
            abort_handler=self.abort_handler,
            stream_emitter=self.stream_emitter,
        )
        register_all_steps()  # 注册所有步骤

        # 从 SKILL.md 加载 Routing Rules
        self._skill_md_path = os.path.join(os.path.dirname(__file__), 'skills', 'radar_command', 'SKILL.md')
        self._status_queries = []
        self._direct_keywords = []
        self._llm_conditions = []
        self._load_routing_rules()

        # 循环检测
        config = _load_config()
        loop_cfg = config.get("loop_detection", {})
        self.loop_detector = LoopDetector(
            max_calls_per_window=loop_cfg.get("max_calls_per_window", 3),
            window_seconds=loop_cfg.get("window_seconds", 60.0),
        )

        logger.info(f"[Orchestrator] 初始化完成，状态查询: {len(self._status_queries)}，直接执行关键词: {len(self._direct_keywords)}，LLM编排条件: {len(self._llm_conditions)}")

    def _load_routing_rules(self):
        """从 SKILL.md 的 Routing Rules 章节加载路由声明（通用编排器）"""
        import re
        try:
            with open(self._skill_md_path) as _f:
                _content = _f.read()
        except Exception:
            return

        # 提取 Routing Rules 章节
        _routing_match = re.search(r'\n## Routing Rules\n\s*((?:.|\n)*?)(?=\n## |\Z)', _content)
        if not _routing_match:
            return
        _section = _routing_match.group(1)

        # 加载状态查询关键词
        _sq_match = re.search(r'### 状态查询类[\s\S]*?((?:- `"[^"]+"`.*?\n)+)', _section)
        if _sq_match:
            self._status_queries = re.findall(r'`"([^"]+)"`', _sq_match.group(1))

        # 加载直接执行关键词（直接调工具）
        _dir_match = re.search(r'### 直接执行关键词[\s\S]*?(?=\n###|\Z)', _section)
        if _dir_match:
            self._direct_keywords = []
            for _line in _dir_match.group(0).split('\n'):
                _line = _line.strip().rstrip(',')
                if _line and not _line.startswith('#') and not _line.startswith('当') and not _line.startswith('|'):
                    self._direct_keywords.extend([w.strip() for w in _line.split(',') if w.strip()])

        # 加载 LLM 编排触发条件（多域组合声明）
        # 格式：每行一个"域1关键词 + 域2关键词"的组合，如 "开机, 识别"
        # 只要消息同时含同一行里的所有关键词，即触发 LLM
        self._llm_conditions = []  # list of [keyword_list]
        _llm_match = re.search(r'### LLM编排触发条件[\s\S]*?(?=\n###|\Z)', _section)
        if _llm_match:
            _llm_text = _llm_match.group(0)
            for _line in _llm_text.split('\n'):
                _line = _line.strip()
                if not _line or _line.startswith('#') or _line.startswith('|') or '动作域' in _line or '触发规则' in _line or '当消息' in _line or '消息同时' in _line or '消息包含' in _line:
                    continue
                _kws = [w.strip() for w in _line.split(',') if w.strip()]
                if len(_kws) >= 2:
                    self._llm_conditions.append(_kws)

    def _matches_llm_condition(self, message: str) -> bool:
        """检查消息是否满足某个 LLM 编排触发条件（所有关键词直接在消息中）"""
        for _condition in self._llm_conditions:
            if all(_kw in message for _kw in _condition):
                return True
        return False

    def abort(self, scope: str = "plan", reason: str = ""):
        """供外部调用的中断接口"""
        try:
            s = AbortScope(scope)
        except ValueError:
            s = AbortScope.PLAN
        self.abort_handler.set_abort(s, reason)

    def reset_abort(self, scope: str = None):
        """重置中断状态"""
        s = None
        if scope:
            try:
                s = AbortScope(scope)
            except ValueError:
                s = None
        self.abort_handler.reset(s)

    async def receive(self, user_message: str, radar_state: dict) -> OrchestrationResult:
        """
        处理用户输入，决定走简单路径还是复杂路径。
        """
        logger.info(f"[Orchestrator] 收到指令: {user_message[:50]}")

        # 状态类查询（最高优先级）：直接调工具，不走 LLM
        # 从 SKILL.md 加载状态查询关键词（不在公共层硬编码）
        status_queries = getattr(self, '_status_queries', None)
        if status_queries is None:
            import os as _os, re as _re
            skill_md_path = _os.path.join(_os.path.dirname(__file__), 'skills', 'radar_command', 'SKILL.md')
            try:
                with open(skill_md_path, encoding='utf-8') as _f:
                    _content = _f.read()
                _section = _re.search(r'### 状态查询类[\s\S]*?((?:- [^\n]+\n)+)', _content)
                if _section:
                    self._status_queries = _re.findall(r'`"([^"]+)"', _section.group(1))
                else:
                    self._status_queries = []
            except Exception:
                self._status_queries = []
            status_queries = self._status_queries
        # 路由判断（按优先级）
        # 1. 状态查询 → 直接调工具
        if self._status_queries and any(q in user_message for q in self._status_queries):
            tracks_result = self.skill_executor.execute_tool("get_tracks", {})
            if tracks_result.get("success"):
                import json
                try:
                    raw_output = json.loads(tracks_result.get("output", ""))
                    reply_text = raw_output if isinstance(raw_output, str) else str(raw_output)
                except:
                    reply_text = str(tracks_result.get("output", ""))
            else:
                reply_text = "查询目标失败：" + str(tracks_result.get("error", ""))
            return OrchestrationResult(
                success=True,
                reply=reply_text,
                plan_summary={"forced_tool": "get_tracks"},
                steps_executed=1,
                steps_failed=0,
            )
        # 2. LLM 编排条件满足 → LLM 路径
        elif self._matches_llm_condition(user_message):
            logger.info(f"[Orchestrator] 多域指令，进入 LLM 编排")
        # 3. 单域或无域 → agent_loop
        else:
            logger.info("[Orchestrator] 单域/无域指令，交给 agent_loop")
            return OrchestrationResult(
                success=True,
                reply="[CONTINUE_TO_AGENT_LOOP]",
                plan_summary={},
                steps_executed=0,
                steps_failed=0,
            )

        # 循环检测：先用 MD5 hash 作为 key 避免特殊字符问题，record 先于 is_looping 检查
        command_key = hashlib.md5(user_message.strip().encode()).hexdigest()
        self.loop_detector.record(command_key)
        if self.loop_detector.is_looping(command_key):
            logger.warning(f"[Orchestrator] 检测到循环指令: {user_message[:30]}")
            return OrchestrationResult(
                success=False,
                reply="⚠️ 检测到重复指令超过3次，系统拒绝执行以防止死循环。",
                plan_summary={},
                steps_executed=0,
                steps_failed=0,
            )

        # 执行多步编排
        plan_data = await self.plan_parser.parse(user_message, radar_state, [])

        # 记录 token 用量
        if plan_data:
            self.usage_stats.record(
                input_tokens=plan_data.get("input_tokens", 0),
                output_tokens=plan_data.get("output_tokens", 0),
                model=getattr(self.llm_client, "model", "unknown"),
                command=user_message,
            )

        if plan_data is None or not plan_data.get("plan"):
            # 解析失败，交给 agent_loop
            logger.warning("[Orchestrator] 计划解析失败，交给agent_loop")
            return OrchestrationResult(
                success=True,
                reply="[CONTINUE_TO_AGENT_LOOP]",
                plan_summary={},
                steps_executed=0,
                steps_failed=0,
            )

        # 执行计划
        plan = ExecutionPlan(plan_data["plan"])
        executed_plan = await self.step_executor.execute_plan(plan, radar_state)

        # 生成回复
        reply = self._build_reply(executed_plan)

        # 提取 async_task_id（如果有异步任务）
        async_task_id = None
        for r in executed_plan.results:
            if isinstance(r.data, dict) and r.data.get("task_id"):
                async_task_id = r.data["task_id"]

        return OrchestrationResult(
            success=executed_plan.results and all(r.status == "success" for r in executed_plan.results),
            reply=reply,
            plan_summary=executed_plan.summary(),
            steps_executed=len(executed_plan.results),
            steps_failed=sum(1 for r in executed_plan.results if r.status == "failed"),
            async_task_id=async_task_id,
        )

    # 内部步骤名 → 面向操作员的自然语言映射
    STEP_NAME_MAP = {
        "get_tracks": "目标列表查询",
        "filter_targets": "目标筛选",
        "set_power": "开关机",
        "set_mode": "模式切换",
        "set_steer": "天线指向",
        "tas_engage": "TAS跟踪",
        "tas_disengage": "退出TAS",
        "identify_target": "目标识别",
        "get_radar_status": "雷达状态",
        "set_search_zone": "搜索区设置",
    }

    def _build_reply(self, plan: ExecutionPlan) -> str:
        """根据执行结果生成用户回复（面向操作员）"""
        if not plan.results:
            return "执行完成，但无步骤记录。"

        parts = []
        for r in plan.results:
            readable_name = self.STEP_NAME_MAP.get(r.step_id, r.step_id)
            if r.status == "success":
                if r.data and r.data.get("task_id"):
                    parts.append(f"⏳ {readable_name}任务已下达，等待结果...")
                else:
                    # r.data 是 {"success": bool, "output": str}，取 output 字段作为自然语言回复
                    raw = r.data.get("output", str(r.data)) if isinstance(r.data, dict) else str(r.data)
                    # 去掉可能残留的内部字段痕迹
                    parts.append(f"✅ {raw}")
            else:
                parts.append(f"❌ {readable_name}失败：{r.error}")

        failed = any(r.status == "failed" for r in plan.results)
        if failed:
            return "\n".join(parts)
        else:
            return "\n".join(parts)
