# -*- coding: utf-8 -*-
"""
Agent Loop - radar-brain 的核心 Agent 引擎
参照 OpenClaw agent-loop，用 Python 实现
"""
import importlib.util
import json
import os
import re
import sys
import requests
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# =============================================================================
# 路径配置
# =============================================================================

AGENT_DIR = Path(__file__).parent
DOCS_DIR = AGENT_DIR / "docs"
MEMORIES_DIR = AGENT_DIR / "memories"
SKILLS_DIR = AGENT_DIR / "skills"
CONFIG_PATH = AGENT_DIR / "config.json"

sys.path.insert(0, str(AGENT_DIR))


# =============================================================================
# 工具结果
# =============================================================================

@dataclass
class ToolCall:
    name: str
    params: dict


@dataclass
class AssistantMessage:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)


# =============================================================================
# Anthropic 兼容 API 调用
# =============================================================================

class AnthropicClient:
    """调用 MiniMax /anthropic 端点（OpenClaw 同款），自动过滤 thinking block"""

    def __init__(self, api_key: str, base_url: str, model: str, provider: str = "minimax"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.provider = provider  # "minimax" 或 "ollama"

    def _do(self, messages: list, tools: list | None = None, max_tokens: int = 4096) -> dict:
        """
        发送请求：MiniMax 走 Anthropic 格式，Ollama 走 OpenAI chat 格式。
        """
        import time
        import logging
        logger = logging.getLogger("uvicorn")

        if self.provider == "ollama":
            # Ollama 用 OpenAI /api/chat 格式
            headers = {
                "Content-Type": "application/json",
            }
            body = {
                "model": self.model,
                "messages": messages,
                "stream": False,
            }
            if max_tokens:
                body["options"] = {"num_predict": max_tokens}
            # Ollama 不支持 tools，调用时跳过
            url = f"{self.base_url}/api/chat"
        else:
            # MiniMax / Anthropic 格式
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01",
                "User-Agent": "Mozilla/5.0 (compatible; radar-brain/1.0)",
                "Connection": "keep-alive",
                "Accept-Encoding": "gzip, deflate",
            }
            body = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": messages,
            }
            if tools:
                body["tools"] = tools
            url = f"{self.base_url}/messages"

        for attempt in range(3):
            try:
                resp = requests.post(
                    url,
                    headers=headers,
                    json=body,
                    timeout=120 if self.provider == "ollama" else 60,
                )
                if self.provider == "minimax" and resp.status_code == 520:
                    logger.warning(f"[LLM] 520 错误，第{attempt+1}次重试...")
                    time.sleep(2 ** attempt)
                    continue
                resp.raise_for_status()
                raw = resp.json()

                # Ollama 响应格式标准化为 Anthropic 格式
                if self.provider == "ollama":
                    msg_content = raw.get("message", {}).get("content", "")
                    return {
                        "content": [{"type": "text", "text": msg_content}],
                        "usage": raw.get("done_reason", ""),
                    }
                return raw
            except Exception as e:
                if attempt == 2:
                    raise
                logger.warning(f"[LLM] 请求异常 {e}，第{attempt+1}次重试...")
                time.sleep(2 ** attempt)
        raise RuntimeError("LLM 请求全部失败")

    def chat(self, messages: list, tools: list | None = None) -> dict:
        """
        返回 {
            "content": str,          # 纯文本（thinking 已过滤）
            "thinking_blocks": list, # 保留 thinking 供调试
            "stop_reason": str,
            "tool_calls": list,      # [{name, arguments}]
        }
        """
        try:
            import logging as _log
            _logger = _log.getLogger("uvicorn")
            raw = self._do(messages, tools)
        except Exception as e:
            _logger.warning(f"[LLM] _do 失败fallback: {e}")
            return {"content": "", "thinking_blocks": [], "stop_reason": "error", "tool_calls": []}

        # 分离 thinking 和 text
        thinking_blocks = []
        text_parts = []
        for block in raw.get("content", []):
            if block.get("type") == "thinking":
                thinking_blocks.append(block.get("thinking", ""))
            elif block.get("type") == "text":
                text_parts.append(block.get("text", ""))

        # 提取 tool_calls（Anthropic 格式）
        tool_calls = []
        usage = raw.get("usage", {})

        # Anthropic 的 tool_use 在 content 里
        for block in raw.get("content", []):
            if block.get("type") == "tool_use":
                tool_calls.append({
                    "name": block.get("name"),
                    "arguments": block.get("input", {}),
                })

        return {
            "content": "".join(text_parts),
            "thinking_blocks": thinking_blocks,
            "stop_reason": raw.get("stop_reason"),
            "tool_calls": tool_calls,
            "usage": usage,
        }


# =============================================================================
# Agent Loop 核心
# =============================================================================

class AgentLoop:

    def __init__(self, config_path: Path = CONFIG_PATH):
        self.config = self._load_config(config_path)
        self.client = self._build_client()
        self.skills: dict[str, Any] = {}
        self.docs: dict[str, str] = {}
        self._orchestrator = None  # lazy init
        self._preprocess_handlers: list = []  # [(compiled_pattern, handler_fn), ...]
        self._load_docs()

    # -------------------------------------------------------------------------
    # 初始化
    # -------------------------------------------------------------------------

    def _load_config(self, path: Path) -> dict:
        with open(path) as f:
            return json.load(f)

    # -------------------------------------------------------------------------
    # Preprocess handlers（从 SKILL.md 加载，业务逻辑不写在公共层）
    # -------------------------------------------------------------------------

    def _register_preprocess_handlers(self):
        """从 SKILL.md 加载预处理规则，注册到 handler 列表"""
        import re, json as _json

        def _power_on_off(agent, msg, _match):
            # 含"识别"（且不含"结果"/"怎么样"等查询词）+ "开机"：-> 执行 4 步：开机 -> spin -> 等起批 -> 识别
            # "上报" "跟踪" "发现目标" 单独出现时只做批号上报/跟踪，由 monitor 处理，不触发 bg_identify
            # "识别" 意图：含"识别"但不含"未识别"、"识别结果怎么样"等查询模式
            has_identify_intent = ('识别' in msg
                and '未识别' not in msg
                and not any(k in msg for k in ['识别结果怎么样', '识别情况', '已识别', '未识别']))

            if has_identify_intent and '开机' in msg:
                # 步骤1：开机
                r1 = agent.execute_tool('power_on', {})
                if not r1.get('success'):
                    return f"[FAIL] 开机失败：{r1.get('error', '未知原因')}"
                parts = [r1.get('output', '雷达已开机')]

                # 步骤2：全方位搜索
                if any(k in msg for k in ['全方位', '转动', '警戒', '搜索']):
                    r2 = agent.execute_tool('set_mode', {'mode': 'spin'})
                    if r2.get('success'):
                        parts.append(r2.get('output', ''))

                # 步骤3+4：后台线程负责等目标起批，再识别（全异步，不阻塞主线程）
                import threading, uuid, time as _time_mod, json as _json2
                task_id = str(uuid.uuid4())[:8]

                # 提前提取特定目标 ID
                target_id_pat = re.compile(r'([0-9]+)号目标|批号([0-9]+)')
                m = target_id_pat.search(msg)
                specific_target_id = str(int(m.group(1) or m.group(2))) if m else None

                from step_executor import ASYNC_TASKS

                def bg_identify():
                    # 步骤3：等待目标起批（轮询，最长30秒）
                    targets_found = []
                    for _ in range(30):  # 每秒查一次
                        _time_mod.sleep(1)
                        tracks_r = self.execute_tool('get_tracks', {})
                        if tracks_r.get('success'):
                            try:
                                tracks_data = _json2.loads(tracks_r.get('output', '[]'))
                                if isinstance(tracks_data, dict):
                                    targets_found = tracks_data.get('targets', [])
                                elif isinstance(tracks_data, list):
                                    targets_found = tracks_data
                            except Exception:
                                pass
                        if targets_found:
                            break

                    if not targets_found:
                        ASYNC_TASKS[task_id] = {
                            'task_id': task_id,
                            'step_id': 'identify_batch',
                            'result': {'success': True, 'identified': [], 'count': 0, 'timeout': False, 'message': '30秒内未检测到目标，识别任务取消'},
                            'status': 'done',
                            'timestamp': _time_mod.time()
                        }
                        return

                    # 过滤特定目标
                    if specific_target_id:
                        targets_found = [t for t in targets_found if str(t.get('id')) == specific_target_id]
                        if not targets_found:
                            ASYNC_TASKS[task_id] = {
                                'task_id': task_id,
                                'step_id': 'identify_batch',
                                'result': {'success': True, 'identified': [], 'count': 0, 'timeout': False, 'message': f'未找到 #{specific_target_id} 号目标，识别任务取消'},
                                'status': 'done',
                                'timestamp': _time_mod.time()
                            }
                            return

                    # 等待天线扫过目标（spin 模式 6RPM，大约10秒扫一圈）
                    _time_mod.sleep(10)

                    # 步骤4：对所有目标发起识别
                    identified_ids = []
                    for t in targets_found:
                        tid = t.get('id')
                        if tid:
                            ir = self.execute_tool('identify_target', {'target_id': tid})
                            if ir.get('success'):
                                identified_ids.append(str(tid))

                    # 轮询识别结果，每5秒查一次，最多等40秒
                    deadline = _time_mod.time() + 40
                    identified_results = []
                    timed_out_ids = list(identified_ids)
                    while _time_mod.time() < deadline:
                        _time_mod.sleep(5)
                        final_tracks = self.execute_tool('get_tracks', {})
                        final_targets = []
                        if final_tracks.get('success'):
                            try:
                                ft_data = _json2.loads(final_tracks.get('output', '[]'))
                                if isinstance(ft_data, dict):
                                    final_targets = ft_data.get('targets', [])
                                elif isinstance(ft_data, list):
                                    final_targets = ft_data
                            except Exception:
                                pass
                        newly_identified = [
                            f"#{t.get('id')}:{t.get('identified_model', '未知')}"
                            for t in final_targets
                            if t.get('identified_model') and t.get('identified_model') != '未知'
                           and str(t.get('id')) in identified_ids
                        ]
                        if newly_identified:
                            identified_results = newly_identified
                            timed_out_ids = [iid for iid in identified_ids if not any(f'#{iid}:' in r for r in identified_results)]
                            break

                    # 整理最终结果
                    all_final_tracks = self.execute_tool('get_tracks', {})
                    final_targets = []
                    if all_final_tracks.get('success'):
                        try:
                            ft_data = _json2.loads(all_final_tracks.get('output', '[]'))
                            if isinstance(ft_data, dict):
                                final_targets = ft_data.get('targets', [])
                            elif isinstance(ft_data, list):
                                final_targets = ft_data
                        except Exception:
                            pass
                    identified_results = [
                        f"#{t.get('id')}:{t.get('identified_model', '未知')}"
                        for t in final_targets
                        if t.get('identified_model') and t.get('identified_model') != '未知'
                       and str(t.get('id')) in identified_ids
                    ]
                    timed_out_ids = [iid for iid in identified_ids if not any(f'#{iid}:' in r for r in identified_results)]
                    is_timeout = len(timed_out_ids) > 0
                    result_payload = {
                        'success': True,
                        'identified': identified_results,
                        'count': len(identified_results),
                        'timeout': is_timeout,
                    }
                    if is_timeout:
                        result_payload['timeout_targets'] = timed_out_ids
                        result_payload['message'] = f"目标 {', '.join(['#'+tid for tid in timed_out_ids])} 识别超时（40秒），已完成识别 {len(identified_results)} 个"
                    ASYNC_TASKS[task_id] = {
                        'task_id': task_id,
                        'step_id': 'identify_batch',
                        'result': result_payload,
                        'status': 'done',
                        'timestamp': _time_mod.time()
                    }

                threading.Thread(target=bg_identify, daemon=True).start()
                parts.append("已启动全方位搜索，正在检测目标。检测到目标后将自动发起识别，结果稍后自动回报。")
                clean_parts = [p.rstrip('。').strip() for p in parts]
                return {'reply': '。'.join(clean_parts), 'async_task_id': task_id}

            # 简单开关机逻辑
            if any(k in msg for k in ['开机搜索', '开机 搜索', '开机，全方位', '开机并搜索']):
                r1 = agent.execute_tool('power_on', {})
                if not r1.get('success'):
                    return f"[FAIL] 开机失败：{r1.get('error', '未知原因')}"
                r2 = agent.execute_tool('set_mode', {'mode': 'spin'})
                if r2.get('success'):
                    return f"雷达已开机，检测流程已启动。\n{r2.get('output', '')}"
                return f"雷达已开机，检测流程已启动。（模式切换失败：{r2.get('error', '')}）"
            if '关机' in msg and any(k in msg for k in ['关机', '关雷达', '关闭']):
                r = agent.execute_tool('power_off', {})
                if r.get('success'):
                    return r.get('output', '雷达已关机。')
                return f"[FAIL] 关机失败：{r.get('error', '未知原因')}"
            if '开机' in msg and any(k in msg for k in ['开机', '开雷达', '启动']):
                r = agent.execute_tool('power_on', {})
                if r.get('success'):
                    if any(k in msg for k in ['转动', '全方位', '警戒', '搜索']):
                        r2 = agent.execute_tool('set_mode', {'mode': 'spin'})
                        if r2.get('success'):
                            return f"{r.get('output', '雷达已开机。')}\n{r2.get('output', '')}"
                    return r.get('output', '雷达已开机。')
                return f"[FAIL] 开机失败：{r.get('error', '未知原因')}"
            return None



        # === Handler: 模式指令（转动/停转/全方位警戒/全方位搜索）===
        def _mode_command(agent, msg, _match):
            # 含复杂意图词 -> 交给 orchestrator，不在这里处理
            complex_keys = ['识别', '上报', '发现目标', '目标列表', '哪些目标', '有几个',
                            '跟踪了多少', '跟踪了哪些', '当前跟踪', '跟踪目标', '起批目标']
            if any(k in msg for k in complex_keys):
                return None
            if any(k in msg for k in ['全方位警戒', '全方位搜索']):
                r = agent.execute_tool('set_mode', {'mode': 'spin'})
                if r.get('success'):
                    return r.get('output', '雷达工作模式已切换为转动（全方位搜索）。')
                return f"[FAIL] {r.get('error', '切换失败')}"
            if any(k in msg for k in ['停转模式', '停转', '重点区域', '固定方位']):
                r = agent.execute_tool('set_mode', {'mode': 'stop'})
                if not r.get('success'):
                    return f"[FAIL] {r.get('error', '切换失败')}"
                parts = [r.get('output', '雷达已切换为停转模式')]
                # 用filter_targets（无参数）获取所有已检测目标方位
                filter_r = agent.execute_tool('filter_targets', {})
                if filter_r.get('success'):
                    import re
                    out = filter_r.get('output', '')
                    # 解析 "#X 方位Y.Y°" 格式
                    matches = re.findall(r'#(\d+)\s+方位([-\d.]+)°', out)
                    if matches:
                        targets_info = [(int(m[0]), abs(float(m[1]))) for m in matches]
                        best_id, _ = min(targets_info, key=lambda x: x[1])
                        best_az = next(float(m[1]) for m in matches if int(m[0]) == best_id)
                        az = round(best_az, 1)
                        steer_r = agent.execute_tool('set_steer', {'azimuth': az, 'elevation': 0})
                        if steer_r.get('success'):
                            parts.append(f"天线已自动对准方位{az}°（#{best_id}）")
                return '。'.join(parts)
            if any(k in msg for k in ['转动模式', '转起来']):
                r = agent.execute_tool('set_mode', {'mode': 'spin'})
                if r.get('success'):
                    return r.get('output', '雷达已切换为转动模式。')
                return f"[FAIL] {r.get('error', '切换失败')}"
            return None

        mode_pat = re.compile(r'全方位警戒|全方位搜索|停转模式|停转|重点区域|固定方位|转动模式|转起来', re.I)
        self._preprocess_handlers.append((mode_pat, _mode_command))

        # === Handler: 北偏东/北偏西/南偏东/南偏西 -> filter_targets azimuth ===
        def _azimuth_compass(agent, msg, match):
            # 北偏东/北偏西/南偏东/南偏西 -> 计算azimuth_lo, azimuth_hi
            compass_map = {
                '北偏东': lambda v: (0.0, float(v)),
                '北偏西': lambda v: (360.0 - float(v), 360.0),
                '南偏东': lambda v: (180.0, 180.0 + float(v)),
                '南偏西': lambda v: (180.0 - float(v), 180.0),
            }
            # 从regex match提取：group(1)=方向(东/南/西/北), group(2)=数值
            direction_map = {'东': '北偏东', '南': '南偏东', '西': '西偏南', '北': '北偏西'}
            dir_char = match.group(1)  # 东/南/西/北
            val = float(match.group(2))  # 数值
            for compass, fn in compass_map.items():
                if compass in msg and compass[0] == ('北' if dir_char in '东北' else '南' if dir_char in '南北' else '北'):
                    az_lo, az_hi = fn(val)
                    r = agent.execute_tool("filter_targets", {"azimuth_lo": az_lo, "azimuth_hi": az_hi})
                    if r.get("success"):
                        try:
                            out = _json.loads(r["output"])
                            return out if isinstance(out, str) else str(out)
                        except:
                            return str(r.get("output", ""))
                    return None
            return None

        compass_pat = re.compile(r'北偏([东南西北])\s*(\d+(?:\.\d+)?)\s*度\s*以[内外]', re.I)
        self._preprocess_handlers.append((compass_pat, _azimuth_compass))

        # === Handler: 组合条件（高度+距离）===
        def _combo_height_distance(agent, msg, _match):
            segments = list(re.finditer(r'(\d+(?:\.\d+)?)\s*公里\s*以[上下内外]', msg))
            if len(segments) < 2:
                return None
            params = {}
            seg_positions = [(m.start(), m.group()) for m in re.finditer(r'(\d+(?:\.\d+)?)\s*公里\s*以[上下内外]', msg)]
            for pos, seg in seg_positions:
                val = float(seg.split('公里')[0])
                before5 = msg[max(0, pos-5):pos].lower()
                before10 = msg[max(0, pos-10):pos].lower()
                is_alt = any(w in before5 for w in ['高度','高空','altitude']) or any(w in before10 for w in ['高度','高空'])
                is_dist = any(w in before5 for w in ['距离','半径']) or any(w in before10 for w in ['距离','半径'])
                d_m = re.search(r'以([上下内外])', seg)
                if not d_m:
                    continue
                d = d_m.group(1)
                if d == '上':
                    params['min_altitude_km'] = val if is_alt else params.get('min_altitude_km', val)
                elif d == '内':
                    if is_dist: params['max_distance_km'] = val
                    elif is_alt: params['max_altitude_km'] = val
                elif d in ('下', '外'):
                    if is_alt: params['max_altitude_km'] = val
                    elif is_dist: params['max_distance_km'] = val
            if not params:
                return None
            r = agent.execute_tool("filter_targets", params)
            if r.get("success"):
                try:
                    out = _json.loads(r["output"])
                    return out if isinstance(out, str) else str(out)
                except:
                    return str(r.get("output", ""))
            return None

        combo_pat = re.compile(r'\d+\s*公里\s*以[上下内外].*?\d+\s*公里\s*以[内外]', re.I)
        self._preprocess_handlers.append((combo_pat, _combo_height_distance))

# === Handler: 第X象限有哪些目标 ===
        quadrant_names = {'一': '第一象限', '二': '第二象限', '三': '第三象限', '四': '第四象限'}
        quadrant_map = {'一': 1, '二': 2, '三': 3, '四': 4}

        def _query_quadrant(agent, msg, _match):
            # 匹配："第X象限有哪些目标"（问句）
            # 不匹配："进入第一象限持续关注"（这是监控意图，走 _monitor_quadrant）
            if not any(w in msg for w in ['有哪些目标', '有什么目标', '目标列表', '目标有哪些']):
                return None
            for cn, q in quadrant_map.items():
                if f'第{cn}象限' in msg:
                    r = agent.execute_tool("filter_targets", {"quadrant": q})
                    if not r.get("success"):
                        return f"[FAIL] 目标筛选失败：{r.get('error', '未知原因')}"
                    out = r.get("output", "")
                    if not out:
                        return f"[FAIL] 目标筛选失败：无返回内容"
                    # out 是纯文本，直接返回给用户
                    return f"[OK] {out}"
            return None

        query_quadrant_pat = re.compile(r'第[一二三四]象限', re.I)
        self._preprocess_handlers.append((query_quadrant_pat, _query_quadrant))

# === Handler: 重点关注象限监控 ===
        def _monitor_quadrant(agent, msg, _match):
            for cn, q in quadrant_map.items():
                if f'第{cn}象限' in msg and any(w in msg for w in ['重点关注', '持续关注', '监控', '盯着']):
                    r = agent.execute_tool("filter_targets", {"quadrant": q, "tracked": True})
                    if not r.get("success"):
                        return None
                    out = r.get("output", "")
                    cn_display = quadrant_names[cn]
                    if "没有符合条件" in out:
                        return f"[OK] 已进入{cn_display}持续关注状态。当前暂无起批目标，雷达将持续监控该方向，目标起批后立即通报。"
                    elif '#' in out:
                        lines_out = out.strip().split('\n')
                        targets = [l for l in lines_out if l.strip().startswith('#')]
                        if targets:
                            return f"[OK] 已进入{cn_display}持续关注状态。当前该方向有起批目标：\n" + "\n".join(targets) + "\n雷达将持续监控，有变化立即通报。"
                    return f"[OK] 已进入{cn_display}持续关注状态。雷达将持续监控该方向，目标起批后立即通报。"
            return None

        monitor_pat = re.compile(r'第[一二三四]象限', re.I)
        self._preprocess_handlers.append((monitor_pat, _monitor_quadrant))

        # === Handler: 方位定方位监视 ===
        # 拦截 "在方位X度进行定方位监视" / "方位X度定方位监视" / "指向方位X度"
        # 直接执行：切换停转 + 设置方位，不走 LLM
        def _fixed_azimuth_surveillance(agent, msg, _match):
            azimuth_kw = any(k in msg for k in ['方位', '度定方位', '度进行', '度监视', '度警戒'])
            if not azimuth_kw:
                return None
            deg_m = re.search(r'(\d+(?:\.\d+)?)\s*度', msg)
            if not deg_m:
                return None
            az = float(deg_m.group(1))
            if az < 0 or az > 360:
                return None
            # Get current mode
            state_r = agent.execute_tool('get_radar_status', {})
            if not state_r.get('success'):
                return None
            state = state_r.get('data', {})
            current_mode = state.get('mode', 'unknown')
            results = []
            # Switch to stop if needed
            if current_mode != 'stop':
                mode_r = agent.execute_tool('set_mode', {'mode': 'stop'})
                if mode_r.get('success'):
                    results.append('[OK] 雷达工作模式已切换为停转模式。')
            # Set steer
            steer_r = agent.execute_tool('set_steer', {'azimuth': az, 'elevation': 0})
            if steer_r.get('success'):
                results.append(f'[OK] 天线法线已指向方位{az}°，进入定方位监视状态。')
            else:
                results.append(f'[FAIL] 天线指向失败：{steer_r.get("error", "未知原因")}。')
            return ' '.join(results) if results else None

        azimuth_pat = re.compile(r'在方位(\d+(?:\.\d+)?)度|方位(\d+(?:\.\d+)?)度(?!象限)')  
        self._preprocess_handlers.append((azimuth_pat, _fixed_azimuth_surveillance))

        # === Handler: 目标数量查询 ===
        def _query_target_count(agent, msg, _match):
            r = agent.execute_tool('get_tracks', {})
            if not r.get('success'):
                return None
            _data = r.get('data')
            targets = []
            if isinstance(_data, dict):
                tracks = _data.get('tracks', [])
                if isinstance(tracks, list):
                    targets = tracks
            elif isinstance(_data, list):
                targets = _data
            count = len(targets)
            if count == 0:
                return "当前无起批目标，天线正在旋转探测中，请稍候。"
            types = {}
            for t in targets:
                m = t.get('identified_model') or t.get('model', '未知')
                types[m] = types.get(m, 0) + 1
            type_str = '、'.join([f"{m}({n}个)" for m, n in types.items()])
            return f"当前跟踪 {count} 个目标，类型分布：{type_str}。"

        count_pat = re.compile(r'跟踪了多少|当前跟踪了几个|当前跟踪多少|跟踪目标数|起批目标|掌握多少|目标多少', re.I)
        self._preprocess_handlers.append((count_pat, _query_target_count))

        # === Handler: 数据率调整 ===
        def _data_rate_cmd(agent, msg, _match):
            if not any(k in msg for k in ['数据率', 'Hz', '赫兹']):
                return None
            import re
            rate_match = re.search(r'(\d+)\s*[Hh]z', msg)
            if not rate_match:
                return None
            rate = int(rate_match.group(1))
            batch_map = {'批号一': '1', '批号二': '2', '批号三': '3', '批号四': '4', '批号五': '5'}
            target_id = None
            for kw, bid in batch_map.items():
                if kw in msg:
                    target_id = bid
                    break
            # 也支持 "1号"、"2号" 等直接数字格式
            if not target_id:
                id_match = re.search(r'([1-5])号', msg)
                if id_match:
                    target_id = id_match.group(1)
            if not target_id:
                return f"请指定要调整数据率的目标批号（1-5号）。"
            r = agent.execute_tool('tas_set_data_rate', {'target_id': int(target_id), 'data_rate': rate})
            if r.get('success'):
                return f"{target_id}号目标数据率已调整为{rate}Hz。"
            return f"数据率调整失败：{r.get('error', '未知原因')}"

        rate_pat = re.compile(r'\d+\s*Hz|\d+\s*赫兹|数据率', re.I)
        self._preprocess_handlers.append((rate_pat, _data_rate_cmd))

        # === Handler: 目标识别 ===
        def _identify_cmd(agent, msg, _match):
            ident_keys = ['识别', '目标识别', '打识别']
            if not any(k in msg for k in ident_keys):
                return None

            # 如果是询问当前识别结果（不含"对"、不含"发起"），直接返回已有结果
            if any(k in msg for k in ['结果', '怎么样', '状态', '情况']):
                tracks_r = agent.execute_tool('get_tracks', {})
                if not tracks_r.get('success'):
                    return None
                tracks = []
                _data = tracks_r.get('data')
                if isinstance(_data, dict):
                    tracks = _data.get('tracks', [])
                elif isinstance(_data, list):
                    tracks = _data
                if not tracks:
                    return "当前无跟踪目标。"
                identified_results = [
                    f"#{t.get('id')}（{t.get('identified_model', '未识别')}）"
                    for t in tracks
                    if t.get('id') and t.get('identified_model')
                ]
                if identified_results:
                    return "当前识别结果：" + '、'.join(identified_results)
                else:
                    return "当前所有目标均未完成识别。"

            # 用正则从消息中提取目标ID
            target_id_pat = re.compile(r'([0-9]+)号目标|批号([0-9]+)')
            m = target_id_pat.search(msg)
            specific_target_ids = []
            if m:
                extracted = m.group(1) or m.group(2)
                specific_target_ids = [extracted]

            # 如果是"识别所有目标"（没有指定具体目标），识别所有未识别目标
            identify_all = (not specific_target_ids) and any(k in msg for k in ['所有目标', '全部目标', '全部'])
            skip_identified = not any(k in msg for k in ['重新识别', '重新查', '再次识别'])
            tracks_r = agent.execute_tool('get_tracks', {})
            if not tracks_r.get('success'):
                return None
            tracks = []
            _data = tracks_r.get('data')
            if isinstance(_data, dict):
                tracks = _data.get('tracks', [])
            elif isinstance(_data, list):
                tracks = _data
            if not tracks:
                return "当前无跟踪目标，无法执行识别。"

            # 只对没有识别结果的目标发起识别
            newly_identified = []
            already_identified = []
            for t in tracks:
                tid = str(t.get('id'))
                # 过滤指定目标
                if specific_target_ids and tid not in specific_target_ids and not identify_all:
                    continue
                ident_model = t.get('identified_model', '')
                if ident_model and ident_model != '未知':
                    already_identified.append(f"#{tid}（{ident_model}）")
                    if skip_identified:
                        continue
                ir = agent.execute_tool('identify_target', {'target_id': int(tid)})
                if ir.get('success'):
                    newly_identified.append(f"#{tid}")

            msgs = []
            if newly_identified:
                msgs.append(f"已对 {len(newly_identified)} 个目标（{', '.join(newly_identified)}）发起识别，正在识别中，结果稍后自动回报。")
            if already_identified:
                msgs.append(f"{len(already_identified)} 个目标已有识别结果：" + '、'.join(already_identified))
            if msgs:
                return ' '.join(msgs)
            return None

        ident_pat = re.compile(r'识别|目标识别|打识别', re.I)
        self._preprocess_handlers.append((ident_pat, _identify_cmd))

        # === Handler: 按批号查方位 ===
        def _query_target_azimuth(agent, msg, _match):
            # 匹配 "批号一/二/三...方位" 或 "批号X在哪个方位"
            m = re.search(r'批号([一二三四五]|[1-5])\s*(?:方位|在哪个方位|哪个方位)', msg)
            if not m:
                return None
            batch_map = {'一': '1', '二': '2', '三': '3', '四': '4', '五': '5',
                         '1': '1', '2': '2', '3': '3', '4': '4', '5': '5'}
            bid = batch_map.get(m.group(1))
            if not bid:
                return None
            r = agent.execute_tool('get_tracks', {})
            if not r.get('success'):
                return None
            _data = r.get('data', {})
            tracks = _data.get('tracks', []) if isinstance(_data, dict) else []
            target = next((t for t in tracks if str(t.get('id')) == bid), None)
            if not target:
                return f"查无此目标，批号{bid}尚未起批或已消批。"
            az = round(target.get('azimuth_deg', 0), 1)
            dist = round(target.get('range_km', 0), 1)
            return f"批号{bid}方位{az}°，距离{dist}km。"

        az_batch_pat = re.compile(r'批号[一二三四五1-5]\s*(?:方位|在哪个方位|哪个方位)', re.I)
        self._preprocess_handlers.append((az_batch_pat, _query_target_azimuth))

        # === Handler: 目标类型查询 ===
        def _query_types(agent, msg, _match):
            type_keys = ['哪些类型', '目标类型', '有什么类型', '类型分布', '机型', '哪些目标']
            if not any(k in msg for k in type_keys):
                return None
            r = agent.execute_tool('get_tracks', {})
            if not r.get('success'):
                return None
            tracks = []
            _data = r.get('data')
            if isinstance(_data, dict):
                tracks = _data.get('tracks', [])
            elif isinstance(_data, list):
                tracks = _data
            if not tracks:
                return "当前无跟踪目标。"
            types = {}
            for t in tracks:
                m = t.get('identified_model') or t.get('model', '未知')
                types[m] = types.get(m, 0) + 1
            if types:
                type_str = '、'.join([f"{m}({n}个)" for m, n in types.items()])
                return f"当前跟踪目标类型：{type_str}。"
            return "当前目标均未完成识别。"

        type_pat = re.compile(r'哪些类型|目标类型|有什么类型|类型分布|机型', re.I)
        self._preprocess_handlers.append((type_pat, _query_types))

        # === Handler: 跟踪目标及数据率 ===
        def _tracked_targets_and_rate(agent, msg, _match):
            if not any(k in msg for k in ['跟踪目标', '数据率', '跟踪了哪些', '当前跟踪']):
                return None
            r = agent.execute_tool('get_tracks', {})
            if not r.get('success'):
                return None
            tracks = []
            _data = r.get('data')
            if isinstance(_data, dict):
                tracks = _data.get('tracks', [])
            elif isinstance(_data, list):
                tracks = _data
            if not tracks:
                return "当前无任何跟踪目标。"
            lines = ["当前跟踪目标列表："]
            for t in tracks:
                tid = t.get('id', '?')
                az = round(t.get('azimuth_deg', 0), 1)
                rng = round(t.get('range_km', 0), 1)
                model = t.get('model', '未知')
                identified = t.get('identified_model', '')
                tas = t.get('tas_mode', False)
                rate = t.get('data_rate')
                mode_str = f"TAS({rate}Hz)" if tas else "TWS"
                ident_str = f" / 已识别:{identified}" if identified else ""
                lines.append(f"  批号{tid} | 方位{az}° | 距离{rng}km | {model}{ident_str} | {mode_str}")
            return '\n'.join(lines)

        track_rate_pat = re.compile(r'跟踪目标.*数据率|数据率.*跟踪目标|跟踪了哪些|每个目标的数据率', re.I)
        self._preprocess_handlers.append((track_rate_pat, _tracked_targets_and_rate))

    def _try_preprocess(self, user_message: str, session_id: str) -> str | None:
        """尝试用 SKILL.md 注册的预处理规则处理消息。返回处理结果或 None。"""
        import re
        for pattern, handler_fn in self._preprocess_handlers:
            if isinstance(pattern, str):
                if pattern in user_message:
                    result = handler_fn(self, user_message, None)
                    if result is not None:
                        self.append_message(session_id, "user", user_message)
                        self.append_message(session_id, "assistant", result)
                        return result
            else:
                m = pattern.search(user_message)
                if m:
                    result = handler_fn(self, user_message, m)
                    if result is not None:
                        self.append_message(session_id, "user", user_message)
                        self.append_message(session_id, "assistant", result)
                        return result
        return None

    def _build_client(self) -> AnthropicClient:
        provider = self.config.get("model_provider", "minimax")
        if provider == "ollama":
            # Ollama 用 OpenAI 兼容格式，走 requests 直调
            cfg = self.config["ollama"]
            return AnthropicClient(
                api_key="ollama",
                base_url=cfg["base_url"],
                model=cfg["model"],
                provider="ollama",
            )
        else:
            cfg = self.config["minimax"]
            return AnthropicClient(
                api_key=cfg["api_key"],
                base_url=cfg["base_url"],
                model=cfg["model"],
                provider="minimax",
            )

    def _load_docs(self):
        for md_file in DOCS_DIR.glob("*.md"):
            name = md_file.stem.upper()
            with open(md_file, encoding="utf-8") as f:
                self.docs[name] = f.read()

    # -------------------------------------------------------------------------
    # Skill 加载
    # -------------------------------------------------------------------------

    def load_skill(self, name: str):
        skill_path = SKILLS_DIR / name / "skill.py"
        if not skill_path.exists():
            raise FileNotFoundError(f"Skill not found: {skill_path}")

        spec = importlib.util.spec_from_file_location(f"skill_{name}", skill_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[f"skill_{name}"] = module
        spec.loader.exec_module(module)

        for attr_name in dir(module):
            obj = getattr(module, attr_name)
            if isinstance(obj, type) and attr_name.endswith("Skill"):
                self.skills[name] = obj()
                # 加载 SKILL.md（逻辑描述层）注入 docs
                skill_md_path = SKILLS_DIR / name / "SKILL.md"
                if skill_md_path.exists():
                    with open(skill_md_path, encoding="utf-8") as f:
                        self.docs[f"SKILL_{name.upper()}"] = f.read()
                return
        raise ValueError(f"No Skill class found in {skill_path}")

    # -------------------------------------------------------------------------
    # System Prompt 组装
    # -------------------------------------------------------------------------

    def build_system_prompt(self) -> str:
        parts = []
        if "SOUL" in self.docs:
            parts.append(f"<soul>\n{self.docs['SOUL']}\n</soul>")
        if "AGENTS" in self.docs:
            parts.append(f"<agents>\n{self.docs['AGENTS']}\n</agents>")
        if "MEMORY" in self.docs:
            parts.append(f"<memory>\n{self.docs['MEMORY']}\n</memory>")
        if self.skills:
            tools_prompt = self._build_tools_prompt()
            parts.append(f"<tools>\n{tools_prompt}\n</tools>")
        if "SKILL_RADAR_COMMAND" in self.docs:
            parts.append(f"<skill>\n{self.docs['SKILL_RADAR_COMMAND']}\n</skill>")
        return "\n\n".join(parts)

    def _build_tools_prompt(self) -> str:
        lines = []
        for name, skill in self.skills.items():
            for tool in skill.get_tools():
                fn = tool.get("function", {})
                lines.append(f"- {fn['name']}: {fn.get('description', '')}")
        return "\n".join(lines) if lines else "(无可用工具)"

    # -------------------------------------------------------------------------
    # Anthropic 格式工具定义
    # -------------------------------------------------------------------------

    def _tools_to_anthropic(self, tools: list[dict]) -> list[dict]:
        """把 OpenAI Function Calling 格式转为 Anthropic tool_use 格式"""
        result = []
        for tool in tools:
            fn = tool.get("function", {})
            inp = fn.get("parameters", {})
            result.append({
                "name": fn["name"],
                "description": fn.get("description", ""),
                "input_schema": inp,
            })
        return result

    # -------------------------------------------------------------------------
    # 对话历史
    # -------------------------------------------------------------------------

    def _conversation_path(self, session_id: str) -> Path:
        return MEMORIES_DIR / f"session_{session_id}.jsonl"

    def load_conversation(self, session_id: str) -> list[dict]:
        path = self._conversation_path(session_id)
        if not path.exists():
            return []
        messages = []
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    messages.append(json.loads(line))
        return messages

    def append_message(self, session_id: str, role: str, content: str, tool_calls: list = None):
        path = self._conversation_path(session_id)
        entry = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        }
        if tool_calls:
            entry["tool_calls"] = [
                {"Name": tc.name, "params": tc.params} for tc in tool_calls
            ]
        with open(path, "a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # -------------------------------------------------------------------------
    # Action Tag 执行（小模型友好）
    # -------------------------------------------------------------------------

    def _try_action_tag(self, text: str) -> str | None:
        from agent.skills.radar_command.skill import parse_action_tag

        result = parse_action_tag(text)
        if result is None:
            return None
        tool_name, params = result
        exec_result = self.execute_tool(tool_name, params)
        if exec_result["success"]:
            return exec_result["output"]
        else:
            err = exec_result.get("error", "")
            return f"操作失败：{err}"

    # -------------------------------------------------------------------------
    # 工具执行
    # -------------------------------------------------------------------------

    def execute_tool(self, name: str, params: dict) -> dict:
        import logging
        logger = logging.getLogger("uvicorn")
        logger.info(f"[EXEC] tool={name} params={params}")
        # 先查 get_tools() 列表进行 dispatch
        for skill in self.skills.values():
            for tool in skill.get_tools():
                if tool.get("function", {}).get("name") == name:
                    result = skill.execute(name, params, {})
                    logger.info(f"[EXEC] result success={result.success} output={result.output!r}")
                    ret = {
                        "success": result.success,
                        "output": result.output,
                        "error": result.error,
                    }
                    if hasattr(result, 'data') and result.data is not None:
                        ret["data"] = result.data
                    return ret
        # fallback：直接遍历 skills 尝试 execute（兼容 get_tools()=[] 的情况）
        for skill in self.skills.values():
            try:
                result = skill.execute(name, params, {})
                logger.info(f"[EXEC] fallback result success={result.success}")
                ret = {
                    "success": result.success,
                    "output": result.output,
                    "error": result.error,
                }
                if hasattr(result, 'data') and result.data is not None:
                    ret["data"] = result.data
                return ret
            except Exception:
                pass
        logger.warning(f"[EXEC] unknown tool: {name}")
        return {"success": False, "output": "", "error": f"未知工具: {name}"}

    # -------------------------------------------------------------------------
    # 核心：Chat
    # -------------------------------------------------------------------------

    def chat(self, user_message: str, session_id: str = "default") -> str:
        """
        主入口。流程：
        1. 复杂多步指令 -> Orchestrator 处理
        2. 简单指令 -> 现有 LLM + 工具执行流程
        """
        # ------------------------------------------------------------------
        # Orchestrator 拦截（复杂多步指令）
        # ------------------------------------------------------------------
        import logging as _log
        _logger = _log.getLogger("uvicorn")
        
        # 延迟初始化 orchestrator（避免循环导入）
        if self._orchestrator is None:
            try:
                from agent.orchestrator import Orchestrator
                self._orchestrator = Orchestrator(skill_executor=self, llm_client=self.client)
                _logger.info("[AgentLoop] Orchestrator 已初始化")
            except Exception as e:
                _logger.warning(f"[AgentLoop] Orchestrator 初始化失败: {e}")
                self._orchestrator = None

        # 预处理：SKILL.md 注册的业务规则（北偏东/组合条件/象限监控等）
        preprocess_result = self._try_preprocess(user_message, session_id)
        if preprocess_result is not None:
            return preprocess_result
        # 匹配："6公里以上、距离200公里以内的目标"
        if self._orchestrator is not None:
            # 获取当前雷达状态
            radar_state = {}
            try:
                import urllib.request
                req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
                radar_state = json.loads(req.read().decode())
            except Exception:
                pass  # 雷达未启动时使用空状态
            
            import asyncio
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result = loop.run_until_complete(
                    self._orchestrator.receive(user_message, radar_state)
                )
                loop.close()
            except Exception as e:
                _logger.warning(f"[AgentLoop] Orchestrator 执行失败: {e}")
                result = None
            
            if result is not None and result.reply != "[CONTINUE_TO_AGENT_LOOP]":
                _logger.info(f"[AgentLoop] Orchestrator 处理完成: {result.reply[:100]}")
                self.append_message(session_id, "user", user_message)
                self.append_message(session_id, "assistant", result.reply)
                async_task_id = getattr(result, "async_task_id", None)
                if async_task_id:
                    return {"reply": result.reply, "async_task_id": async_task_id}
                return result.reply

            # orchestrator 说交给 agent_loop：直接走 LLM 流程（不再重复跑预处理）
        # ------------------------------------------------------------------
        # 原有 LLM + 工具流程
        # ------------------------------------------------------------------
        messages = self.load_conversation(session_id)
        system_prompt = self.build_system_prompt()

        all_tools = []
        for skill in self.skills.values():
            all_tools.extend(skill.get_tools())
        anthropic_tools = self._tools_to_anthropic(all_tools) if all_tools else None

        max_turns = 10
        for _ in range(max_turns):
            # 把历史消息统一成 Anthropic 格式
            call_messages = []
            if system_prompt:
                call_messages.append({"role": "system", "content": system_prompt})
            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if isinstance(content, str):
                    content = content[:8000]  # 截断防止超限
                    call_messages.append({"role": role, "content": content})
            # 最新用户消息
            call_messages.append({"role": "user", "content": user_message})

            result = self.client.chat(call_messages, anthropic_tools)
            import logging
            logger = logging.getLogger("uvicorn")
            logger.info(f"[LLM] content={str(result.get('content',''))[:100]} tool_calls={len(result.get('tool_calls',[]))}")
            if result.get('tool_calls'):
                for tc in result['tool_calls']:
                    logger.info(f"[LLM]   -> tool={tc['name']} args={tc.get('arguments',{})}")

            # 没有 tool_calls -> 纯文本回复
            if not result["tool_calls"]:
                final_text = result["content"] or ""
                # Action Tag 优先检测（小模型路径）
                action_result = self._try_action_tag(final_text)
                if action_result is not None:
                    final_text = action_result

                # 模型查询：直接读配置文件，不走 skill 避免循环
                if any(k in user_message for k in ["模型", "model", "用的什么", "什么大模型"]):
                    try:
                        import json as _json
                        with open("/root/.openclaw/agents/radar-brain/agent/config.json") as f:
                            cfg = _json.load(f)
                        provider = cfg.get("model_provider", "unknown")
                        pcfg = cfg.get(provider, {})
                        model = pcfg.get("model", cfg.get(provider, "unknown")) if isinstance(pcfg, dict) else pcfg
                        final_text = f"当前使用 {provider}，模型为 {model}。"
                    except Exception as ex:
                        final_text = f"读取配置失败: {ex}"

                # 状态类查询：强制验证（MiniMax 有时不调用工具就瞎猜）
                status_keywords = ["雷达状态", "状态如何", "怎么样了", "雷达怎么样了"]
                if any(kw in user_message for kw in status_keywords):
                    status_result = self.execute_tool("get_radar_status", {})
                    if status_result.get("success"):
                        try:
                            output = json.loads(status_result["output"])
                            final_text = output if isinstance(output, str) else str(output)
                        except:
                            final_text = str(status_result.get("output", ""))

                # 目标列表查询：强制调 get_tracks
                # 注意："第一/二/三/四象限"不要放这里！象限是筛选条件，
                # 应由 LLM 理解为 filter_targets 的 quadrant 参数，这里只管"有哪些目标"类全局查询
                track_keywords = ["跟踪了几批", "有哪些目标", "目标列表", "起批了", "目标类型", "类型的目标", "有哪些类型", "F22", "F35", "J20", "型号", "什么飞机", "民航", "军机", "目标型号"]
                if any(kw in user_message for kw in track_keywords):
                    # 排除带象限词的查询（应由 LLM 调 filter_targets 处理）
                    if any(q in user_message for q in ["第一象限", "第二象限", "第三象限", "第四象限"]):
                        pass  # 交给 LLM
                    else:
                        tracks_result = self.execute_tool("get_tracks", {})
                        if tracks_result.get("success"):
                            # output 字段是纯字符串，直接使用（不用 str() 包裹整个 dict）
                            final_text = tracks_result.get("output", "")

                # 命令类：强制执行工具（MiniMax 有时不调工具就瞎编结果）
                # 收集所有需要执行的命令
                import re
                tools_to_run = []
                if any(k in user_message for k in ["开机", "打开雷达", "雷达开"]):
                    tools_to_run.append(("power_on", {}))
                if any(k in user_message for k in ["关机", "关闭雷达"]):
                    tools_to_run.append(("power_off", {}))
                if any(k in user_message for k in ["全方位搜索", "全方位警戒", "转动模式", "转起来", "全方位"]):
                    tools_to_run.append(("set_mode", {"mode": "spin"}))
                if any(k in user_message for k in ["停转模式", "重点区域", "固定方位"]):
                    tools_to_run.append(("set_mode", {"mode": "stop"}))
                # 只有在"方位30度"等于是"转向/指向方位"时才匹配
                # 排除"方位30到90度之间"（这是筛选意图）-> 交给orchestrator
                has_filter_word = any(w in user_message for w in ["到", "之间", "范围内", "之间有哪些", "找.*目标", "哪些目标"])
                if not has_filter_word:
                    deg_m = re.search(r'[指向朝向对着法线方位方位]*\s*(\d+(?:\.\d+)?)\s*度', user_message)
                    if deg_m:
                        az = float(deg_m.group(1))
                        # 定方位监视：spin模式下必须先切停转
                        try:
                            import urllib.request
                            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
                            state_data = json.loads(req.read().decode())
                            if state_data.get('mode') == 'spin':
                                tools_to_run.append(("set_mode", {"mode": "stop"}))
                        except:
                            pass
                        tools_to_run.append(("set_steer", {"azimuth": az, "elevation": 0}))
                # 如果上述regex没匹配，尝试专门匹配"方位X度"（在前方有其他字的情况，如"在方位45度"）
                if not any(t[0] == 'set_steer' for t in tools_to_run):
                    deg_m2 = re.search(r'方位\s*(\d+(?:\.\d+)?)\s*度', user_message)
                    if deg_m2 and '象限' not in user_message:
                        az = float(deg_m2.group(1))
                        try:
                            import urllib.request
                            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
                            state_data = json.loads(req.read().decode())
                            if state_data.get('mode') == 'spin':
                                tools_to_run.append(("set_mode", {"mode": "stop"}))
                        except:
                            pass
                        tools_to_run.append(("set_steer", {"azimuth": az, "elevation": 0}))

                # 中文数字->阿拉伯数字映射
                CN_MAP = {'一':'1','二':'2','三':'3','四':'4','五':'5','六':'6','七':'7','八':'8','九':'9','十':'10'}
                def cn_to_arab(cn_str):
                    for k,v in CN_MAP.items():
                        if k in cn_str:
                            return int(v)
                    return None

                # TAS 跟踪拦截（支持阿拉伯数字和中文数字）
                tas_m = re.search(r'对\s*(\d+|\S)\s*号.*TAS|TAS\s*跟踪\s*(\d+|\S?)\s*号', user_message)
                if tas_m:
                    target_id_str = tas_m.group(1) or tas_m.group(2)
                    if target_id_str in CN_MAP:
                        target_id = int(CN_MAP[target_id_str])
                    else:
                        try: target_id = int(target_id_str)
                        except: target_id = None
                    if target_id:
                        rate_m = re.search(r'(\d+)\s*[Hh]z|数据率\s*(\d+)', user_message)
                        data_rate = int(rate_m.group(1) or rate_m.group(2)) if rate_m else 1
                        # 自动切换到停转（如果当前是转动模式）
                        try:
                            import urllib.request
                            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
                            state_data = json.loads(req.read().decode())
                            if state_data.get('mode') == 'spin':
                                tools_to_run.append(("set_mode", {"mode": "stop"}))
                            # 获取目标方位用于转向
                            targets = state_data.get('targets', [])
                            tgt = next((t for t in targets if t.get('id') == target_id), None)
                            if tgt:
                                az = tgt.get('azimuth_deg', 0)
                                el = tgt.get('elevation_deg', 0)
                                tools_to_run.append(("set_steer", {"azimuth": az, "elevation": el}))
                        except:
                            pass
                        tools_to_run.append(("tas_engage", {"target_id": target_id, "data_rate": data_rate}))

                # 多目标TAS跟踪拦截（批号一、批号二等）
                multi_m = re.findall(r'批号[一二三四五六七八九十]+', user_message)
                if multi_m and ('TAS' in user_message or 'tas' in user_message.lower()):
                    target_ids = []
                    for phrase in multi_m:
                        cn = phrase[2]
                        if cn in CN_MAP:
                            target_ids.append(int(CN_MAP[cn]))
                    if target_ids:
                        # 自动切停转
                        try:
                            import urllib.request
                            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
                            state_data = json.loads(req.read().decode())
                            if state_data.get('mode') == 'spin':
                                tools_to_run.append(("set_mode", {"mode": "stop"}))
                            # 获取所有目标方位，算中心位置
                            targets = state_data.get('targets', [])
                            azimuths = []
                            for t in targets:
                                if t.get('id') in target_ids:
                                    azimuths.append(t.get('azimuth_deg', 0))
                            if azimuths:
                                # 算所有目标方位的中值（尽量覆盖全部）
                                avg_az = sum(azimuths) / len(azimuths)
                                tools_to_run.append(("set_steer", {"azimuth": avg_az, "elevation": 0}))
                        except:
                            pass
                        for tid in target_ids:
                            tools_to_run.append(("tas_engage", {"target_id": tid, "data_rate": 1}))

                # TAS 数据率调整拦截
                rate_m = re.search(r'把\s*(\d+)\s*号.*?(\d+)\s*赫', user_message)
                if rate_m:
                    target_id = int(rate_m.group(1))
                    new_rate = int(rate_m.group(2))
                    if target_id and new_rate in (1, 5, 10):
                        tools_to_run.append(("tas_engage", {"target_id": target_id, "data_rate": new_rate}))

                # 目标识别拦截
                ident_m = re.search(r'对\s*(\d+)\s*号.*识|识\s*别\s*(\d+)\s*号', user_message)
                if ident_m:
                    target_id = int(ident_m.group(1) or ident_m.group(2))
                    tools_to_run.append(("identify_target", {"target_id": target_id}))

                # 象限TAS跟踪拦截（第一/二/三/四象限 + 跟踪/TAS）
                quadrant_note = ""
                quadrant_pattern = re.search(r'第([一二三四])象限', user_message)
                if quadrant_pattern and ('跟踪' in user_message or 'TAS' in user_message.upper() or 'tas' in user_message):
                    quadrant_map = {'一': (0, 90), '二': (90, 180), '三': (180, 270), '四': (270, 360)}
                    q_key = quadrant_pattern.group(1)
                    q_range = quadrant_map.get(q_key)
                    if q_range:
                        try:
                            import urllib.request
                            req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
                            state_data = json.loads(req.read().decode())
                            targets = state_data.get('targets', [])
                            # 筛选该象限内的目标（方位在范围内）
                            filtered = []
                            for t in targets:
                                az = t.get('azimuth_deg', 0)
                                if q_range[0] <= az < q_range[1]:
                                    filtered.append(t)
                            if not filtered:
                                final_text = f"第{q_key}象限（方位{q_range[0]}°～{q_range[1]}°）内暂无目标。"
                            else:
                                target_ids = [t.get('id') for t in filtered]
                                az_list = [t.get('azimuth_deg', 0) for t in filtered]
                                optimal_az = sum(az_list) / len(az_list) if az_list else 0
                                if state_data.get('mode') == 'spin':
                                    tools_to_run.append(("set_mode", {"mode": "stop"}))
                                tools_to_run.append(("set_steer", {"azimuth": round(optimal_az, 1), "elevation": 0}))
                                for tid in target_ids:
                                    tools_to_run.append(("tas_engage", {"target_id": tid, "data_rate": 1}))
                                az_strs = [f"{t.get('id')}号({round(t.get('azimuth_deg',0),1)}°)" for t in filtered]
                                quadrant_note = f"第{q_key}象限目标：{', '.join(az_strs)}，最优方位{round(optimal_az,1)}°。"
                        except Exception as ex:
                            quadrant_note = f"象限TAS预处理异常：{ex}。"

                if tools_to_run:
                    results = []
                    for t_name, t_params in tools_to_run:
                        # 懒导入避免循环依赖
                        from agent.step_executor import execute_async_if_needed
                        t_res = execute_async_if_needed(t_name, t_params, skill_executor=self)
                        if t_res.get("status") == "pending":
                            # 异步任务已启动，立即返回提示
                            results.append(f"⏳ {t_name}任务已下达，等待结果...")
                        elif t_res.get("success"):
                            try:
                                out = json.loads(t_res["output"])
                                text = out if isinstance(out, str) else str(out)
                                text = text.rstrip('。').rstrip('.')
                                results.append(text)
                            except:
                                results.append(str(t_res.get("output", "")).rstrip('。').rstrip('.'))
                    if results:
                        prefix = (quadrant_note + "") if quadrant_note else ""
                        final_text = prefix + "。".join(results) + "。"

                self.append_message(session_id, "user", user_message)
                self.append_message(session_id, "assistant", final_text)
                return final_text

            # 有 tool_calls -> 执行所有工具
            tool_results = []
            for tc in result["tool_calls"]:
                name = tc["name"]
                params = tc.get("arguments", {})
                exec_result = self.execute_tool(name, params)
                # Anthropic tool result 格式
                # 只发 output 字段（纯文本）给 LLM，避免 dict 结构泄露到回复中
                if exec_result.get("success"):
                    tool_content = exec_result.get("output", "")
                else:
                    err = exec_result.get("error", "未知错误")
                    tool_content = f"操作失败：{err}"
                tool_results.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.get("id", "placeholder"),
                            "content": tool_content,
                        }
                    ],
                })

            # 把 assistant 回复和 tool 结果加到 messages
            # 注意：若 content 为空（纯工具调用），Anthropic API 不接受 content=""
            if result["content"]:
                messages.append({"role": "assistant", "content": result["content"]})
            messages.extend(tool_results)

        return "（工具调用超出最大轮次，请重试）"

    # -------------------------------------------------------------------------
    # 流式（备选）
    # -------------------------------------------------------------------------

    def chat_stream(self, user_message: str, session_id: str = "default"):
        raise NotImplementedError("流式尚未实现，请使用 chat()")


# =============================================================================
# 单例
# =============================================================================

_agent_loop: AgentLoop | None = None

def get_agent_loop() -> AgentLoop:
    global _agent_loop
    if _agent_loop is None:
        _agent_loop = AgentLoop()
        _agent_loop.load_skill("radar_command")
        _agent_loop._register_preprocess_handlers()  # 加载 SKILL.md 的预处理规则
        # 启动雷达事件监控（只启动一次）
        _start_radar_monitor()
    return _agent_loop


def _start_radar_monitor():
    """启动雷达事件监控线程和动作注册"""
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'tools'))
    try:
        from tools.radar import install_actions, start
        install_actions()
        start()
        import logging
        logging.getLogger('uvicorn').info('[RadarMonitor] 监控线程已启动')
    except Exception:
        import traceback
        traceback.print_exc()
