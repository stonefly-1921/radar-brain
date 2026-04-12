# -*- coding: utf-8 -*-
"""
Plan Parser - 将用户意图拆解成执行计划（调用 LLM）
"""
import json
import logging
import os
import importlib.util

import yaml

from step_registry import STEP_REGISTRY, register_all_steps

# 确保步骤已注册（可能在 orchestrator 之前被导入）
if not STEP_REGISTRY:
    register_all_steps()

def _load_skill_descriptions() -> dict[str, str]:
    """直接从skill.py加载tool description，绕过step_registry的短描述"""
    skill_path = os.path.join(os.path.dirname(__file__), "skills", "radar_command", "skill.py")
    try:
        spec = importlib.util.spec_from_file_location("skill_module", skill_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # skill.py的TOOLS列表里有description字段
        tools = getattr(module, "TOOLS", [])
        return {t["function"]["name"]: t["function"]["description"] for t in tools}
    except Exception:
        return {}

_SKILL_DESCRIPTIONS = _load_skill_descriptions()

logger = logging.getLogger("uvicorn")

# 配置文件路径
_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "plan_config.yaml")


class PlanParser:
    def __init__(self):
        self.client = None
        self.system_prompt = self._build_system_prompt()

    def _build_system_prompt(self) -> str:
        """从 plan_config.yaml 加载 system_prompt_template，{step_list} 占位符用 STEP_REGISTRY 替换"""
        try:
            with open(_CONFIG_PATH) as f:
                config = yaml.safe_load(f)
            template = config.get("system_prompt_template", "")
        except Exception as e:
            logger.warning(f"[PlanParser] 加载配置文件失败: {e}")
            template = ""

        # 优先用 skill.py 的详细描述，fallback 到 step_registry 的短描述
        step_docs = []
        for step_id, step in STEP_REGISTRY.items():
            desc = _SKILL_DESCRIPTIONS.get(step_id, step.description)
            step_docs.append(f"- {step_id}: {desc}")
        step_list_text = "\n".join(step_docs)

        if "{step_list}" in template:
            prompt = template.replace("{step_list}", step_list_text)
        else:
            # 回退：如果模板没有占位符，直接拼接
            json_example = '{"plan": [{"step_id": "step_id", "params": {"a": 1}}], "reasoning": "..."}'
            prompt = f"""你是一个雷达指挥助手。用户输入一个指令，你需要将其拆解成有序的执行步骤。

可用步骤：
{step_list_text}

拆解规则：
1. 如果指令涉及TAS跟踪但雷达当前是转动模式，必须先 set_mode_stop 再 set_steer 再 tas_engage
2. set_steer 的方位参数需要从 get_tracks 的结果中提取目标方位
3. tas_engage 需要目标批号，从 get_tracks 结果中获取
4. 识别指令：identify_target 紧跟 tas_engage 之后效果更好

输出格式（JSON，只输出JSON，不要其他文字）：
{json_example}
"""
        return prompt

    def set_client(self, client):
        """注入 LLM client"""
        self.client = client

    def refresh_prompt(self):
        """重新构建 system prompt（当 step registry 变化时调用）"""
        self.system_prompt = self._build_system_prompt()

    def _normalize_plan(self, plan: list[dict], user_message: str) -> list[dict]:
        """修正 plan：1) 规范化step_id（用action覆盖placeholder）2) 确保TAS指令包含完整序列。"""
        if not plan:
            return plan

        # 1. 把 action 字段的值提升为 step_id（做 action→step_id 名称映射）
        ACTION_MAP = {
            "set_mode_stop": "set_mode",
            "tas_disengage_stop": "tas_disengage",
        }
        for s in plan:
            action = s.get("action")
            step_id = s.get("step_id", "")
            resolved = ACTION_MAP.get(action, action)
            if resolved and (not step_id or step_id.startswith("step")):
                s["step_id"] = resolved

        # 2. 确保 TAS 序列完整（统一用 skill.execute() 支持的 action 名称）
        has_tas = any(s.get("step_id") == "tas_engage" for s in plan)
        has_mode_stop = any(s.get("step_id") in ("set_mode_stop", "set_mode") for s in plan)
        if has_tas and not has_mode_stop:
            new_plan = []
            inserted = False
            for step in plan:
                if not inserted and step.get("step_id") == "set_steer":
                    new_plan.append({"step_id": "set_mode"})
                    inserted = True
                new_plan.append(step)
            if not inserted:
                new_plan.insert(0, {"step_id": "set_mode"})
            plan = new_plan
            logger.info(f"[PlanParser] _normalize_plan 补充了 set_mode_stop: {plan}")

        return plan

    async def parse(self, user_message: str, radar_state: dict, chat_history: list[dict]) -> dict | None:
        """
        调用 LLM 将用户意图拆解成执行计划。
        radar_state: 当前雷达状态（用于 LLM 判断是否需要切换模式）
        chat_history: 最近几轮对话（用于 LLM 理解上下文）

        返回 ExecutionPlan 兼容的 dict 或 None（如果无法解析）
        """
        if self.client is None:
            logger.warning("[PlanParser] LLM client 未注入")
            return None

        context = f"""当前雷达状态：
{json.dumps(radar_state, indent=2, ensure_ascii=False)}

用户指令：{user_message}

请拆解成执行步骤（JSON格式）："""

        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": context},
        ]

        try:
            response = self.client.chat(messages, tools=None)
            content = response.get("content", "")

            # 提取 JSON
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            if json_start < 0 or json_end <= json_start:
                logger.warning(f"[PlanParser] 无法从响应中提取JSON: {content[:200]}")
                return None

            plan_data = json.loads(content[json_start:json_end])
            plan = plan_data.get("plan", [])

            # 快速校验：每个 step_id 必须在 STEP_REGISTRY 里，不合格则快速失败fallback
            from step_registry import STEP_REGISTRY
            for step in plan:
                sid = step.get("step_id", "")
                aid = step.get("action", "")
                resolved = sid if sid not in ("", None) else aid
                if resolved and resolved not in STEP_REGISTRY:
                    logger.warning(f"[PlanParser] 步骤 '{resolved}' 不在注册表中，快速fallback: {content[:80]}")
                    return None

            plan = self._normalize_plan(plan, user_message)
            plan_data["plan"] = plan

            # 严格校验：如果计划包含 tas_engage 但用户消息没有 TAS 相关关键词，
            # 说明 LLM 误解析（把"识别"当成 TAS 了），拒绝该计划走 fallback
            tas_keywords = ["tas", "TAS", "跟踪", "精跟踪"]
            has_tas = any(step.get("step_id") == "tas_engage" for step in plan)
            has_tas_keyword = any(kw in user_message for kw in tas_keywords)
            if has_tas and not has_tas_keyword:
                logger.warning(f"[PlanParser] LLM误将「{user_message}」解析为TAS流程，拒绝走fallback")
                return None

            reasoning = plan_data.get("reasoning", "")
            input_tokens = response.get("usage", {}).get("input_tokens", 0)
            output_tokens = response.get("usage", {}).get("output_tokens", 0)
            logger.info(f"[PlanParser] 解析成功: {plan} tokens={input_tokens}+{output_tokens}")
            return {
                "plan": plan,
                "reasoning": reasoning,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            }

        except Exception as e:
            logger.error(f"[PlanParser] 解析失败: {e}")
            return None
