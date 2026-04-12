# Graph Report - E:\radar-brain-github  (2026-04-12)

## Corpus Check
- Corpus is ~18,206 words - fits in a single context window. You may not need a graph.

## Summary
- 405 nodes · 684 edges · 17 communities detected
- Extraction: 75% EXTRACTED · 25% INFERRED · 0% AMBIGUOUS · INFERRED: 169 edges (avg confidence: 0.5)
- Token cost: 16,748 input · 0 output

## God Nodes (most connected - your core abstractions)
1. `Orchestrator` - 48 edges
2. `StreamingEmitter` - 26 edges
3. `RadarSimulator` - 26 edges
4. `AbortHandler` - 25 edges
5. `Step` - 22 edges
6. `StepExecutor` - 21 edges
7. `AbortScope` - 20 edges
8. `AgentLoop` - 20 edges
9. `ExecutionPlan` - 18 edges
10. `UsageStats` - 17 edges

## Surprising Connections (you probably didn't know these)
- `ToolCall` --uses--> `Orchestrator`  [INFERRED]
  E:\radar-brain-github\agent\agent_loop.py → E:\radar-brain-github\agent\orchestrator.py
- `AssistantMessage` --uses--> `Orchestrator`  [INFERRED]
  E:\radar-brain-github\agent\agent_loop.py → E:\radar-brain-github\agent\orchestrator.py
- `调用 MiniMax /anthropic 端点（OpenClaw 同款），自动过滤 thinking block` --uses--> `Orchestrator`  [INFERRED]
  E:\radar-brain-github\agent\agent_loop.py → E:\radar-brain-github\agent\orchestrator.py
- `发送请求：MiniMax 走 Anthropic 格式，Ollama 走 OpenAI chat 格式。` --uses--> `Orchestrator`  [INFERRED]
  E:\radar-brain-github\agent\agent_loop.py → E:\radar-brain-github\agent\orchestrator.py
- `返回 {             "content": str,          # 纯文本（thinking 已过滤）             "think` --uses--> `Orchestrator`  [INFERRED]
  E:\radar-brain-github\agent\agent_loop.py → E:\radar-brain-github\agent\orchestrator.py

## Communities

### Community 0 - "StreamingEmitter"
Cohesion: 0.07
Nodes (34): AbortHandler, AbortRequest, AbortScope, 管理中断请求。     - set_abort(scope): 设置中断标记     - check_abort(scope): 检查是否需要中断     -, 重置中断状态，scope=None 时重置所有, Enum, LoopDetector, _load_config() (+26 more)

### Community 1 - "Orchestrator"
Cohesion: 0.05
Nodes (37): agent_chat(), ChatRequest, events_stream(), get_config(), HighlightRequest, IdentifyRequest, ModeRequest, PowerRequest (+29 more)

### Community 2 - "Community 2"
Cohesion: 0.06
Nodes (29): Actions：雷达操控的具体动作实现 每个文件对应一个事件处理逻辑, get_monitor(), RadarMonitor, 雷达状态监控线程 常驻内存，持续轮询后端状态，检测变化并触发事件, 一次轮询：获取状态 → diff → 触发事件, start(), _handle_target_batched(), on_batch: 目标起批 → SSE 推送批号（带方位/距离详情） (+21 more)

### Community 3 - "Community 3"
Cohesion: 0.07
Nodes (20): _extract_async_wait_seconds(), _extract_description(), _extract_params(), _extract_preconditions(), _extract_returns(), FilterTargetsStep, GetTracksStep, IdentifyTargetStep (+12 more)

### Community 4 - "RadarSimulator"
Cohesion: 0.09
Nodes (13): create_targets(), RadarState, Target, get_simulator(), _normalize_angle(), RadarSimulator, 起批状态机：每次检测到目标时重启5周期窗口，5周期内3次检测起批；30秒超时消批, 对目标启动TAS跟踪。返回 (ok, error_msg)。 (+5 more)

### Community 5 - "AgentLoop"
Cohesion: 0.1
Nodes (13): AgentLoop, AnthropicClient, AssistantMessage, get_agent_loop(), 返回 {             "content": str,          # 纯文本（thinking 已过滤）             "think, 从 SKILL.md 加载预处理规则，注册到 handler 列表, 调用 MiniMax /anthropic 端点（OpenClaw 同款），自动过滤 thinking block, 发送请求：MiniMax 走 Anthropic 格式，Ollama 走 OpenAI chat 格式。 (+5 more)

### Community 6 - "Community 6"
Cohesion: 0.15
Nodes (9): error(), _friendly(), parse_action_tag(), RadarCommandSkill, 前置检查。返回 None 表示通过，返回字符串表示拒绝原因。, 解析 <action>tool|key=value&key2=value2</action> 格式。     小模型直接输出这个标签，Python侧解析执行。, Skill, success() (+1 more)

### Community 7 - "Community 7"
Cohesion: 0.11
Nodes (19): git 规范, MEMORY.md - Radar Brain 长期记忆, natapp token, radar-brain 项目路径, USER.md - Radar Brain 用户信息, 主要联系方式, 关于用户, 关键教训 (+11 more)

### Community 8 - "Community 8"
Cohesion: 0.15
Nodes (13): "盯住它", "调一下", "重点关注XX方向", AGENTS.md - Radar Brain 工作规范, Git 规范（绝对禁止绕过）, 不自动开机, 必须等用户明确授权, 意图歧义处理 (+5 more)

### Community 9 - "Community 9"
Cohesion: 0.15
Nodes (13): SOUL.md - Radar Brain 角色设定, TAS规则, 停转前置, 取消TAS, 回复风格, 开机检查, 异常即报告, 性格 (+5 more)

### Community 10 - "Community 10"
Cohesion: 0.15
Nodes (13): Preprocess Handlers（注册到公共层的预处理函数）, Preprocess 规则（自然语言直接路由，不走 LLM）, Routing Rules, 同时满足, 回复格式铁律：回复用户时，禁止输出 Python dict 格式如 `{'message': '...'}`、`{'success': True, 'output': '...'}` 等内部数据结构。只输出纯自然语言，例如：「共找到3个目标：\n  #1 方位45°距离200km高度10km」。不要出现任何 `{}`、`'output'`、`'success'`、`message`、`error` 等程序字段名。

## 工具定义

### tool: get_radar_status
执行条件：任何雷达操作前必须调用
参数：无
返回：
- 成功：{power, mode, antenna_angle_deg, search_zone, ...}
- 失败：无法获取雷达当前状态，请稍后重试

### tool: get_tracks
执行条件：雷达已开机
参数：无
返回：
- tracks: [{id, azimuth, elevation, range_km, speed_mps, heading_deg, target_type, identified_model, tracked, tas_mode, track_duration_s}, ...]
- total: 整数
- 失败：无法获取目标列表

### tool: set_mode
执行条件：雷达已开机
参数：mode (spin=转动模式 / stop=停转模式)
前置条件：
- TAS跟踪、建立搜索区、调整法线指向 → 必须先停转
- 若未停转，系统自动插入 set_mode(mode=stop)
返回：
- 成功：雷达工作模式已切换为停转/转动
- 失败：具体错误原因

### tool: set_steer
执行条件：雷达已开机、停转模式
参数：azimuth (0-360°), elevation (°, 默认0)
前置条件：必须先 set_mode(mode=stop)
返回：
- 成功：天线法线已指向方位{az}°
- 失败：具体错误原因

### tool: tas_engage
执行条件：雷达已开机、停转模式、目标已起批
参数：target_id (1-10), data_rate (1/5/10Hz, 默认1)
前置条件：
- 必须先 get_tracks 确认目标已起批（tracked=True）
- 必须先 set_mode(mode=stop)
- 必须先 set_steer(azimuth=<目标方位>)
- 目标必须在探测范围（方位±60°、俯仰-5~70°、距离5-450km）
返回：
- 成功：{id}号目标已进入TAS跟踪，数据率{rate}Hz
- 失败：[具体错误] 目标尚未起批 / 目标不在方位探测范围 / TAS目标已达上限

### tool: tas_disengage
执行条件：雷达已开机
参数：target_id (1-10)
返回：
- 成功：{id}号目标已退出TAS跟踪，恢复TWS搜索
- 失败：目标不在TAS跟踪中 / 目标不存在

### tool: identify_target
执行条件：雷达已开机、目标已起批
参数：target_id (1-10)
前置条件：目标必须已起批
异步支持：是
异步等待时间：30秒
返回：
- 识别任务下达："已向{id}号目标发送识别指令，30秒内回报结果"
- 识别成功："{id}号目标识别为{机型}"
- 识别超时："目标{id}识别超时（30秒），识别任务失败，是否重新下达识别指令？"
- 目标消批："目标{id}已消批，无法完成识别"
- 失败：具体错误原因

### tool: set_search_zone
执行条件：雷达已开机、停转模式
参数：azimuth_lo, azimuth_hi, elevation_lo, elevation_hi, range_min, range_max
前置条件：必须先 set_mode(mode=stop)
返回：
- 成功：搜索区已建立：方位{lo}°～{hi}°、俯仰{el_lo}°～{el_hi}°、距离{r_min}～{r_max}km
- 失败：具体错误原因

### tool: filter_targets
执行条件：雷达已开机
参数（全部可选，组合使用，共8个筛选维度）：
- azimuth_lo: 方位角下限（度，0=正北，90=正东）
- azimuth_hi: 方位角上限（度）
- min_distance_km: 最小距离（km）
- max_distance_km: 最大距离（km）
- min_altitude_km: 最低高度（km）
- max_altitude_km: 最高高度（km）
- target_type: 目标类型（如"战斗机"、"预警机"，需先识别才知道）
- tracking_mode: 跟踪模式（tas=在TAS跟踪中 / tws=已起批但非TAS / none=未起批）
- quadrant: 象限（1=第一象限0-90°, 2=第二象限90-180°, 3=第三象限180-270°, 4=第四象限270-360°）
- has_tas: 是否在TAS跟踪中（true/false）
- tracked: 是否已起批（true/false）

方位角约定：0°=正北，顺时针增加，90°=正东，180°=正南，270°=正西，360°=正北
方位角+距离组合自然构成扇形区域筛选

方位描述自然语言映射（LLM应将以下中文转为度数）：
- "北偏东30°" → 30°
- "北偏西45°" → 315°
- "东偏南20°" → 110°（90+20）
- "南偏西60°" → 240°（180+60）
- "12点钟方向" → 0°（正北）
- "1点钟" → 30°
- "3点钟" → 90°（正东）
- "6点钟" → 180°（正南）
- "9点钟" → 270°（正西）
- "第一象限" → 0°~90°

返回示例：
- "共找到2个目标：\n  #2 方位45.0°(第一象限N-E) 距离120.3km 高度8.5km 类型:Su-30 跟踪:TAS5Hz\n  #5 方位58.0°(第一象限N-E) 距离200.1km 高度10.2km 类型:J-16 跟踪:TWS"
- "没有符合条件的目标"

### tool: set_power
执行条件：无（可随时调用）
参数：state (on/off)
返回：
- 成功：雷达已开机/已关机
- 失败：具体错误原因

### tool: reset_simulation
执行条件：雷达已开机
参数：无
返回：
- 成功：仿真已重置
- 失败：具体错误原因

## 编排规则

### 规则X：多目标TAS跟踪
当用户指令同时指定多个目标（如"批号1、批号2、批号3"或"对所有F22目标"），执行以下步骤：

1. [get_tracks] → 获取所有目标方位
2. 计算最优停靠方位：
   - 列出所有目标方位角
   - 计算所有目标都能被覆盖的方位（±60°范围内）
   - 最优方位 = 方位角范围的中心点（向上取整）
   - 若无法同时覆盖所有目标，坦诚告知用户
3. [set_mode(mode=stop)]
4. [set_steer(azimuth=<最优方位>)]
5. 对每个目标分别执行 [tas_engage(target_id=<id>, data_rate=1)]

注意：
- 不要只取第一个目标的方位，要计算能覆盖所有目标的方位
- 若最优方位无法覆盖全部目标，明确告知哪些目标无法同时跟踪

### 规则Y：按象限/方位筛选目标后TAS跟踪
当用户指令包含象限信息（如"第一象限"、"第二象限"、"第三象限"、"第四象限"）或方位范围，执行：

1. [get_tracks] → 获取所有目标方位
2. 筛选符合象限/方位条件的目标：
   - 第一象限：方位0°~90°（或270°~360°，取决于雷达坐标系）
   - 第二象限：方位90°~180°
   - 第三象限：方位180°~270°
   - 第四象限：方位270°~360°（或0°~90°）
3. 若筛选后有目标，执行TAS跟踪步骤序列
4. 若筛选后无目标，告知用户该象限内无目标

### 规则1：TAS跟踪（最高优先级）
当用户指令包含"TAS跟踪"、"tas跟踪"、"精跟踪"时，执行以下步骤序列：
注意：若指令同时包含"识别"、"查证"、"判断型号"，则不匹配本规则，应匹配「目标识别」规则。
```
IF 雷达未开机
  THEN [set_power(state=on)]
IF mode != stop
  THEN [set_mode(mode=stop)]
IF tas_engage.target_id 未指定
  THEN [get_tracks] → 从tracks中找目标
IF set_steer.azimuth 未指定
  THEN [get_tracks] → 提取目标方位
  THEN [set_steer(azimuth=<目标方位>)]
THEN [tas_engage(target_id=<id>, data_rate=<rate>)]
```
错误处理：某步骤失败则中断，向用户报告失败原因。

### 规则2：目标识别
当用户指令包含"识别"、"查证"、"判断型号"时：
```
IF 目标ID未指定
  THEN [get_tracks] → 显示目标列表，让用户选择
THEN [identify_target(target_id=<id>)]
```

### 规则3：全方位警戒（转动模式）
当用户指令包含"全方位"、"转动模式"、"警戒"时：
```
IF mode != spin
  THEN [set_mode(mode=spin)]
```

### 规则4：停转模式（重点区域）
当用户指令包含"停转"、"重点区域"时：
```
IF mode != stop
  THEN [set_mode(mode=stop)]
```

## 异常处理原则

每条指令执行后必须给用户明确的自然语言反馈：
- 成功 → "[操作]成功：[具体结果]"
- 失败 → "[操作]失败：[具体原因]"

禁止：静默执行不反馈 / 笼统说"失败"不给原因 / 堆砌原始数据

## 编排规则

### 规则1：TAS跟踪（最高优先级）
当用户指令包含"TAS跟踪"、"tas跟踪"、"精跟踪"时，执行以下步骤序列：
注意：若指令同时包含"识别"、"查证"、"判断型号"，则不匹配本规则，应匹配「目标识别」规则。

```
IF 雷达未开机
  THEN [set_power(state=on)]
IF mode != stop
  THEN [set_mode(mode=stop)]
IF tas_engage.target_id 未指定
  THEN [get_tracks] → 从tracks中找目标
IF set_steer.azimuth 未指定
  THEN [get_tracks] → 提取目标方位
  THEN [set_steer(azimuth=<目标方位>)]
THEN [tas_engage(target_id=<id>, data_rate=<rate>)]
```
错误处理：某步骤失败则中断，向用户报告失败原因。

### 规则2：目标识别
当用户指令包含"识别"、"查证"、"判断型号"时：
```
IF 目标ID未指定
  THEN [get_tracks] → 显示目标列表，让用户选择
THEN [identify_target(target_id=<id>)]
```

### 规则3：全方位警戒（转动模式）
当用户指令包含"全方位"、"转动模式"、"警戒"时：
```
IF mode != spin
  THEN [set_mode(mode=spin)]
```

### 规则4：停转模式（重点区域）
当用户指令包含"停转"、"重点区域"时：
```
IF mode != stop
  THEN [set_mode(mode=stop)]
```

### 规则X：多目标TAS跟踪（优先于单目标TAS）
当用户指令同时指定多个目标（如"批号1、批号2"、"对所有目标"、"对所有F22目标"），执行以下步骤：
```
1. [get_tracks] → 获取所有目标方位
2. 计算最优停靠方位：
   - 列出所有目标方位角
   - 计算所有目标都能被覆盖的方位（±60°范围内）
   - 若范围 > 120°：坦诚告知无法同时覆盖所有目标
   - 若范围 ≤ 120°：最优方位 = (max_az + min_az) / 2
3. [set_mode(mode=stop)]
4. [set_steer(azimuth=<最优方位>)]
5. 对每个目标分别执行 [tas_engage(target_id=<id>, data_rate=1)]
```
注意：不要只取第一个目标的方位，要计算能覆盖所有目标的方位

### 规则Y：按象限/方位筛选目标后TAS跟踪
当用户指令包含象限或方位范围信息，执行：
1. [filter_targets(...)] → 调用筛选工具，由算法精确筛选（不依赖LLM判断方位）
2. 若筛选后有目标：执行TAS跟踪步骤序列
3. 若筛选后无目标：告知用户该范围内无目标

注意：方位角约定 0°=正北，90°=正东，180°=正南，270°=正西

### 规则Z：开机全方位搜索后识别所有目标（复合指令）
当用户指令同时包含「开机」和「识别」（如"开机全方位搜索并识别"、"开机并识别所有目标"），执行以下步骤序列：
```
1. [power_on] → 开机
2. [set_mode(mode=spin)] → 启动全方位搜索（转动模式）
3. [REPEAT get_tracks EVERY 1s UNTIL targets OR timeout(30s)]
   → 轮询目标列表，每秒查一次，最多等30秒
   → 若30秒内无目标：返回「全方位搜索已启动，30秒内未检测到目标，识别任务取消」
   → 若有目标：记录目标列表，进入步骤4
4. 后台发起识别：对所有已起批目标分别调用 [identify_target(target_id=<id>)]
5. [REPEAT get_tracks EVERY 5s UNTIL any(identified_model != null) OR timeout(40s)]
   → 轮询识别结果，每5秒查一次，最多等40秒
   → 若40秒内完成：返回「识别完成：#1→F22 #2→J20 ...」
   → 若超时：返回「部分目标识别超时（40秒），已识别N个，未能完成M个识别」
6. 将识别结果存入 ASYNC_TASKS，前端每2秒轮询，发现后显示气泡通知用户
```, 工具定义, 异常处理原则, 执行任何雷达操作前，必须先成功获取雷达状态。 (+5 more)

### Community 11 - "UsageStats"
Cohesion: 0.23
Nodes (3): 统计 LLM 调用量。     - record(input_tokens, output_tokens, model, command)     - get_, TurnStats, UsageStats

### Community 12 - "Community 12"
Cohesion: 0.33
Nodes (6): BOOTSTRAP 初始化记录, emoji, IDENTITY.md - Radar Brain 身份, 基础信息, 对外呈现, 异常处理

### Community 13 - "Community 13"
Cohesion: 0.4
Nodes (2): 从 plan_config.yaml 加载 system_prompt_template，{step_list} 占位符用 STEP_REGISTRY 替换, 重新构建 system prompt（当 step registry 变化时调用）

### Community 14 - "Community 14"
Cohesion: 0.5
Nodes (2): 调用 LLM 将用户意图拆解成执行计划。         radar_state: 当前雷达状态（用于 LLM 判断是否需要切换模式）         chat, 修正 plan：1) 规范化step_id（用action覆盖placeholder）2) 确保TAS指令包含完整序列。

### Community 15 - "Community 15"
Cohesion: 1.0
Nodes (0): 

### Community 16 - "Community 16"
Cohesion: 1.0
Nodes (0): 

## Knowledge Gaps
- **34 isolated node(s):** `管理中断请求。     - set_abort(scope): 设置中断标记     - check_abort(scope): 检查是否需要中断     -`, `重置中断状态，scope=None 时重置所有`, `直接从skill.py加载tool description，绕过step_registry的短描述`, `从 plan_config.yaml 加载 system_prompt_template，{step_list} 占位符用 STEP_REGISTRY 替换`, `重新构建 system prompt（当 step registry 变化时调用）` (+29 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 15`** (2 nodes): `test_browser.py`, `test()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 16`** (2 nodes): `watchdog.ps1`, `Write-Log()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.