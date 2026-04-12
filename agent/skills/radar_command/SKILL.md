---
name: radar_command
description: 雷达智能脑控制指令系统。处理开关机、模式切换、天线指向、搜索区、TAS跟踪、目标识别、目标查询等雷达控制指令。
---

# 雷达智能脑 - 指令系统

## 铁律（最高优先级，LLM 必须遵守）

> **执行任何雷达操作前，必须先成功获取雷达状态。**
> - 调用 get_radar_status 或 get_state_snapshot 获取 power / mode
> - 若无法获取状态，所有操作一律拒绝
> - 雷达未开机时，拒绝执行除「开机」外的任何指令

> **回复格式铁律：回复用户时，禁止输出 Python dict 格式如 `{'message': '...'}`、`{'success': True, 'output': '...'}` 等内部数据结构。只输出纯自然语言，例如：「共找到3个目标：\n  #1 方位45°距离200km高度10km」。不要出现任何 `{}`、`'output'`、`'success'`、`message`、`error` 等程序字段名。

## 工具执行结果的回复规范
调用工具后，回复用户时必须：
1. 只提取 `output` 字段的自然语言内容进行回复
2. 禁止把 `{"success": ..., "output": ..., "data": ...}` 这类原始返回结构直接暴露给用户
3. 禁止在回复中出现 `{}`、`'success'`、`'output'`、`message`、`error` 等程序字段名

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
执行条件：雷达已开机、停转模式
参数：target_id (1-10), data_rate (1/5/10Hz, 默认1)
前置条件：
- **不需要目标识别**！只要目标已起批（tracked=True）即可接入TAS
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

### 规则5：定方位监视
当用户指令包含"定方位"、"固定方位"、"指向方位"或"在方位X度"时（X为数字），执行以下步骤：
```
1. [get_radar_status] → 获取当前工作模式
2. IF mode == "spin"（转动模式）
   THEN [set_mode(mode=stop)] → 先切换为停转模式
3. [set_steer(azimuth=<用户指定方位>, elevation=0)]
```
**重要**：转动模式（spin）下无法调整天线指向，必须先切停转才能执行定方位。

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
```
**异步结果格式**：`{"success": true, "identified": ["#1→F22", "#3→J20"], "count": 2, "timeout": false}`
**超时格式**：`{"success": false, "identified": ["#1→F22"], "count": 1, "timeout_targets": [2, 3], "message": "目标#2、#3识别超时（40秒）"}`

## 异常处理原则

每条指令执行后必须给用户明确的自然语言反馈：
- 成功 → "[操作]成功：[具体结果]"
- 失败 → "[操作]失败：[具体原因]"

禁止：静默执行不反馈 / 笼统说"失败"不给原因 / 堆砌原始数据

---

## Preprocess 规则（自然语言直接路由，不走 LLM）

以下句式直接在 SKILL 层拦截调工具，不经过 LLM 解析，确保响应可靠：

### 方位筛选类（拦截后调 filter_targets）
- `"北偏东\s*(\d+(?:\.\d+)?)\s*度\s*以[内外]'` → filter_targets(azimuth_lo=0, azimuth_hi=X)
- `"北偏西\s*(\d+(?:\.\d+)?)\s*度\s*以[内外]'` → filter_targets(azimuth_lo=360-X, azimuth_hi=360)
- `"南偏东\s*(\d+(?:\.\d+)?)\s*度\s*以[内外]'` → filter_targets(azimuth_lo=180, azimuth_hi=180+X)
- `"南偏西\s*(\d+(?:\.\d+)?)\s*度\s*以[内外]'` → filter_targets(azimuth_lo=180-X, azimuth_hi=180)

### 组合条件筛选类
- `"(\d+(?:\.\d+)?)\s*公里\s*以[上下内外][^\\d]*?(\d+(?:\.\d+)?)\s*公里\s*以[内外]'` → filter_targets(min_altitude_km=X, max_distance_km=Y)（具体参数由算法从上下文推断：第一个"X公里以上"为高度，第二个"Y公里以内"为距离）

### 状态查询类（拦截后调 get_tracks）
- `"目前起批几个"` → get_tracks
- `"目前有几批"` → get_tracks
- `"起批了吗"` → get_tracks
- `"现在有哪些目标"` → get_tracks
- `"当前目标列表"` → get_tracks
- `"目标数量"` → get_tracks
- `"有几批目标"` → get_tracks
- `"现在跟踪了"` → get_tracks

### 重点关注监控类
- `"重点关注第[一二三四]象限"` → filter_targets(quadrant=N, tracked=True)，返回："已进入第N象限持续关注状态，有目标起批立即通报"
- `"持续关注第[一二三四]象限"` → 同上
- `"监控第[一二三四]象限"` → 同上

---

## Preprocess Handlers（注册到公共层的预处理函数）

以下函数在 agent_loop.py 中注册并执行，所有项目特定逻辑均不在公共层硬编码：

| handler | 作用 |
|---------|------|
| `azimuth_compass` | 处理北偏东/北偏西/南偏东/南偏西 → filter_targets |
| `combo_height_distance` | 处理"X公里以上、距离Y公里以内" → filter_targets |
| `monitor_quadrant` | 处理"重点关注第N象限" → filter_targets + 友好提示 |

---

---

---

## Routing Rules

> 所有路由逻辑在此声明，不在 orchestrator.py 或 plan_config.yaml 中硬编码。

### 直接执行关键词（单项直接调工具）

当消息**只含**以下词（且不含其他 LLM 域词）时，拦截后调工具：
关机, 全方位, 转动, 停转, 雷达状态

> 注意："开机" 单独出现时走 LLM plan；"开机" + "全方位搜索/转动/识别" 等组合时走 LLM 编排。

### LLM编排触发条件

当消息**同时满足**以下任意一行中所有关键词时，路由到 LLM 编排：

开机, 识别
开机, 全方位搜索
开机, 全方位警戒
开机, 转动
开机, 跟踪
开机, TAS
关机, 识别
全方位搜索, 识别
全方位警戒, 识别
全方位搜索, 跟踪
全方位警戒, 跟踪
全方位搜索, 上报
全方位警戒, 上报
转动, 识别
转动, 跟踪
转动, 上报
停转, 识别
停转, 跟踪
停转, 上报
识别, 跟踪
识别, 上报
识别, 多目标
识别, 全部目标
识别, 所有目标
跟踪, 上报
跟踪, TAS
TAS, 上报
TAS, 多目标
TAS, 全部目标
TAS, 所有目标
方位识别, 方位
方位跟踪, 方位
方位全方位, 方位
方位转动, 方位
方位TAS, 方位
方位开机, 方位

### 事件驱动规则（Tools层，monitor线程触发）

以下事件由 `tools/radar/monitor.py` 监控线程触发，不走 LLM 编排：

| 事件 | 触发条件 | 响应动作 |
|------|----------|---------|
| `target_batched` | 目标新起批（tracked=True） | 自动发起识别（`on_batch.py`） |
| `target_identified` | 目标识别完成（identified_model 有值） | 飞书卡片上报识别结果（`on_identify.py`） |
| `target_new` | 首次发现目标（新出现） | 飞书卡片报新目标方位距离（`on_new_target.py`） |
| `target_lost` | 目标消批（从跟踪列表消失） | 飞书卡片报目标丢失（`on_target_lost.py`） |

> **架构说明**：LLM 只负责任务级编排，快速状态响应由 monitor 线程通过事件驱动完成，不阻塞主对话路径。
