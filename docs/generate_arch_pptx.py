# -*- coding: utf-8 -*-
"""
生成雷达智能脑架构设计 PPTX
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

# 配色
DARK_BLUE = RGBColor(0x1a, 0x23, 0x3c)
MID_BLUE = RGBColor(0x2d, 0x4a, 0x7c)
LIGHT_BLUE = RGBColor(0x4a, 0x90, 0xd9)
ACCENT = RGBColor(0x00, 0xc8, 0xff)
WHITE = RGBColor(0xff, 0xff, 0xff)
LIGHT_GRAY = RGBColor(0xf0, 0xf4, 0xf8)
TEXT_DARK = RGBColor(0x1a, 0x1a, 0x2e)
ORANGE = RGBColor(0xff, 0x7a, 0x00)
GREEN = RGBColor(0x00, 0xb8, 0x6a)

def add_background(slide, color=DARK_BLUE):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color

def add_text_box(slide, text, left, top, width, height,
                 font_size=18, bold=False, color=WHITE,
                 align=PP_ALIGN.LEFT, wrap=True):
    txBox = slide.shapes.add_textbox(Inches(left), Inches(top),
                                      Inches(width), Inches(height))
    tf = txBox.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = "Microsoft YaHei"
    return txBox

def add_rounded_rect(slide, left, top, width, height,
                     fill_color, text, font_size=14, bold=False,
                     text_color=WHITE):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.color.rgb = fill_color
    tf = shape.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = text_color
    run.font.name = "Microsoft YaHei"
    return shape

def add_arrow(slide, left, top, width, height):
    """画一个简单的箭头（用形状模拟）"""
    connector = slide.shapes.add_shape(
        MSO_SHAPE.RIGHT_ARROW,
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    connector.fill.solid()
    connector.fill.fore_color.rgb = ACCENT
    connector.line.color.rgb = ACCENT
    return connector

# ─── Slide 1: 封面 ───────────────────────────────────────────────────────
slide1 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide1)

# 标题
add_text_box(slide1, "雷达智能脑", 1, 1.5, 11, 1.2,
             font_size=56, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
add_text_box(slide1, "Python Agent Core 架构设计", 1, 2.9, 11, 0.8,
             font_size=28, bold=False, color=ACCENT, align=PP_ALIGN.CENTER)

# 分隔线
line = slide1.shapes.add_shape(
    MSO_SHAPE.RECTANGLE,
    Inches(2), Inches(3.9), Inches(9.333), Inches(0.05)
)
line.fill.solid()
line.fill.fore_color.rgb = ACCENT
line.line.fill.background()

add_text_box(slide1, "分层架构 · 模块化设计 · 雷达控制系统", 1, 4.2, 11, 0.6,
             font_size=18, color=WHITE, align=PP_ALIGN.CENTER)
add_text_box(slide1, "2026-04-05", 1, 6.5, 11, 0.5,
             font_size=14, color=LIGHT_BLUE, align=PP_ALIGN.CENTER)

# ─── Slide 2: 整体分层架构 ──────────────────────────────────────────────
slide2 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide2, DARK_BLUE)

add_text_box(slide2, "整体分层架构", 0.3, 0.2, 12, 0.8,
             font_size=32, bold=True, color=WHITE)

# 层定义
layers = [
    ("1", "应用层 Application", "输入处理、输出返回、会话管理", MID_BLUE),
    ("2", "Identity 层", "AI人设、性格、语调（SOUL.md）", RGBColor(0x3d, 0x5a, 0x80)),
    ("3", "Protocol 层", "工作规范、记忆规则、行为准则（AGENTS.md）", RGBColor(0x4a, 0x6f, 0xb5)),
    ("4", "记忆层 Memory", "对话历史、实时状态、雷达状态", RGBColor(0x2e, 0x86, 0xab)),
    ("5", "知识层 Knowledge", "领域知识库（RAG未来可加）", RGBColor(0x27, 0xae, 0x60)),
    ("6", "技能层 Skills", "领域能力封装（雷达/气象/通信/战术）", RGBColor(0x00, 0x9b, 0x7a)),
    ("7", "推理层 Reasoning", "大脑：理解、规划、调度", RGBColor(0xe6, 0x7e, 0x22)),
    ("8", "工具层 Tools", "原子操作：radar_cli、外部API", RGBColor(0xd3, 0x54, 0x19)),
]

for i, (num, name, desc, color) in enumerate(layers):
    y = 1.1 + i * 0.75
    # 编号圆
    circle = slide2.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(0.4), Inches(y + 0.1), Inches(0.45), Inches(0.45)
    )
    circle.fill.solid()
    circle.fill.fore_color.rgb = ACCENT
    circle.line.fill.background()
    tf = circle.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = num
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = DARK_BLUE
    run.font.name = "Microsoft YaHei"

    # 层名
    add_text_box(slide2, name, 1.0, y, 2.5, 0.55,
                 font_size=15, bold=True, color=WHITE)
    # 描述
    add_text_box(slide2, desc, 3.6, y + 0.05, 8.5, 0.55,
                 font_size=13, color=LIGHT_GRAY)

    # 分隔线
    if i < len(layers) - 1:
        sep = slide2.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(0.4), Inches(y + 0.68), Inches(12.3), Inches(0.02)
        )
        sep.fill.solid()
        sep.fill.fore_color.rgb = RGBColor(0x3a, 0x4a, 0x5a)
        sep.line.fill.background()

# 右侧标注
note = slide2.shapes.add_shape(
    MSO_SHAPE.ROUNDED_RECTANGLE,
    Inches(10.8), Inches(6.5), Inches(2.2), Inches(0.7)
)
note.fill.solid()
note.fill.fore_color.rgb = GREEN
note.line.fill.background()
tf = note.text_frame
p = tf.paragraphs[0]
p.alignment = PP_ALIGN.CENTER
run = p.add_run()
run.text = "推理层是大脑"
run.font.size = Pt(12)
run.font.bold = True
run.font.color.rgb = WHITE
run.font.name = "Microsoft YaHei"

# ─── Slide 3: 调用关系图 ────────────────────────────────────────────────
slide3 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide3, DARK_BLUE)

add_text_box(slide3, "分层调用关系", 0.3, 0.2, 12, 0.8,
             font_size=32, bold=True, color=WHITE)
add_text_box(slide3, "推理层在上方协调，其他层在下方执行", 0.3, 0.8, 12, 0.5,
             font_size=16, color=ACCENT)

# 画推理层（顶部大脑）
brain = slide3.shapes.add_shape(
    MSO_SHAPE.ROUNDED_RECTANGLE,
    Inches(4.5), Inches(1.3), Inches(4.3), Inches(0.9)
)
brain.fill.solid()
brain.fill.fore_color.rgb = ORANGE
brain.line.fill.background()
tf = brain.text_frame
p = tf.paragraphs[0]
p.alignment = PP_ALIGN.CENTER
run = p.add_run()
run.text = "推理层 Reasoning（大脑）"
run.font.size = Pt(16)
run.font.bold = True
run.font.color.rgb = WHITE
run.font.name = "Microsoft YaHei"

# 从上往下的箭头
arrow_y = [2.4, 3.5, 4.6, 5.7, 6.8]
labels = ["应用层", "记忆层 / 知识层", "技能层", "工具层", "外部系统"]

for ay, label in zip(arrow_y, labels):
    arr = slide3.shapes.add_shape(
        MSO_SHAPE.DOWN_ARROW,
        Inches(6.3), Inches(ay), Inches(0.7), Inches(0.5)
    )
    arr.fill.solid()
    arr.fill.fore_color.rgb = ACCENT
    arr.line.fill.background()
    add_text_box(slide3, label, 7.2, ay, 3, 0.5,
                 font_size=14, color=WHITE)

# 右侧文字说明
descs = [
    "① 接收用户输入",
    "② 读取记忆/知识",
    "③ 调用 Skill 执行",
    "④ 执行 Tool / CLI",
    "⑤ 返回结果给推理层",
    "⑥ 生成回复返回用户",
]
for i, d in enumerate(descs):
    add_text_box(slide3, d, 0.3, 1.3 + i * 0.7, 3.5, 0.5,
                 font_size=13, color=LIGHT_GRAY)

# ─── Slide 4: 各层详细职责 ──────────────────────────────────────────────
slide4 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide4, DARK_BLUE)

add_text_box(slide4, "各层详细职责", 0.3, 0.2, 12, 0.7,
             font_size=32, bold=True, color=WHITE)

layer_details = [
    ("应用层", "Agent Loop 入口", ["• 接收用户自然语言输入", "• 管理对话轮次", "• 返回最终回复给用户"]),
    ("Identity 层", "我是谁", ["• 加载 SOUL.md 内容", "• 定义AI性格、语调", "• 系统Prompt注入"]),
    ("Protocol 层", "工作规范", ["• 加载 AGENTS.md 规范", "• 记忆规则、行为准则", "• Skill 注册协议"]),
    ("记忆层", "Memory", ["• SQLite 存储对话历史", "• radar_state 状态持久化", "• 短期上下文管理"]),
    ("知识层", "Knowledge（可选）", ["• 领域知识库管理", "• 战术规则文档", "• RAG 未来扩展点"]),
    ("技能层", "Skills", ["• radar_command: 雷达控制", "• weather: 气象信息（未来）", "• 各Skill标准接口"]),
    ("推理层", "Reasoning（核心）", ["• 意图识别 + 规划", "• LLM 调用（Gemma/MiniMax）", "• 协调其他层"]),
    ("工具层", "Tools", ["• radar_cli 执行", "• 外部 API 调用", "• subprocess 管理"]),
]

for i, (layer, sub, items) in enumerate(layer_details):
    col = i % 2
    row = i // 2
    x = 0.3 + col * 6.5
    y = 1.1 + row * 1.55

    box = slide4.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x), Inches(y), Inches(6.2), Inches(1.4)
    )
    box.fill.solid()
    box.fill.fore_color.rgb = MID_BLUE
    box.line.color.rgb = LIGHT_BLUE

    add_text_box(slide4, f"{layer}", x + 0.1, y + 0.05, 2, 0.4,
                 font_size=14, bold=True, color=ACCENT)
    add_text_box(slide4, sub, x + 2.2, y + 0.08, 3.8, 0.35,
                 font_size=11, color=LIGHT_BLUE)
    for j, item in enumerate(items):
        add_text_box(slide4, item, x + 0.15, y + 0.48 + j * 0.3, 5.9, 0.3,
                     font_size=10, color=LIGHT_GRAY)

# ─── Slide 5: Skill 设计 ────────────────────────────────────────────────
slide5 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide5, DARK_BLUE)

add_text_box(slide5, "技能层 Skill 设计", 0.3, 0.2, 12, 0.7,
             font_size=32, bold=True, color=WHITE)

# Skill 标准接口
add_text_box(slide5, "Skill 标准接口", 0.3, 1.0, 5.5, 0.5,
             font_size=18, bold=True, color=ACCENT)

skill_iface = [
    "name: str                    # Skill 名称",
    "description: str              # Skill 描述",
    "get_tools(): list[dict]      # 返回可用工具定义",
    "execute(action, params)      # 执行具体动作",
    "get_state(): dict             # 获取当前状态",
]
for i, line in enumerate(skill_iface):
    add_text_box(slide5, line, 0.4, 1.5 + i * 0.42, 5.8, 0.4,
                  font_size=11, color=LIGHT_GRAY)

# radar_command Skill
box = slide5.shapes.add_shape(
    MSO_SHAPE.ROUNDED_RECTANGLE,
    Inches(6.3), Inches(1.0), Inches(6.5), Inches(5.8)
)
box.fill.solid()
box.fill.fore_color.rgb = RGBColor(0x1a, 0x3a, 0x5c)
box.line.color.rgb = GREEN

add_text_box(slide5, "RadarCommandSkill", 6.4, 1.1, 6.3, 0.5,
             font_size=16, bold=True, color=GREEN)
add_text_box(slide5, "tools:", 6.4, 1.65, 2, 0.4,
             font_size=12, bold=True, color=WHITE)

radar_tools = [
    "set_mode(mode)       设置雷达模式",
    "set_angle(degrees)   设置天线角度",
    "set_sector(start,end) 设置搜索扇区",
    "set_prf(value)       设置 PRF",
    "get_status()         获取雷达状态",
    "get_tracks()         获取跟踪目标",
]
for i, t in enumerate(radar_tools):
    add_text_box(slide5, t, 6.5, 2.1 + i * 0.42, 6, 0.4,
                 font_size=11, color=LIGHT_GRAY)

# ─── Slide 6: 执行流程 ────────────────────────────────────────────────
slide6 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide6, DARK_BLUE)

add_text_box(slide6, "执行流程示例", 0.3, 0.2, 12, 0.7,
             font_size=32, bold=True, color=WHITE)
add_text_box(slide6, '用户：\u201c雷达切换到搜索模式\u201d', 0.3, 0.85, 12, 0.45,
             font_size=15, color=ACCENT)

steps = [
    ("1", "推理层：意图识别", "用户输入 → 判断为 radar_command.set_mode"),
    ("2", "推理层：规划 action", "确定调用 set_mode，参数 mode=search"),
    ("3", "技能层：RadarCommandSkill", "接收 action=set_mode, params={mode:search}"),
    ("4", "工具层：radar_cli", "调用 radar.bat set-mode search"),
    ("5", "radar_cli 执行", "Python radar_simulator.py set-mode search"),
    ("6", "返回结果", "{status:ok, message:Mode set to search}"),
    ("7", "记忆层：更新状态", "radar_state.mode = search"),
    ("8", "推理层：生成回复", "LLM 生成自然语言反馈"),
]

for i, (num, step, detail) in enumerate(steps):
    y = 1.4 + i * 0.72
    # 编号
    n = slide6.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(0.35), Inches(y + 0.08), Inches(0.4), Inches(0.4)
    )
    n.fill.solid()
    n.fill.fore_color.rgb = ACCENT if i % 2 == 0 else ORANGE
    n.line.fill.background()
    tf = n.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = num
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.color.rgb = DARK_BLUE

    add_text_box(slide6, step, 0.9, y, 2.5, 0.55,
                 font_size=13, bold=True, color=WHITE)
    add_text_box(slide6, detail, 3.5, y + 0.05, 9.3, 0.5,
                 font_size=12, color=LIGHT_GRAY)

# ─── Slide 7: 目录结构 ────────────────────────────────────────────────
slide7 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide7, DARK_BLUE)

add_text_box(slide7, "项目目录结构", 0.3, 0.2, 12, 0.7,
             font_size=32, bold=True, color=WHITE)

dirs = [
    "E:\\radar-brain\\",
    "├── agent/                     ← Agent Core 核心代码",
    "│   ├── __init__.py",
    "│   ├── loop.py                ← Agent Loop（主循环）",
    "│   ├── intent.py              ← 意图识别 + Skill 路由",
    "│   ├── llm.py                 ← LLM 接口抽象层",
    "│   ├── tools.py               ← Tool 定义 & 执行器",
    "│   ├── memory.py              ← Memory 存储",
    "│   ├── identity.py            ← Identity 层（SOUL.md）",
    "│   ├── protocol.py            ← Protocol 层（AGENTS.md）",
    "│   ├── knowledge.py            ← 知识层（RAG 未来可加）",
    "│   └── config.py              ← 配置管理",
    "├── skills/                    ← Skill 定义",
    "│   └── radar-command/",
    "│       └── skill.py",
    "├── memories/                   ← Memory 数据库",
    "│   └── conversation.db",
    "├── models/                    ← 模型配置",
    "│   └── provider.py",
    "├── radar_cli/                  ← 已有雷达CLI（保留）",
    "│   └── radar_simulator.py",
    "├── config.yaml",
    "└── run.py",
]

for i, d in enumerate(dirs):
    is_bold = d.startswith("E:\\") or (d.startswith("│") and not d.startswith("│   "))
    add_text_box(slide7, d, 0.5, 1.0 + i * 0.42, 12, 0.4,
                 font_size=12, bold=False, color=LIGHT_BLUE if "──" in d else WHITE)

# ─── Slide 8: 与 OpenClaw 原架构对比 ─────────────────────────────────
slide8 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide8, DARK_BLUE)

add_text_box(slide8, "与 OpenClaw 原架构对比", 0.3, 0.2, 12, 0.7,
             font_size=32, bold=True, color=WHITE)

# 表格头部
headers = ["维度", "OpenClaw 原架构", "Python 新架构"]
col_x = [0.3, 4.0, 8.7]
col_w = [3.5, 4.5, 4.2]

for h, x, w in zip(headers, col_x, col_w):
    box = slide8.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x), Inches(1.0), Inches(w), Inches(0.55)
    )
    box.fill.solid()
    box.fill.fore_color.rgb = MID_BLUE
    box.line.fill.background()
    tf = box.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = h
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = WHITE

rows = [
    ("运行时", "Node.js Gateway (18789端口)", "纯 Python，无额外进程"),
    ("Context限制", "≥16k tokens 硬性限制", "无限制，小模型也能跑"),
    ("模型切换", "频繁切换导致卡死", "自己控制，稳定切换"),
    ("Skill机制", "SKILL.md + exec调bat", "Python 类，函数直接调用"),
    ("Memory", "向量+RAG+SQLite", "SQLite + 文件（轻量）"),
    ("系统开销", "较重（Agent Loop多层）", "轻量，专注核心功能"),
    ("部署难度", "pnpm install 易失败", "pip install + Python 即可"),
]

for i, (dim, old, new) in enumerate(rows):
    y = 1.65 + i * 0.7
    bg_color = RGBColor(0x1a, 0x2a, 0x40) if i % 2 == 0 else RGBColor(0x12, 0x1f, 0x32)

    for x, w, txt, clr in zip(col_x, col_w, [dim, old, new], [ACCENT, LIGHT_GRAY, GREEN]):
        box = slide8.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(x), Inches(y), Inches(w), Inches(0.6)
        )
        box.fill.solid()
        box.fill.fore_color.rgb = bg_color
        box.line.fill.background()
        add_text_box(slide8, txt, x + 0.1, y + 0.1, w - 0.2, 0.45,
                     font_size=11, color=clr)

# ─── Slide 9: 实现计划 ────────────────────────────────────────────────
slide9 = prs.slides.add_slide(prs.slide_layouts[6])
add_background(slide9, DARK_BLUE)

add_text_box(slide9, "实现计划", 0.3, 0.2, 12, 0.7,
             font_size=32, bold=True, color=WHITE)

phases = [
    ("Phase 1", "核心框架", GREEN, [
        "llm.py — Ollama 调用",
        "config.py — 配置加载",
        "tools.py — Tool 执行器骨架",
        "loop.py — Agent Loop 主循环",
    ]),
    ("Phase 2", "Skill 开发", ACCENT, [
        "skills/radar-command/skill.py",
        "radar_cli 直接调用（不用exec）",
        "intent.py — 意图路由",
    ]),
    ("Phase 3", "记忆 + Identity", ORANGE, [
        "memory.py — SQLite 存储",
        "identity.py — SOUL.md 加载",
        "protocol.py — AGENTS.md 加载",
    ]),
    ("Phase 4", "云端支持", LIGHT_BLUE, [
        "MiniMax API 适配器",
        "Ollama / MiniMax 切换逻辑",
    ]),
    ("Phase 5", "知识层（可选）", RGBColor(0x9b, 0x59, 0xb6), [
        "知识库管理模块",
        "RAG 接入点",
    ]),
]

for i, (phase, title, color, items) in enumerate(phases):
    col = i % 3
    row = i // 3
    x = 0.3 + col * 4.3
    y = 1.1 + row * 2.9

    box = slide9.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x), Inches(y), Inches(4.0), Inches(2.7)
    )
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0x15, 0x25, 0x40)
    box.line.color.rgb = color

    # Phase 标签
    lbl = slide9.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x), Inches(y), Inches(1.6), Inches(0.5)
    )
    lbl.fill.solid()
    lbl.fill.fore_color.rgb = color
    lbl.line.fill.background()
    tf = lbl.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = phase
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.color.rgb = WHITE

    add_text_box(slide9, title, x + 0.15, y + 0.6, 3.7, 0.45,
                 font_size=14, bold=True, color=color)

    for j, item in enumerate(items):
        add_text_box(slide9, f"• {item}", x + 0.2, y + 1.15 + j * 0.38, 3.7, 0.38,
                     font_size=11, color=LIGHT_GRAY)

# 保存
output = "E:\\radar-brain\\docs\\radar-brain-architecture.pptx"
prs.save(output)
print(f"PPTX saved: {output}")
