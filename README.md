# 雷达智能脑 - Radar Brain

基于 OpenClaw 的智能雷达控制系统。

## 项目结构

```
E:\radar-brain\
├── radar.bat              ← Windows 一键调用入口
├── radar_cli\
│   └── radar_simulator.py ← 雷达 CLI 适配层（当前为模拟版）
├── skills\
│   └── radar-command\
│       └── SKILL.md       ← 雷达指挥 Skill
└── docs\
    └── plans\             ← 设计文档
```

## 安装

```bash
# 只需要 Python 3.8+
python --version
```

## 验证 CLI 可用

```cmd
E:\radar-brain\radar.bat get-status
E:\radar-brain\radar.bat set-mode search
E:\radar-brain\radar.bat get-tracks
```

## 当前状态

| 组件 | 状态 |
|------|------|
| OpenClaw Gateway | ✅ 运行中（18789端口） |
| radar-command Skill | ✅ 已加载 |
| Python CLI | ✅ 模拟版可用 |
| 真实雷达对接 | 🔜 待接入 |

## 雷达命令

```bash
radar set-mode search|track|sleep
radar set-angle <度数>
radar stop
radar set-sector <起始> <结束>
radar set-prf <值>
radar get-status
radar get-tracks
```

## 下一步

1. 雷达真实程序到位后，替换 `radar_simulator.py` 中的函数实现
2. 扩展 Skill 支持更多战术逻辑
3. 添加 Memory 存储战场态势
4. 开发多 Agent 协同
