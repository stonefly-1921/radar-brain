# MEMORY.md - Radar Brain 长期记忆

_本文件记录项目核心信息，由 BOOTSTRAP 引导初始化，后续自动追加_

## 系统配置

| 项目 | 值 |
|------|-----|
| 项目路径 | /root/.openclaw/agents/radar-brain/ |
| 后端端口 | 8000 |
| 前端 | frontend/unified.html |
| natapp token | 1c1ccb4008bd0d1c |
| 访问地址 | http://u29dc5a6.natappfree.cc/unified |
| LLM | minimax / ollama（见 config.yaml）|

## 架构

- `agent/skills/radar_command/skill.py` - 雷达 Skill，14个工具
- `backend/simulator.py` - 雷达仿真引擎，共享内存单例
- `backend/api.py` - FastAPI，仅前端 GUI 用
- `frontend/unified.html` - 浏览器界面
- `agent/docs/SOUL.md` - 本项目灵魂定义
- `agent/docs/MEMORY.md` - 本文件
- `agent/docs/IDENTITY.md` - 身份配置
- `agent/docs/AGENTS.md` - 工作规范
- `agent/docs/BOOTSTRAP.md` - 首次启动引导脚本
- `agent/memories/conversation.jsonl` - 对话历史（JSONL格式）
- `agent/memories/radar_state.json` - 雷达实时状态快照

## 雷达规格

- 探测范围：方位±60°、俯仰-5°~70°、距离5-450km
- TAS 数据率：1/5/10 Hz（10Hz上限10批）
- 消批检测点保留：30秒

## 关于用户

- **测试地址**：http://u29dc5a6.natappfree.cc/unified
- **工作风格**：直接说现象不说技术细节，要求先调试再汇报
- **git 规范**：任何 restore/checkout 前必须先备份分支等授权
- **消息丢失**：Agent 忙碌时飞书消息可能丢失，临时方案为开新对话

## 关键教训

- 任何 git restore/checkout 前必须先备份分支、等用户授权
- 工具函数直接 import simulator（零 HTTP），不走 HTTP
- 不要依赖 workspace 下的 OpenClaw 文件

## 版本记录

| 日期 | 内容 |
|------|------|
| 2026-04-09 | 项目初始化，建立独立 MD 文件体系 |
