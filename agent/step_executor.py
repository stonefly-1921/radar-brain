# -*- coding: utf-8 -*-
"""
Step Executor - 状态机驱动的步骤执行器
"""
import asyncio
import json
import logging
from datetime import datetime

import uuid

from step_registry import STEP_REGISTRY, Step
from abort_handler import AbortHandler, AbortScope
ASYNC_TASKS: dict = {}  # 全局异步任务存储
from streaming import StreamingEmitter, StreamEvent

logger = logging.getLogger("uvicorn")


class StepStatus:
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class StepResult:
    def __init__(self, step_id: str, status: str, data=None, error=None, timestamp=None):
        self.step_id = step_id
        self.status = status
        self.data = data
        self.error = error
        self.timestamp = timestamp or datetime.now().isoformat()


class ExecutionPlan:
    def __init__(self, steps: list[dict]):
        """
        steps: [{"step_id": "get_tracks"}, {"step_id": "set_steer", "params": {"azimuth": 95.0}}]
        """
        self.steps = steps
        self.results: list[StepResult] = []
        self.current = 0

    def next_step(self):
        if self.current >= len(self.steps):
            return None
        s = self.steps[self.current]
        step = STEP_REGISTRY.get(s["step_id"])
        params = s.get("params", {})
        # step_type 由 LLM 在 plan 中指定，优先级高于 step.async_supported
        step_type = s.get("step_type", "sync")
        self.current += 1
        return step, params, step_type

    def is_complete(self) -> bool:
        return self.current >= len(self.steps)

    def add_result(self, result: StepResult):
        self.results.append(result)

    def summary(self) -> dict:
        return {
            "total": len(self.steps),
            "completed": self.current,
            "results": [
                {"step_id": r.step_id, "status": r.status, "error": r.error}
                for r in self.results
            ],
        }


def execute_async_if_needed(tool_name: str, params: dict, skill_executor, step_id: str = None, wait_seconds: int = 30) -> dict:
    """
    agent_loop 的 keyword 拦截调用此函数，实现工具的异步执行。
    如果工具支持异步（async_supported=True），立即返回"任务已下达"并启动后台等待。
    否则同步执行并返回结果。
    """
    from step_registry import STEP_REGISTRY
    step = STEP_REGISTRY.get(tool_name)
    async_supported = getattr(step, "async_supported", False) if step else False
    actual_wait = getattr(step, "async_wait_seconds", wait_seconds) if step else wait_seconds

    if async_supported:
        import time as _time_mod, threading
        task_id = str(uuid.uuid4())[:8]

        def bg_task():
            _time_mod.sleep(actual_wait)
            try:
                result = skill_executor.execute_tool(tool_name, params)
                ASYNC_TASKS[task_id] = {
                    "task_id": task_id, "step_id": step_id or tool_name,
                    "result": result, "status": "done",
                    "timestamp": _time_mod.time()
                }
            except Exception as e:
                ASYNC_TASKS[task_id] = {
                    "task_id": task_id, "step_id": step_id or tool_name,
                    "result": {"success": False, "error": str(e)}, "status": "done",
                    "timestamp": _time_mod.time()
                }

        threading.Thread(target=bg_task, daemon=True).start()
        return {"success": True, "task_id": task_id, "status": "pending", "step_id": step_id}
    else:
        return skill_executor.execute_tool(tool_name, params)

class StepExecutor:
    def __init__(self, skill_executor, state_file: str = None,
                 abort_handler: AbortHandler = None,
                 stream_emitter: StreamingEmitter = None):
        self.skill_executor = skill_executor
        self.state_file = state_file or "/root/.openclaw/agents/radar-brain/agent/step_state.json"
        self.max_loop_detection = 5
        self._current_plan_id: str | None = None
        self.abort_handler = abort_handler
        self.stream_emitter = stream_emitter

    def _load_state(self) -> dict:
        try:
            with open(self.state_file) as f:
                return json.load(f)
        except Exception:
            return {}

    def _fetch_radar_state(self) -> dict:
        """从API获取最新雷达状态，避免stale state问题"""
        try:
            import urllib.request
            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=2)
            return json.loads(req.read().decode())
        except Exception:
            return None

    def _save_state(self, plan_id: str, plan_steps: list[dict], step_results: list[dict], completed: bool, can_resume: bool, created_at: str = None):
        """
        持久化步骤执行状态到 step_state.json。
        - plan_steps: 原始计划步骤列表 [{"step_id": "...", "params": {...}}, ...]
        - step_results: 已完成步骤的执行结果列表 [{"step_id": "...", "status": "..."}, ...]
        支持断点续跑：保存完整的 plan_steps，执行时从第一个未完成的步骤继续。
        """
        now = datetime.now().isoformat()
        state = {
            "plan_id": plan_id,
            "created_at": created_at or now,
            "updated_at": now,
            "plan_steps": plan_steps,       # 原始计划步骤（用于断点续跑）
            "step_results": step_results,    # 已完成步骤的结果
            "completed": completed,
            "can_resume": can_resume,
        }
        try:
            with open(self.state_file, "w") as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            logger.info(f"[StepExecutor] 状态已保存: plan_id={plan_id}, completed={completed}, results_count={len(step_results)}")
        except Exception as e:
            logger.warning(f"[StepExecutor] 保存状态失败: {e}")

    def _build_step_record(self, result: StepResult) -> dict:
        """将 StepResult 转为可序列化的 dict"""
        record = {
            "step_id": result.step_id,
            "status": result.status,
            "timestamp": result.timestamp,
        }
        if result.data is not None:
            record["data"] = result.data
        if result.error is not None:
            record["error"] = result.error
        return record

    def get_resumable_plan(self) -> dict | None:
        """
        检查是否有可恢复的执行状态。
        返回 state dict（含 plan_steps + step_results），调用方可用这些信息重建 ExecutionPlan 并继续执行。
        """
        state = self._load_state()
        if state and state.get("can_resume") and not state.get("completed"):
            logger.info(f"[StepExecutor] 发现可恢复状态: plan_id={state.get('plan_id')}, step_results={len(state.get('step_results', []))}")
            return state
        return None

    def clear_state(self):
        """清除持久化状态"""
        try:
            with open(self.state_file, "w") as f:
                json.dump({}, f)
        except Exception:
            pass

    async def execute_plan(self, plan: ExecutionPlan, radar_state: dict = None, plan_id: str = None) -> ExecutionPlan:
        """
        按顺序执行计划。遇到失败则中断。
        支持断点续跑：保存完整 plan_steps + step_results，执行时从第一个未完成步骤继续。
        返回带结果的 plan 对象。
        """
        # 每次执行计划前，重新从API获取最新雷达状态（避免stale state）
        loop = asyncio.get_event_loop()
        radar_state = await loop.run_in_executor(self._fetch_radar_state) or radar_state or {}
        plan_id = plan_id or str(uuid.uuid4())
        self._current_plan_id = plan_id
        created_at = datetime.now().isoformat()

        # 保存原始计划步骤（用于断点续跑）
        original_plan_steps = list(plan.steps)

        # 初始保存（空结果）
        self._save_state(plan_id, original_plan_steps, [], False, True, created_at)

        while not plan.is_complete():
            # 检查中断
            if self.abort_handler:
                should_abort, reason = self.abort_handler.check_abort(AbortScope.STEP)
                if should_abort:
                    logger.info(f"[StepExecutor] 步骤中断: {reason}")
                    if self.stream_emitter:
                        await self.stream_emitter.emit(StreamEvent.STEP_FAILED, step.id if 'step' in locals() else 'unknown', reason)
                    break

            step, params, step_type = plan.next_step()
            if step is None:
                break

            logger.info(f"[StepExecutor] 执行步骤: {step.id} params={params} type={step_type}")

            # 发射步骤开始事件
            if self.stream_emitter:
                await self.stream_emitter.emit_step_start(step.id, params)

            # 前置条件检查
            if step.requires_radar_on and not radar_state.get("power"):
                result = StepResult(step.id, StepStatus.FAILED, error="雷达未开机")
                plan.add_result(result)
                logger.warning(f"[StepExecutor] 步骤 {step.id} 失败：雷达未开机")
                step_records = [self._build_step_record(r) for r in plan.results]
                self._save_state(plan_id, original_plan_steps, step_records, False, True, created_at)
                break

            # step_type 由 LLM plan 指定；async/polling 由 step_type 决定，不等待完成
            if step_type == "async":
                import time as _time_mod
                task_id = str(uuid.uuid4())[:8]
                wait_seconds = getattr(step, "async_wait_seconds", 30)
                skill_exec = self.skill_executor

                def bg_task():
                    _time_mod.sleep(wait_seconds)
                    try:
                        result = skill_exec.execute_tool(step.tool_name, params)
                        ASYNC_TASKS[task_id] = {
                            "task_id": task_id, "step_id": step.id,
                            "result": result, "status": "done",
                            "timestamp": _time_mod.time()
                        }
                    except Exception as e:
                        ASYNC_TASKS[task_id] = {
                            "task_id": task_id, "step_id": step.id,
                            "result": {"success": False, "error": str(e)}, "status": "done",
                            "timestamp": _time_mod.time()
                        }

                import threading
                threading.Thread(target=bg_task, daemon=True).start()
                result = StepResult(step.id, StepStatus.SUCCESS,
                                   data={"task_id": task_id, "status": "pending"})
                plan.add_result(result)
                step_records = [self._build_step_record(r) for r in plan.results]
                self._save_state(plan_id, original_plan_steps, step_records, False, True, created_at)
                continue

            # polling 步骤：轮询等待条件满足
            if step_type == "polling":
                import time as _time_mod
                poll_interval = getattr(step, "poll_interval", 2)
                poll_timeout = getattr(step, "poll_timeout", 60)
                skill_exec = self.skill_executor
                _logger = logger

                def polling_task():
                    deadline = _time_mod.time() + poll_timeout
                    while _time_mod.time() < deadline:
                        _time_mod.sleep(poll_interval)
                        try:
                            r = skill_exec.execute_tool(step.tool_name, params)
                            # 检查是否满足成功条件：targets 非空 或 tracking_mode != none
                            if r.get("success"):
                                data = r.get("data", {})
                                targets = data.get("targets", []) if isinstance(data, dict) else []
                                if targets:
                                    ASYNC_TASKS[f"poll_{step.id}"] = {
                                        "task_id": f"poll_{step.id}",
                                        "step_id": step.id,
                                        "result": r,
                                        "status": "done",
                                        "timestamp": _time_mod.time()
                                    }
                                    _logger.info(f"[Polling] {step.id} 条件满足，{len(targets)} 个目标")
                                    return
                        except Exception as e:
                            _logger.warning(f"[Polling] {step.id} 轮询异常: {e}")
                    # 超时
                    ASYNC_TASKS[f"poll_{step.id}"] = {
                        "task_id": f"poll_{step.id}",
                        "step_id": step.id,
                        "result": {"success": False, "error": f"轮询超时（{poll_timeout}秒）"},
                        "status": "done",
                        "timestamp": _time_mod.time()
                    }
                    _logger.warning(f"[Polling] {step.id} 轮询超时")

                import threading
                threading.Thread(target=polling_task, daemon=True).start()
                result = StepResult(step.id, StepStatus.SUCCESS,
                                   data={"status": "polling", "step_id": step.id})
                plan.add_result(result)
                step_records = [self._build_step_record(r) for r in plan.results]
                self._save_state(plan_id, original_plan_steps, step_records, False, True, created_at)
                continue

            try:
                step_context = {
                    "radar_state": radar_state,
                    "plan_results": plan.results,
                    "params": params,
                }
                step_result = await step.execute(step_context, self.skill_executor)

                if step_result["success"]:
                    result = StepResult(step.id, StepStatus.SUCCESS, data=step_result.get("data"))
                    logger.info(f"[StepExecutor] 步骤 {step.id} 成功")
                    if self.stream_emitter:
                        await self.stream_emitter.emit_step_complete(step.id, step_result.get("data", {}))
                else:
                    result = StepResult(step.id, StepStatus.FAILED, error=step_result.get("error"))
                    logger.warning(f"[StepExecutor] 步骤 {step.id} 失败: {step_result.get('error')}")
                    plan.add_result(result)
                    step_records = [self._build_step_record(r) for r in plan.results]
                    self._save_state(plan_id, original_plan_steps, step_records, False, False, created_at)
                    if self.stream_emitter:
                        await self.stream_emitter.emit_step_failed(step.id, step_result.get("error", ""))
                    break  # 失败中断

            except Exception as e:
                result = StepResult(step.id, StepStatus.FAILED, error=str(e))
                logger.error(f"[StepExecutor] 步骤 {step.id} 异常: {e}")
                plan.add_result(result)
                step_records = [self._build_step_record(r) for r in plan.results]
                self._save_state(plan_id, original_plan_steps, step_records, False, False, created_at)
                break

            plan.add_result(result)

            # 每步执行后持久化状态
            step_records = [self._build_step_record(r) for r in plan.results]
            self._save_state(plan_id, original_plan_steps, step_records, plan.is_complete(), True, created_at)

        # 执行完成
        if plan.is_complete():
            step_records = [self._build_step_record(r) for r in plan.results]
            self._save_state(plan_id, original_plan_steps, step_records, True, False, created_at)
            logger.info(f"[StepExecutor] 计划执行完成: plan_id={plan_id}")

        # 发射计划完成事件
        if self.stream_emitter:
            await self.stream_emitter.emit_plan_complete(plan.summary())

        return plan
