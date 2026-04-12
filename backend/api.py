"""
雷达仿真 - FastAPI 应用
"""
import sys
from pathlib import Path

# 把 radar-brain 根目录加入 Python 路径，使得 agent/ 和 backend/ 可以互相导入
_BACKEND_DIR = Path(__file__).parent
_AGENT_ROOT = _BACKEND_DIR.parent
sys.path.insert(0, str(_AGENT_ROOT))

import os
from typing import List, Optional

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from backend.simulator import get_simulator


app = FastAPI(title="Radar Monitor API")

# 确定 frontend 目录路径
BACKEND_DIR = Path(__file__).parent
FRONTEND_DIR = Path("/root/.openclaw/agents/radar-brain/frontend")

# 挂载静态文件
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


# ========== 请求模型 ==========

class PowerRequest(BaseModel):
    state: str  # "on" or "off"

class ModeRequest(BaseModel):
    mode: str  # "search" or "track"

class SteerRequest(BaseModel):
    azimuth: float
    elevation: float

class SearchZoneRequest(BaseModel):
    azimuth_lo: float
    azimuth_hi: float
    elevation_lo: float
    elevation_hi: float
    range_min: float
    range_max: float

class HighlightRequest(BaseModel):
    target_ids: List[int]

class TargetCountRequest(BaseModel):
    count: int

class IdentifyRequest(BaseModel):
    target_id: int
    model: Optional[str] = None


# ========== API 路由 ==========

@app.get("/api/state")
def get_state():
    """返回仿真器完整状态快照"""
    sim = get_simulator()
    return sim.get_state_snapshot()

@app.post("/api/power")
def set_power(req: PowerRequest):
    """开机/关机"""
    sim = get_simulator()
    sim.set_power(req.state == "on")
    return {"ok": True, "power": sim.state.power}

@app.post("/api/mode")
def set_mode(req: ModeRequest):
    """设置雷达模式：search(转动) / track(停转)"""
    sim = get_simulator()
    sim.set_mode(req.mode)
    return {"ok": True, "mode": sim.state.mode}

@app.post("/api/steer")
def set_steer(req: SteerRequest):
    """设置法线指向"""
    sim = get_simulator()
    sim.set_steer(req.azimuth, req.elevation)
    return {
        "ok": True,
        "steer_azimuth_deg": sim.state.steer_azimuth_deg,
        "steer_elevation_deg": sim.state.steer_elevation_deg,
    }

@app.post("/api/search_zone")
def set_search_zone(req: SearchZoneRequest):
    """设置搜索区"""
    sim = get_simulator()
    sim.set_search_zone(
        req.azimuth_lo, req.azimuth_hi,
        req.elevation_lo, req.elevation_hi,
        req.range_min, req.range_max,
    )
    return {"ok": True}

@app.post("/api/highlight")
def set_highlight(req: HighlightRequest):
    """设置高亮目标"""
    sim = get_simulator()
    sim.set_highlight(req.target_ids)
    return {"ok": True, "highlighted_ids": sim.state.highlighted_ids}

@app.post("/api/identify")
def identify_target(req: IdentifyRequest):
    """对指定目标发起识别（同步完成）"""
    sim = get_simulator()
    target = next((t for t in sim.targets if t.id == req.target_id), None)
    if not target:
        return {"ok": False, "error": f"目标 #{req.target_id} 不存在"}
    effective_model = req.model or target.model
    # 同步完成识别（不等天线波束）
    target.identified_model = effective_model
    target.pending_identification = None
    return {"ok": True, "target_id": req.target_id, "identified_model": effective_model}

@app.post("/api/target_count")
def set_target_count(req: TargetCountRequest):
    """设置仿真目标数量"""
    sim = get_simulator()
    sim.set_target_count(req.count)
    return {"ok": True, "count": req.count}

@app.post("/api/tasEngage")
def tas_engage(req: dict):
    """对指定目标发起 TAS 跟踪
    Body: {"target_id": int, "data_rate": int}  # data_rate: 1/5/10 Hz
    """
    sim = get_simulator()
    target_id = req.get("target_id")
    data_rate = req.get("data_rate", 1)
    if target_id is None:
        return {"ok": False, "error": "缺少 target_id"}
    if data_rate not in (1, 5, 10):
        return {"ok": False, "error": "data_rate 必须是 1、5 或 10"}
    ok, err = sim.tas_engage(target_id, data_rate)
    if not ok:
        return {"ok": False, "error": err}
    return {"ok": True, "target_id": target_id, "data_rate": data_rate}

@app.post("/api/tasDisengage")
def tas_disengage(req: dict):
    """取消指定目标的 TAS 跟踪
    Body: {"target_id": int}
    """
    sim = get_simulator()
    target_id = req.get("target_id")
    if target_id is None:
        return {"ok": False, "error": "缺少 target_id"}
    ok, err = sim.tas_disengage(target_id)
    if not ok:
        return {"ok": False, "error": err}
    return {"ok": True, "target_id": target_id}

@app.post("/api/tasSetDataRate")
def tas_set_data_rate(req: dict):
    """调整已接入TAS的目标的数据率
    Body: {"target_id": int, "data_rate": int}  # data_rate: 1/5/10 Hz
    """
    sim = get_simulator()
    target_id = req.get("target_id")
    data_rate = req.get("data_rate", 1)
    if target_id is None:
        return {"ok": False, "error": "缺少 target_id"}
    if data_rate not in (1, 5, 10):
        return {"ok": False, "error": "data_rate 必须是 1、5 或 10"}
    ok, err = sim.tas_set_data_rate(target_id, data_rate)
    if not ok:
        return {"ok": False, "error": err}
    return {"ok": True, "target_id": target_id, "data_rate": data_rate}

@app.post("/api/simulation/reset")
def simulation_reset():
    """重置仿真：清零仿真时间，重置目标跟踪状态（保留目标数量）"""
    sim = get_simulator()
    sim.reset_simulation()
    return {"ok": True}


# ========== 前端入口 ==========

@app.get("/")
def index():
    """返回前端页面"""
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return HTMLResponse(
        content="<h1>Frontend not found</h1><p>Please place index.html in the frontend/ directory.</p>",
        status_code=404,
    )

@app.get("/unified")
def unified():
    """返回统一界面"""
    unified_path = FRONTEND_DIR / "unified.html"
    if unified_path.exists():
        return FileResponse(str(unified_path))
    return HTMLResponse(content="<h1>unified.html not found</h1>", status_code=404)


# ========== 配置读写接口 ==========

CONFIG_FILE = BACKEND_DIR.parent / "agent" / "config.yaml"

@app.get("/api/config")
def get_config():
    """读取 radar-brain/config.yaml 配置"""
    if CONFIG_FILE.exists():
        import yaml
        return yaml.safe_load(CONFIG_FILE.read_text()) or {}
    return {}

@app.post("/api/config/save")
def save_config(req: dict):
    """保存配置到 radar-brain/config.yaml"""
    import yaml
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(yaml.dump(req, allow_unicode=True, default_flow_style=False))
    return {"ok": True}

# ========== 异步任务接口 ==========

@app.get("/api/async_tasks")
def get_async_tasks():
    """返回所有未完成的异步任务"""
    from agent.step_executor import ASYNC_TASKS
    return {"tasks": list(ASYNC_TASKS.values())}


@app.delete("/api/async_tasks/{task_id}")
def delete_async_task(task_id: str):
    """删除已完成的任务"""
    from agent.step_executor import ASYNC_TASKS
    ASYNC_TASKS.pop(task_id, None)


# ── 事件推送缓冲区（供前端轮询）─────────────────────────────────────
from dataclasses import dataclass, field
from datetime import datetime
from typing import List
import threading
import asyncio
import queue
from fastapi.responses import StreamingResponse


# ── 事件推送（SSE）───────────────────────────────────────────────
_SSE_QUEUES: list = []
_SSE_LOCK = threading.Lock()


def sse_broadcast(event_type: str, message: str):
    """向所有 SSE 客户端广播事件（可从后台线程调用）"""
    payload = f"event:{event_type}\ndata:{message}\n\n"
    with _SSE_LOCK:
        for q in _SSE_QUEUES[:]:
            try:
                q.put_nowait(payload)
            except Exception:
                _SSE_QUEUES.remove(q)


@app.get("/api/events/stream")
async def events_stream():
    """SSE 流，浏览器用 EventSource('/api/events/stream') 接收"""
    q = queue.Queue()
    with _SSE_LOCK:
        _SSE_QUEUES.append(q)

    async def generator():
        try:
            while True:
                payload = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: q.get(timeout=30)
                )
                yield payload
        except queue.Empty:
            yield f": heartbeat\n\n"
        finally:
            with _SSE_LOCK:
                _SSE_QUEUES.discard(q)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/events/push")
def push_event_internal(body: dict = None):
    """供 monitor 内部推送 SSE 事件"""
    event = (body or {}).get("event", "batch")
    message = (body or {}).get("message", "")
    sse_broadcast(event, message)
    return {"ok": True}
from agent.agent_loop import get_agent_loop

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


@app.post("/api/agent/chat")
def agent_chat(req: ChatRequest):
    """Agent 对话入口（由 unified.html 前端调用）"""
    import logging, time
    _logger = logging.getLogger("uvicorn")
    _logger.warning(f"[CHAT] Starting chat: message='{req.message[:50]}'")
    t0 = time.time()
    loop = get_agent_loop()
    _logger.warning(f"[CHAT] Got loop, calling chat()...")
    result = loop.chat(req.message, session_id=req.session_id)
    _logger.warning(f"[CHAT] chat() returned in {time.time()-t0:.1f}s")
    # 支持返回 dict（有 async_task_id）或 str
    if isinstance(result, dict):
        reply = result.get("reply", "")
        async_task_id = result.get("async_task_id")
        if async_task_id:
            return {"reply": reply, "async_task_id": async_task_id}
        return {"reply": reply}
    return {"reply": result}


@app.get("/api/test/ollama")
def test_ollama():
    """测试从服务器内部调 Ollama（不走 agent_loop）"""
    import requests
    try:
        r = requests.post(
            "http://127.0.0.1:11434/api/chat",
            json={"model": "qwen3:4b-instruct", "messages": [{"role": "user", "content": "hi"}], "stream": False},
            timeout=10
        )
        return {"ok": True, "elapsed": r.elapsed.total_seconds(), "status": r.status_code, "response": r.json()}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/api/test/llm")
def test_llm():
    """测试通过 agent_loop 的 LLM client 调 Ollama"""
    loop = get_agent_loop()
    try:
        result = loop.client._do(
            [{"role": "user", "content": "say hi in 3 words"}],
            tools=None,
            max_tokens=50
        )
        return {"ok": True, "result_preview": str(result)[:200]}
    except Exception as e:
        import traceback
        return {"ok": False, "error": str(e), "traceback": traceback.format_exc()[:500]}


@app.post("/api/test/orchestrator")
def test_orchestrator(body: dict = None):
    """直接测试 orchestrator.receive()"""
    msg = body.get("message", "开机并全方位搜索") if body else "开机并全方位搜索"
    loop = get_agent_loop()
    import logging
    _logger = logging.getLogger("uvicorn")
    _logger.warning(f"[DEBUG] loop={id(loop)}, _orchestrator={id(loop._orchestrator) if loop._orchestrator else None}")
    if loop._orchestrator is None:
        _logger.warning("[DEBUG] _orchestrator is None, attempting re-init...")
        try:
            from agent.orchestrator import Orchestrator
            loop._orchestrator = Orchestrator(skill_executor=loop, llm_client=loop.client)
            _logger.warning(f"[DEBUG] re-init success: {id(loop._orchestrator)}")
        except Exception as e:
            _logger.warning(f"[DEBUG] re-init failed: {e}")
            import traceback
            return {"ok": False, "error": str(e), "traceback": traceback.format_exc()[:500]}
    try:
        import urllib.request, json
        req = urllib.request.urlopen('http://localhost:8000/api/state', timeout=3)
        radar_state = json.loads(req.read().decode())
    except Exception:
        radar_state = {}
    import asyncio
    try:
        loop2 = asyncio.new_event_loop()
        asyncio.set_event_loop(loop2)
        result = loop2.run_until_complete(loop._orchestrator.receive(msg, radar_state))
        loop2.close()
        return {"ok": True, "reply": str(result.reply)[:300] if result else "None", "plan_summary": str(getattr(result, 'plan_summary', None))[:200]}
    except Exception as e:
        import traceback
        return {"ok": False, "error": str(e), "traceback": traceback.format_exc()[:500]}


@app.get("/api/test/chat_steps")
def test_chat_steps():
    """分步测试 AgentLoop.chat() 的各个阶段"""
    import logging, time
    _logger = logging.getLogger("uvicorn")
    loop = get_agent_loop()
    _logger.warning(f"[CHAT_STEPS] 1. Got loop")
    
    # Step 1: load conversation
    messages = loop.load_conversation("test")
    _logger.warning(f"[CHAT_STEPS] 2. load_conversation done: {len(messages)} msgs")
    
    # Step 2: build system prompt
    system_prompt = loop.build_system_prompt()
    _logger.warning(f"[CHAT_STEPS] 3. build_system_prompt done: {len(system_prompt)} chars")
    
    # Step 3: get tools
    all_tools = []
    for skill in loop.skills.values():
        all_tools.extend(skill.get_tools())
    _logger.warning(f"[CHAT_STEPS] 4. get_tools done: {len(all_tools)} tools")
    
    anthropic_tools = loop._tools_to_anthropic(all_tools) if all_tools else None
    _logger.warning(f"[CHAT_STEPS] 5. _tools_to_anthropic done")
    
    # Step 4: call client.chat
    _logger.warning(f"[CHAT_STEPS] 6. Calling client.chat()...")
    call_messages = []
    if system_prompt:
        call_messages.append({"role": "system", "content": system_prompt})
    call_messages.append({"role": "user", "content": "你好"})
    
    result = loop.client.chat(call_messages, anthropic_tools)
    _logger.warning(f"[CHAT_STEPS] 7. client.chat done: {str(result)[:100]}")
    
    return {"ok": True, "steps_completed": 7, "result": str(result)[:200]}

@app.get("/api/agent/sessions/{session_id}")
def get_session(session_id: str):
    """获取指定 session 的对话历史"""
    loop = get_agent_loop()
    messages = loop.load_conversation(session_id)
    return {"session_id": session_id, "messages": messages}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
