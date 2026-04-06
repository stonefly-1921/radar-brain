---
name: radar-command
description: >
  雷达指挥控制。当用户描述雷达任务目标、询问雷达状态、
  下达雷达操作指令、协调多雷达协同时触发。
  触发场景包括：目标探测、搜索区设置、天线控制、
  跟踪模式切换、雷达状态查询、多雷达协同。
---

# 雷达指挥控制 Skill

## 工具调用方式

通过 exec 工具执行 Windows 命令：

```
工作目录: E:\radar-brain
命令: E:\radar-brain\radar.bat <命令> [参数]
```

## 支持的命令

### 模式切换
```
E:\radar-brain\radar.bat set-mode search
E:\radar-brain\radar.bat set-mode track
E:\radar-brain\radar.bat set-mode sleep
```
成功响应示例: `{"status": "ok", "mode": "search", "message": "Mode set to search"}`

### 天线控制
```
E:\radar-brain\radar.bat set-angle 45
E:\radar-brain\radar.bat stop
```
成功响应示例: `{"status": "ok", "angle": 45.0}`

### 搜索扇区
```
E:\radar-brain\radar.bat set-sector 30 120
```
成功响应示例: `{"status": "ok", "sector": "30-120"}`

### PRF 控制
```
E:\radar-brain\radar.bat set-prf 2000
```
成功响应示例: `{"status": "ok", "prf": 2000}`

### 状态查询
```
E:\radar-brain\radar.bat get-status
```
成功响应示例:
```json
{
  "status": "ok",
  "mode": "search",
  "antenna_angle": 45.0,
  "antenna_moving": false,
  "scan_sector": "30-120",
  "prf": 2000,
  "power_on": true,
  "track_count": 3,
  "timestamp": 1775317533
}
```

### 目标列表查询
```
E:\radar-brain\radar.bat get-tracks
```
成功响应示例:
```json
{
  "status": "ok",
  "count": 3,
  "tracks": [
    {"id": 1, "range_km": 128.7, "azimuth_deg": 31.9, "elevation_deg": 16.9, "speed_kmh": 291.8, "confidence": 0.79, "track_type": "aircraft"},
    {"id": 2, "range_km": 33.6, "azimuth_deg": 52.8, "elevation_deg": 12.0, "speed_kmh": 587.6, "confidence": 0.87, "track_type": "drone"}
  ],
  "timestamp": 1775317533
}
```

## 执行流程

1. **解析意图** — 从用户描述中提取雷达操作类型（模式切换/天线控制/查询等）
2. **选择命令** — 根据操作类型选择对应 radar.bat 命令
3. **提取参数** — 提取具体数值（角度、扇区、PRF 等）
4. **执行调用** — 用 exec 工具执行命令
5. **解析响应** — 解析 JSON 结果，检查 status 字段
6. **生成反馈** — 将结果转化为自然语言告诉用户

## 错误处理

如果返回 `"status": "error"`：
- 检查错误信息字段 `message`
- 向用户报告具体错误原因
- 不要自行猜测参数，必要时询问用户

## 自然语言映射示例

| 用户说 | 应执行的命令 |
|--------|------------|
| "雷达切换到搜索模式" | `radar.bat set-mode search` |
| "天线转向正北" | `radar.bat set-angle 0` |
| "设置30到120度扇区扫描" | `radar.bat set-sector 30 120` |
| "当前雷达状态" | `radar.bat get-status` |
| "显示所有跟踪目标" | `radar.bat get-tracks` |
| "提高PRF到2000" | `radar.bat set-prf 2000` |

## 状态记忆

每次雷达操作后，将当前状态（模式、天线角度、跟踪目标数）记入 memory，以便后续查询历史。
