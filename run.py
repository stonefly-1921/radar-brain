# -*- coding: utf-8 -*-
"""
雷达智能脑 - Python Agent Core
入口脚本

用法:
    python run.py              # 交互模式
    python -c "from run import test; test()"  # 测试模式
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent import (
    AgentLoop,
    create_llm_provider,
    get_executor,
    get_memory,
    get_knowledge,
)
from skills.radar_command import skill as radar_skill


def init():
    """初始化 Agent"""
    # 注册 RadarCommandSkill
    executor = get_executor()
    executor.register_skill(radar_skill.RadarCommandSkill())

    # 初始化 Memory（确保目录存在）
    memory = get_memory()

    # 初始化 Knowledge
    knowledge = get_knowledge()

    cfg = create_llm_provider()

    print("[初始化] RadarCommandSkill 已注册")
    print(f"[初始化] LLM Provider: {cfg.get_name()}")
    print(f"[初始化] Memory 数据库: {memory.db_path}")
    print(f"[初始化] 知识库条目: {len(knowledge.entries)}")

    return AgentLoop()


def main():
    """主入口"""
    print("=" * 50)
    print("雷达智能脑 Python Agent Core")
    print("  意图路由 + Memory + Knowledge + Skill")
    print("=" * 50)

    # 初始化
    agent = init()

    print("\n输入 'quit' 退出\n")

    while True:
        try:
            user_input = input("用户: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n退出。")
            break

        if not user_input:
            continue

        if user_input.lower() in ["quit", "exit", "q"]:
            print("退出。")
            break

        try:
            response = agent.run(user_input)
            print(f"\n助手: {response}\n")
        except Exception as e:
            print(f"\n[错误] {str(e)}\n")


def test():
    """快速测试（不启动交互）"""
    agent = init()
    print("\n=== 快速测试 ===")

    tests = [
        "雷达当前状态怎么样？",
        "把雷达切换到搜索模式",
        "天线角度设到120度",
    ]

    for t in tests:
        print(f"\n用户: {t}")
        try:
            r = agent.run(t)
            print(f"助手: {r[:150]}")
        except Exception as e:
            print(f"[错误] {e}")


if __name__ == "__main__":
    main()
