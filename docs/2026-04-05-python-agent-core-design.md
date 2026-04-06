# 雷达智能脑 - Python Agent Core 架构设计

## 整体架构

```
用户输入（自然语言）
    │
    ▼
┌─────────────────────────────────────────────┐
│              Agent Loop                     │
│  ┌─────────┐  ┌──────────┐  ┌───────────┐ │
│  │Intent   │  │ LLM       │  │Tool       │ │
│  │Router   │→ │(Gemma/Mx) │→ │Executor   │ │
│  └─────────┘  └──────────┘  └───────────┘ │
│       ↑            │                        │
│       └────────────┘                        │
│              ↑                              │
│  ┌──────────┴───────────┐                  │
│  │     Memory            │                  │
│  │  (SQLite + 矢量)      │                  │
│  └───────────────────────┘                  │
└─────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────┐
│           Tool Layer（可扩展）              │
│  ┌────────────┐  ┌──────────────────────┐  │
│  │ radar_cli  │  │ web_search / 其他    │  │
│  │ (已有)     │  │                      │  │
│  └────────────┘  └──────────────────────┘  │
└─────────────────────────────────────────────┘
```

---

## 目录结构

```
E:\radar-brain\
├── agent/                     ← Agent Core 核心代码
│   ├── __init__.py
│   ├── loop.py                ← Agent Loop（主循环）
│   ├── intent.py              ← 意图识别 + Skill 路由
│   ├── llm.py                 ← LLM 接口抽象层
│   ├── tools.py                ← Tool 定义 & 执行器
│   ├── memory.py              ← Memory 存储
│   └── config.py              ← 配置管理
├── skills/                    ← Skill 定义
│   └── radar-command/
│       ├── __init__.py
│       └── skill.py           ← 雷达控制 Skill
├── memories/                  ← Memory 数据库
│   ├── conversation.db        ← SQLite 对话历史
│   └── embeddings/            ← 矢量索引
├── models/                    ← 模型配置
│   └── provider.py            ← Ollama / MiniMax 适配器
├── radar_cli/                 ← 已有代码（保留）
│   └── radar_simulator.py
├── config.yaml                ← 配置文件
├── run.py                     ← 入口脚本
└── docs/
    └── 2026-04-05-python-agent-core-design.md
```

---

## 核心模块

### 1. `llm.py` — LLM 接口抽象层

```python
class LLMProvider(ABC):
    """LLM provider 抽象接口"""

    @abstractmethod
    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> LLMResponse:
        """发送对话请求，返回结构化响应"""
        pass

    @abstractmethod
    def get_name(self) -> str:
        pass


class OllamaProvider(LLMProvider):
    """Ollama 本地模型"""

    def __init__(self, model: str = "gemma4:e4b", base_url: str = "http://127.0.0.1:11434"):
        self.model = model
        self.base_url = base_url

    def chat(self, messages, tools=None):
        # 调用 Ollama /api/chat
        pass


class MiniMaxProvider(LLMProvider):
    """MiniMax API"""

    def __init__(self, api_key: str):
        self.api_key = api_key

    def chat(self, messages, tools=None):
        # 调用 MiniMax API
        pass
```

**关键设计：**
- 两个 Provider 实现共存，运行时切换
- 不依赖 OpenClaw 的模型格式限制
- 支持 tool use（Function Calling）

---

### 2. `intent.py` — 意图识别 + Skill 路由

```python
@dataclass
class IntentResult:
    skill: str              # 匹配的 Skill 名称
    action: str             # Skill 内的具体动作
    params: dict            # 参数
    confidence: float        # 置信度


class IntentRouter:
    """意图识别 & Skill 路由"""

    SYSTEM_PROMPT = """你是一个雷达智能控制助手。
用户输入后，先判断用户意图，选择对应的 Skill：

- radar_command: 雷达操作（设置模式、天线控制、状态查询等）
- general: 闲聊、问候等

只返回 JSON，不要其他内容："""

    def __init__(self, llm: LLMProvider):
        self.llm = llm

    def route(self, user_input: str) -> IntentResult:
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": user_input}
        ]
        response = self.llm.chat(messages)
        # 解析 JSON → IntentResult
        return parsed
```

**路由逻辑：**
1. 用户输入 → LLM 判断意图
2. 匹配到 `radar_command` → 交给 `skills/radar-command/skill.py` 处理
3. 匹配到 `general` → 直接 LLM 生成回复

---

### 3. `skills/radar-command/skill.py` — 雷达控制 Skill

```python
class RadarCommandSkill:
    """雷达控制 Skill"""

    name = "radar_command"
    description = "雷达操作：模式切换、天线控制、状态查询"

    TOOL_DEFINITIONS = [
        {
            "type": "function",
            "function": {
                "name": "set_mode",
                "description": "设置雷达工作模式",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "mode": {"type": "string", "enum": ["search", "track", "sleep"]}
                    },
                    "required": ["mode"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "set_angle",
                "description": "设置天线角度",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "degrees": {"type": "number", "minimum": 0, "maximum": 360}
                    },
                    "required": ["degrees"]
                }
            }
        },
        # ... get_status, get_tracks, set_sector, set_prf
    ]

    def execute(self, action: str, params: dict, radar_state: dict) -> ToolResult:
        """执行雷达命令"""
        if action == "set_mode":
            return self._set_mode(params["mode"])
        elif action == "set_angle":
            return self._set_angle(params["degrees"])
        # ...
```

**关键设计：**
- Skill 包含 Tool 定义（供 LLM 理解可用动作）
- Skill 自己调用 `radar_cli`（不经过 exec subprocess）
- 每次操作后更新 radar_state

---

### 4. `tools.py` — Tool 执行器

```python
@dataclass
class ToolResult:
    success: bool
    output: str
    error: str | None = None


class ToolExecutor:
    """Tool 调用执行器"""

    def __init__(self):
        self.skills: dict[str, Any] = {}

    def register_skill(self, skill: Any):
        self.skills[skill.name] = skill

    def execute_tool(self, tool_call: dict) -> ToolResult:
        skill_name = tool_call["skill"]
        action = tool_call["action"]
        params = tool_call["params"]

        skill = self.skills.get(skill_name)
        if not skill:
            return ToolResult(success=False, output="", error=f"Unknown skill: {skill_name}")

        return skill.execute(action, params)
```

---

### 5. `memory.py` — Memory 存储

```python
class Memory:
    """对话记忆 + 雷达状态记忆"""

    def __init__(self, db_path: str = "memories/conversation.db"):
        self.db = sqlite3.connect(db_path)
        self._init_db()

    def _init_db(self):
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY,
                role TEXT,          -- 'user' | 'assistant' | 'system'
                content TEXT,
                tool_calls TEXT,    -- JSON
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS radar_state (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

    def add_message(self, role: str, content: str, tool_calls: list | None = None):
        self.db.execute(
            "INSERT INTO messages (role, content, tool_calls) VALUES (?, ?, ?)",
            (role, content, json.dumps(tool_calls) if tool_calls else None)
        )
        self.db.commit()

    def get_recent(self, limit: int = 20) -> list[dict]:
        cursor = self.db.execute(
            "SELECT role, content, tool_calls FROM messages ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        rows = cursor.fetchall()
        return [
            {"role": r[0], "content": r[1], "tool_calls": json.loads(r[2]) if r[2] else None}
            for r in reversed(rows)
        ]

    def update_radar_state(self, **kwargs):
        for key, value in kwargs.items():
            self.db.execute(
                "INSERT OR REPLACE INTO radar_state (key, value) VALUES (?, ?)",
                (key, json.dumps(value))
            )
        self.db.commit()

    def get_radar_state(self) -> dict:
        cursor = self.db.execute("SELECT key, value FROM radar_state")
        return {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
```

**关键设计：**
- SQLite 存储对话历史（轻量、无外部依赖）
- 雷达状态独立表存储
- 不需要向量数据库（先用关键词检索，后面按需升级）

---

### 6. `loop.py` — Agent Loop（主循环）

```python
class AgentLoop:
    """Agent 主循环"""

    def __init__(
        self,
        llm: LLMProvider,
        intent_router: IntentRouter,
        tool_executor: ToolExecutor,
        memory: Memory
    ):
        self.llm = llm
        self.intent_router = intent_router
        self.tool_executor = tool_executor
        self.memory = memory

    def run(self, user_input: str) -> str:
        # 1. 读取记忆
        recent = self.memory.get_recent(20)
        radar_state = self.memory.get_radar_state()

        # 2. 路由意图
        intent = self.intent_router.route(user_input)

        if intent.skill == "general":
            # 直接 LLM 回复
            messages = self._build_messages(user_input, recent, radar_state)
            response = self.llm.chat(messages)
            self.memory.add_message("user", user_input)
            self.memory.add_message("assistant", response.text)
            return response.text

        elif intent.skill == "radar_command":
            # 执行 Tool Call
            tool_result = self.tool_executor.execute_tool({
                "skill": intent.skill,
                "action": intent.action,
                "params": intent.params
            })

            # 更新雷达状态记忆
            if tool_result.success:
                self.memory.update_radar_state(**intent.params)

            # 构造 LLM 反馈
            messages = self._build_messages(user_input, recent, radar_state, tool_result)
            response = self.llm.chat(messages)
            self.memory.add_message("user", user_input, tool_calls=[intent])
            self.memory.add_message("assistant", response.text)
            return response.text

    def _build_messages(self, user_input, recent, radar_state, tool_result=None):
        system = f"""你是雷达智能控制助手。当前雷达状态：
{json.dumps(radar_state, ensure_ascii=False)}

你可以使用 radar_command skill 控制雷达。"""
        messages = [{"role": "system", "content": system}]
        for msg in recent:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": user_input})
        if tool_result:
            messages.append({"role": "system", "content": f"Tool结果：{tool_result.output}"})
        return messages
```

---

## 配置管理

### `config.yaml`

```yaml
model:
  provider: "ollama"  # "ollama" | "minimax"
  ollama:
    model: "gemma4:e4b"
    base_url: "http://127.0.0.1:11434"
  minimax:
    api_key: "${MINIMAX_API_KEY}"

radar:
  cli_path: "E:\\radar-brain\\radar.bat"

memory:
  db_path: "memories/conversation.db"

skills:
  - name: "radar_command"
    path: "skills/radar-command"
```

---

## 执行流程示例

```
用户："雷达切换到搜索模式"

1. IntentRouter.route()
   → {"skill": "radar_command", "action": "set_mode", "params": {"mode": "search"}, "confidence": 0.95}

2. ToolExecutor.execute_tool()
   → radar_cli.set_mode("search")
   → {"status": "ok", "message": "Mode set to search"}

3. Memory.update_radar_state(mode="search")

4. LLM.chat() 生成自然语言反馈
   → "已将雷达切换到搜索模式，当前天线角度 45°，扇区 30-120°"

5. Memory.add_message()
   → 存储本轮对话
```

---

## 实现优先级

| 优先级 | 模块 | 工作内容 |
|--------|------|----------|
| P0 | `llm.py` | Ollama 调用实现 |
| P0 | `tools.py` + `config.py` | 基础框架 |
| P1 | `skills/radar-command/skill.py` | 雷达 Skill |
| P1 | `loop.py` | 主循环 |
| P2 | `intent.py` | 意图路由 |
| P2 | `memory.py` | SQLite 记忆 |
| P3 | MiniMax API 适配器 | 云端支持 |
| P3 | Web UI 对接 | 前端集成 |

---

## 预计代码量

- 核心模块（P0+P1）：约 **500-800 行** Python
- Skill 扩展：按需添加
- 不需要 Node.js，不需要 build

---

## 下一步

1. 确认架构是否满足需求
2. 确定实现顺序（先跑通核心流程）
3. 开始写代码
