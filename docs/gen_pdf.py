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

def do_text(pdf, t, size=10, color=(60,60,80)):
    pdf.set_font("sim", size=size)
    pdf.set_text_color(*color)
    pdf.cell(0, 6, t)
    pdf.ln(7)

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
pdf.cell(0, 6, "2026-04-05", align="C")

# ===== SLIDE 2: Layers =====
pdf.add_page()
do_title(pdf, "一、分层架构总览")

layers_data = [
    ("1","应用层 Application","输入处理、输出返回、会话管理"),
    ("2","Identity 层","AI人设、性格、语调（SOUL.md）"),
    ("3","Protocol 层","工作规范、记忆规则、行为准则（AGENTS.md）"),
    ("4","记忆层 Memory","对话历史、实时状态、雷达状态"),
    ("5","知识层 Knowledge","领域知识库（RAG未来可加）"),
    ("6","技能层 Skills","领域能力封装（雷达/气象/通信/战术）"),
    ("7","推理层 Reasoning","大脑：理解、规划、调度"),
    ("8","工具层 Tools","原子操作：radar_cli、外部API"),
]

for i,(num,name,desc) in enumerate(layers_data):
    y = 28 + i * 19
    pdf.set_font("sim", size=13)
    pdf.set_text_color(0,100,180)
    pdf.text(12, y+5, "(" + num + ") " + name)
    pdf.set_font("sim", size=10)
    pdf.set_text_color(80,80,100)
    pdf.text(65, y+5, desc)

pdf.ln(5)
pdf.set_font("sim", size=11)
pdf.set_text_color(0,150,100)
pdf.cell(0, 8, "推理层是核心大脑，位于最上方协调调度其他所有层")

# ===== SLIDE 3: Relationships =====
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
    "② 读取记忆层 / 知识层",
    "③ 调用技能层 Skill",
    "④ Skill 执行 Tool",
    "⑤ Tool 调用外部系统（radar_cli）",
    "⑥ 结果层层返回",
    "⑦ 推理层生成最终回复",
]
for item in call_items:
    pdf.set_font("sim", size=11)
    pdf.set_text_color(0,100,150)
    pdf.cell(0, 7, item)
    pdf.ln(9)

# ===== SLIDE 4: Responsibilities =====
pdf.add_page()
do_title(pdf, "三、各层详细职责")

details = [
    ("应用层","Agent Loop 入口","接收用户自然语言输入，管理对话轮次，返回最终回复"),
    ("Identity 层","我是谁","加载 SOUL.md，定义AI性格、语调，系统Prompt注入"),
    ("Protocol 层","工作规范","加载 AGENTS.md，记忆规则、行为准则，Skill注册协议"),
    ("记忆层","Memory","SQLite存储对话历史，radar_state状态持久化，短期上下文管理"),
    ("知识层","Knowledge（可选）","领域知识库管理，战术规则文档，RAG未来扩展点"),
    ("技能层","Skills","radar_command雷达控制，weather气象信息，各Skill标准接口"),
    ("推理层","Reasoning（核心）","意图识别+规划，LLM调用Gemma/MiniMax，协调其他层"),
    ("工具层","Tools","radar_cli执行，外部API调用，subprocess管理"),
]

for i,(layer,sub,detail) in enumerate(details):
    y = 28 + i * 20
    pdf.set_fill_color(235,242,250)
    pdf.rect(10, y, 190, 18, style="FD")
    pdf.set_font("sim", size=12)
    pdf.set_text_color(0,100,180)
    pdf.text(12, y+6, layer)
    pdf.set_font("sim", size=9)
    pdf.set_text_color(0,150,100)
    pdf.text(12, y+12, sub)
    pdf.set_font("sim", size=9)
    pdf.set_text_color(80,80,100)
    pdf.text(65, y+12, detail)

# ===== SLIDE 5: Skill Design =====
pdf.add_page()
do_title(pdf, "四、技能层 Skill 设计")

pdf.set_font("sim", size=12)
pdf.set_text_color(0,100,180)
pdf.cell(0, 8, "Skill 标准接口")
pdf.ln(10)

pdf.set_font("sim", size=10)
pdf.set_text_color(60,60,80)
skill_iface = [
    "name: str               Skill 名称",
    "description: str         Skill 描述",
    "get_tools(): list[dict]  返回可用工具定义",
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

# ===== SLIDE 6: Execution Flow =====
pdf.add_page()
do_title(pdf, "五、执行流程示例")

pdf.set_font("sim", size=10)
pdf.set_text_color(80,80,80)
pdf.cell(0, 7, '用户输入："雷达切换到搜索模式"')
pdf.ln(12)

steps = [
    ("1","推理层：意图识别","用户输入 → 判断为 radar_command.set_mode"),
    ("2","推理层：规划 action","确定调用 set_mode，参数 mode=search"),
    ("3","技能层：RadarCommandSkill","接收 action=set_mode, params={mode:search}"),
    ("4","工具层：radar_cli","调用 radar_simulator.py set-mode search"),
    ("5","radar_cli 执行","radar_simulator.set_mode(search) → {status:ok}"),
    ("6","返回结果","{status:ok, message:Mode set to search}"),
    ("7","记忆层：更新状态","radar_state.mode = search"),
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

# ===== SLIDE 7: Directory =====
pdf.add_page()
do_title(pdf, "六、项目目录结构")

pdf.set_font("sim", size=9)
pdf.set_text_color(50,120,180)
dirs = [
    "E:\\radar-brain\\",
    "|",
    "+-- agent/                     <- Agent Core 核心代码",
    "|   +-- __init__.py",
    "|   +-- loop.py                <- Agent Loop（主循环）",
    "|   +-- intent.py              <- 意图识别 + Skill 路由",
    "|   +-- llm.py                 <- LLM 接口抽象层",
    "|   +-- tools.py               <- Tool 定义 & 执行器",
    "|   +-- memory.py              <- Memory 存储",
    "|   +-- identity.py            <- Identity 层（SOUL.md）",
    "|   +-- protocol.py            <- Protocol 层（AGENTS.md）",
    "|   +-- knowledge.py            <- 知识层（RAG 未来可加）",
    "|   +-- config.py              <- 配置管理",
    "|",
    "+-- skills/                    <- Skill 定义",
    "|   +-- radar-command/",
    "|       +-- skill.py",
    "|",
    "+-- memories/                   <- Memory 数据库",
    "|   +-- conversation.db",
    "|",
    "+-- models/                    <- 模型配置",
    "|   +-- provider.py",
    "|",
    "+-- radar_cli/                  <- 已有雷达CLI（保留）",
    "|   +-- radar_simulator.py",
    "|",
    "+-- docs/",
    "+-- config.yaml",
    "+-- run.py",
]
for line in dirs:
    pdf.cell(0, 5, line)
    pdf.ln(5)

# ===== SLIDE 8: Comparison =====
pdf.add_page()
do_title(pdf, "七、与 OpenClaw 原架构对比")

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
    ("Skill机制","SKILL.md + exec调bat","Python 类，函数直接调用"),
    ("Memory","向量+RAG+SQLite","SQLite + 文件（轻量）"),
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

# ===== SLIDE 9: Plan =====
pdf.add_page()
do_title(pdf, "八、实现计划")

phases = [
    ("Phase 1","核心框架",["llm.py - Ollama调用","config.py - 配置加载","tools.py - Tool执行器","loop.py - Agent Loop主循环"],(0,180,100)),
    ("Phase 2","Skill开发",["skills/radar-command/skill.py","radar_cli直接调用（不用exec）","intent.py - 意图路由"],(0,150,220)),
    ("Phase 3","记忆+Identity",["memory.py - SQLite存储","identity.py - SOUL.md加载","protocol.py - AGENTS.md加载"],(230,150,0)),
    ("Phase 4","云端支持",["MiniMax API 适配器","Ollama/MiniMax 切换逻辑"],(100,100,200)),
    ("Phase 5","知识层（可选）",["知识库管理模块","RAG 接入点"],(150,80,180)),
]

x_positions = [10,50,90,130,170]
for (phase,title,items,color),x in zip(phases,x_positions):
    y = 30
    pdf.set_fill_color(color[0]//3, color[1]//3, color[2]//3)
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

output = "E:\\radar-brain\\docs\\radar-brain-architecture.pdf"
pdf.output(output)
print("PDF saved:", output)
