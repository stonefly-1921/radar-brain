# -*- coding: utf-8 -*-
from fpdf import FPDF

class ARCH(FPDF):
    def header(self):
        pass
    def footer(self):
        self.set_y(-15)
        self.set_font("sim", size=9)
        self.set_text_color(120,120,120)
        self.cell(0, 10, "- " + str(self.page_no()) + " -", align="C")

pdf = ARCH(orientation="P", unit="mm", format="A4")
pdf.add_font("sim", fname="C:\\Windows\\Fonts\\simsun.ttc")
pdf.set_auto_page_break(auto=True, margin=20)

def do_title(pdf, t):
    pdf.set_font("sim", size=18)
    pdf.set_text_color(30,35,60)
    pdf.set_y(8)
    pdf.cell(0, 12, t)
    pdf.ln(15)

# ===== SLIDE 1: Cover =====
pdf.add_page()
pdf.ln(45)
pdf.set_font("sim", size=32)
pdf.set_text_color(30,35,60)
pdf.cell(0, 15, "雷达智能脑", align="C")
pdf.ln(18)
pdf.set_font("sim", size=20)
pdf.set_text_color(0,150,200)
pdf.cell(0, 10, "Python Agent Core 架构设计", align="C")
pdf.ln(20)
pdf.set_draw_color(0,150,200)
pdf.set_line_width(0.5)
pdf.line(50, pdf.get_y(), 160, pdf.get_y())
pdf.ln(10)
pdf.set_font("sim", size=12)
pdf.set_text_color(100,100,120)
pdf.cell(0, 8, "分层架构 · 模块化设计 · 雷达控制系统", align="C")
pdf.ln(50)
pdf.set_font("sim", size=10)
pdf.cell(0, 6, "2026-04-05  |  v2.0", align="C")

# ===== SLIDE 2: 分层架构 =====
pdf.add_page()
do_title(pdf, "一、分层架构总览")

layers_data = [
    ("1","应用层 Application","输入处理、输出返回、会话管理"),
    ("2","记忆层 Memory","对话历史、实时状态、Identity、Protocol、领域知识"),
    ("3","知识层 Knowledge","领域知识库（RAG 预留接口，暂不实现）"),
    ("4","技能层 Skills","领域能力封装（雷达/气象/通信/战术）"),
    ("5","推理层 Reasoning","大脑：理解、规划、调度"),
    ("6","工具层 Tools","原子操作：radar_cli、外部API"),
]

for i,(num,name,desc) in enumerate(layers_data):
    y = 28 + i * 22
    pdf.set_font("sim", size=13)
    pdf.set_text_color(0,100,180)
    pdf.text(12, y+5, "(" + num + ") " + name)
    pdf.set_font("sim", size=10)
    pdf.set_text_color(80,80,100)
    pdf.text(68, y+5, desc)
    pdf.ln(2)

pdf.ln(5)
pdf.set_font("sim", size=11)
pdf.set_text_color(0,150,100)
pdf.cell(0, 8, "推理层是大脑，位于最上方协调调度其他所有层")

# ===== SLIDE 3: 调用关系 =====
pdf.add_page()
do_title(pdf, "二、分层调用关系")

pdf.set_font("sim", size=11)
pdf.set_text_color(60,60,80)
pdf.multi_cell(0, 7,
    "推理层（大脑）位于最上方，俯瞰并协调其他所有层。\n"
    "其他各层在下方执行，各自只关心自己的职责。\n\n"
    "数据流向：从上往下调用，从下往上返回结果。"
)
pdf.ln(8)

call_items = [
    "① 接收用户输入",
    "② 从记忆层读取上下文（对话+状态+Identity+Protocol）",
    "③ 如需领域知识，从知识层查询（RAG 预留）",
    "④ 调用技能层 Skill",
    "⑤ Skill 执行 Tool",
    "⑥ Tool 调用外部系统（radar_cli）",
    "⑦ 结果层层返回",
    "⑧ 推理层生成最终回复",
]
for item in call_items:
    pdf.set_font("sim", size=11)
    pdf.set_text_color(0,100,150)
    pdf.cell(0, 7, item)
    pdf.ln(9)

# ===== SLIDE 4: 记忆层详解 =====
pdf.add_page()
do_title(pdf, "三、记忆层 Memory 详解")

pdf.set_font("sim", size=12)
pdf.set_text_color(0,100,180)
pdf.cell(0, 8, "Memory = Agent 的完整记忆存储")
pdf.ln(12)

memory_items = [
    ("对话历史","conversation.db","SQLite 存储对话记录，支持检索"),
    ("雷达状态","radar_state.json","实时参数：模式、天线角度、扇区、PRF、跟踪目标"),
    ("Identity","SOUL.md 加载后存入","AI 人设：性格、语调、行事风格"),
    ("Protocol","AGENTS.md 加载后存入","工作规范：记忆规则、行为准则、Skill 注册协议"),
    ("领域知识","结构化存储（暂不实现）","Radar 手册、战术规则，未来可升级为 RAG"),
]

for i,(name,source,desc) in enumerate(memory_items):
    y = 30 + i * 22
    pdf.set_fill_color(235,242,250)
    pdf.rect(10, y, 190, 20, style="FD")
    pdf.set_font("sim", size=12)
    pdf.set_text_color(0,100,180)
    pdf.text(12, y+6, name)
    pdf.set_font("sim", size=9)
    pdf.set_text_color(0,150,100)
    pdf.text(12, y+12, source)
    pdf.set_font("sim", size=9)
    pdf.set_text_color(80,80,100)
    pdf.text(65, y+12, desc)

pdf.ln(5)
pdf.set_font("sim", size=10)
pdf.set_text_color(230,150,0)
pdf.cell(0, 7, '关键：推理层从 Memory 统一读取，不区分“这是对话”“这是身份”')

# ===== SLIDE 5: 知识层 =====
pdf.add_page()
do_title(pdf, "四、知识层 Knowledge（RAG 预留）")

pdf.set_font("sim", size=11)
pdf.set_text_color(60,60,80)
pdf.multi_cell(0, 7,
    "知识层用于存储和检索 Radar 领域知识，\n"
    "如：操作手册、战术规则、设备参数等。\n\n"
    "初期：结构化存储，直接加载到 Memory\n"
    "未来升级：接入 RAG，向量检索"
)
pdf.ln(10)

pdf.set_font("sim", size=12)
pdf.set_text_color(0,100,180)
pdf.cell(0, 8, "RAG 升级路径（预留接口）")
pdf.ln(12)

rag_steps = [
    ("阶段一（当前）","知识以结构化方式存入 Memory，推理层直接读取，无需检索"),
    ("阶段二（未来）","知识导入向量数据库（Chroma / FAISS）"),
    ("阶段三（未来）","接入 Embedding 模型，构建 RAG Pipeline"),
    ("阶段四（未来）","推理层按需查询知识层，结果注入上下文"),
]

for i,(phase,desc) in enumerate(rag_steps):
    y = 52 + i * 18
    pdf.set_font("sim", size=10)
    pdf.set_text_color(0,150,100)
    pdf.text(12, y, phase + "：")
    pdf.set_font("sim", size=10)
    pdf.set_text_color(80,80,100)
    pdf.text(45, y, desc)

pdf.ln(5)
pdf.set_fill_color(255,245,230)
pdf.rect(10, pdf.get_y()+5, 190, 22, style="FD")
pdf.set_font("sim", size=10)
pdf.set_text_color(180,100,0)
pdf.text(14, pdf.get_y()+12, "预留接口设计：")
pdf.set_font("sim", size=9)
pdf.set_text_color(100,80,60)
pdf.text(14, pdf.get_y()+19, "class KnowledgeLayer: query(query_str) -> list[Doc]  # RAG 查询接口")

# ===== SLIDE 6: Skill 设计 =====
pdf.add_page()
do_title(pdf, "五、技能层 Skill 设计")

pdf.set_font("sim", size=12)
pdf.set_text_color(0,100,180)
pdf.cell(0, 8, "Skill 标准接口")
pdf.ln(10)

pdf.set_font("sim", size=10)
pdf.set_text_color(60,60,80)
skill_iface = [
    "name: str               Skill 名称",
    "description: str         Skill 描述",
    "get_tools(): list[dict]  返回可用工具定义（供 LLM 理解）",
    "execute(action, params)   执行具体动作",
    "get_state(): dict        获取当前状态",
]
for line in skill_iface:
    pdf.cell(0, 6, line)
    pdf.ln(7)

pdf.ln(5)
pdf.set_font("sim", size=12)
pdf.set_text_color(0,180,100)
pdf.cell(0, 8, "RadarCommandSkill 工具列表")
pdf.ln(10)

pdf.set_font("sim", size=10)
pdf.set_text_color(80,80,100)
radar_tools = [
    "set_mode(mode)          设置雷达模式（search/track/sleep）",
    "set_angle(degrees)      设置天线角度（0-360度）",
    "set_sector(start,end)   设置搜索扇区",
    "set_prf(value)          设置 PRF（脉冲重复频率）",
    "get_status()            获取雷达完整状态",
    "get_tracks()            获取当前跟踪目标列表",
]
for t in radar_tools:
    pdf.cell(0, 6, t)
    pdf.ln(7)

# ===== SLIDE 7: 执行流程 =====
pdf.add_page()
do_title(pdf, "六、执行流程示例")

pdf.set_font("sim", size=10)
pdf.set_text_color(80,80,80)
pdf.cell(0, 7, '用户输入："雷达切换到搜索模式"')
pdf.ln(12)

steps = [
    ("1","推理层：意图识别","用户输入 → 判断为 radar_command.set_mode"),
    ("2","推理层：规划 action","确定调用 set_mode，参数 mode=search"),
    ("3","记忆层：读取状态","查询 radar_state，确认当前模式"),
    ("4","技能层：RadarCommandSkill","接收 action=set_mode, params={mode:search}"),
    ("5","工具层：radar_cli","调用 radar_simulator.py set-mode search"),
    ("6","radar_cli 执行","radar_simulator.set_mode(search) → {status:ok}"),
    ("7","记忆层：更新状态","radar_state.mode = search，写入 Memory"),
    ("8","推理层：生成回复","\"已将雷达切换到搜索模式\""),
]

for num,step,detail in steps:
    pdf.set_font("sim", size=10)
    pdf.set_text_color(0,150,200)
    pdf.text(12, pdf.get_y()+5, "(" + num + ") " + step)
    pdf.set_font("sim", size=9)
    pdf.set_text_color(100,100,120)
    pdf.text(60, pdf.get_y()+5, detail)
    pdf.ln(14)

# ===== SLIDE 8: 目录结构 =====
pdf.add_page()
do_title(pdf, "七、项目目录结构")

dirs = [
    "E:\\radar-brain\\",
    "|",
    "+-- agent/                     <- Agent Core 核心代码",
    "|   +-- __init__.py",
    "|   +-- loop.py                <- Agent Loop（主循环）",
    "|   +-- intent.py              <- 意图识别 + Skill 路由",
    "|   +-- llm.py                 <- LLM 接口抽象层（Ollama/MiniMax）",
    "|   +-- tools.py               <- Tool 定义 & 执行器",
    "|   +-- memory.py              <- 记忆层（对话+状态+Identity+Protocol）",
    "|   +-- knowledge.py            <- 知识层（RAG 预留接口）",
    "|   +-- config.py              <- 配置管理",
    "|",
    "+-- skills/                    <- Skill 定义",
    "|   +-- radar-command/",
    "|       +-- skill.py",
    "|",
    "+-- memories/                   <- Memory 存储",
    "|   +-- conversation.db",
    "|   +-- radar_state.json",
    "|   +-- identity.json           <- SOUL.md 加载后存入",
    "|   +-- protocol.json           <- AGENTS.md 加载后存入",
    "|",
    "+-- radar_cli/                  <- 已有雷达CLI（保留）",
    "|   +-- radar_simulator.py",
    "|",
    "+-- docs/",
    "+-- config.yaml",
    "+-- run.py",
]

pdf.set_font("sim", size=9)
pdf.set_text_color(50,120,180)
for line in dirs:
    pdf.cell(0, 5, line)
    pdf.ln(5)

# ===== SLIDE 9: 对比 =====
pdf.add_page()
do_title(pdf, "八、与 OpenClaw 原架构对比")

headers = ["维度","OpenClaw 原架构","Python 新架构"]
col_w = [30,80,75]
pdf.set_font("sim", size=10)
pdf.set_fill_color(30,50,90)
pdf.set_text_color(255,255,255)
for h,w in zip(headers,col_w):
    pdf.cell(w, 8, h, fill=True, align="C")
pdf.ln(9)

rows = [
    ("运行时","Node.js Gateway (18789端口)","纯 Python，无额外进程"),
    ("Context限制",">=16k tokens 硬性限制","无限制，小模型也能跑"),
    ("模型切换","频繁切换导致卡死","自己控制，稳定切换"),
    ("记忆","向量+RAG+SQLite","SQLite + 文件（轻量），Identity/Protocol 统一存储"),
    ("知识","无独立层","独立知识层，RAG 预留接口"),
    ("Skill机制","SKILL.md + exec调bat","Python 类，函数直接调用"),
    ("系统开销","较重（多层抽象）","轻量，专注核心功能"),
    ("部署难度","pnpm install 易失败","pip install + Python 即可"),
]

for i,(dim,old,new) in enumerate(rows):
    fill = (240,245,255) if i%2==0 else (255,255,255)
    pdf.set_fill_color(*fill)
    pdf.set_font("sim", size=9)
    pdf.set_text_color(0,130,200)
    pdf.cell(col_w[0], 7, dim, fill=True)
    pdf.set_text_color(100,100,100)
    pdf.cell(col_w[1], 7, old, fill=True)
    pdf.set_text_color(0,150,100)
    pdf.cell(col_w[2], 7, new, fill=True)
    pdf.ln(8)

# ===== SLIDE 10: 实现计划 =====
pdf.add_page()
do_title(pdf, "九、实现计划")

phases = [
    ("Phase 1","核心框架",["llm.py - Ollama调用","config.py - 配置加载","tools.py - Tool执行器","loop.py - Agent Loop主循环"],(0,180,100)),
    ("Phase 2","记忆层",["memory.py - SQLite对话历史","radar_state 状态持久化","identity.json / protocol.json 加载"],(0,150,220)),
    ("Phase 3","Skill开发",["skills/radar-command/skill.py","radar_cli直接调用（不用exec）","intent.py - 意图路由"],(230,150,0)),
    ("Phase 4","知识层",["knowledge.py 骨架（预留RAG接口）","领域知识存储结构设计","暂不实现RAG"],(100,100,200)),
    ("Phase 5","云端支持",["MiniMax API 适配器","Ollama/MiniMax 切换逻辑"],(150,80,180)),
]

x_positions = [10,50,90,130,170]
for (phase,title,items,color),x in zip(phases,x_positions):
    y = 30
    c = (color[0]//3, color[1]//3, color[2]//3)
    pdf.set_fill_color(*c)
    pdf.rect(x, y, 38, 8, style="F")
    pdf.set_font("sim", size=9)
    pdf.set_text_color(255,255,255)
    pdf.text(x+2, y+5.5, phase)
    pdf.set_font("sim", size=10)
    pdf.set_text_color(color[0], color[1], color[2])
    pdf.text(x, y+14, title)
    pdf.set_font("sim", size=8)
    pdf.set_text_color(80,80,100)
    for j,item in enumerate(items):
        pdf.text(x, y+22+j*6, ". " + item)

output = "E:\\radar-brain\\docs\\radar-brain-architecture-v2.pdf"
pdf.output(output)
print("PDF saved:", output)
