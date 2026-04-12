"""
agent/tools/radar/
└── Skill（雷达command）
    ├── Skill/       ← 自然语言理解、路由、任务规划
    └── Tools/       ← 雷达操控动作实现（事件驱动）
          ├── monitor.py     # 常驻监控线程，轮询状态，触发事件
          ├── state_cache.py # 状态缓存 + diff
          ├── registry.py    # 事件 → 回调 注册表
          └── actions/
              ├── on_batch.py      # 目标起批 → 自动识别
              ├── on_new_target.py # 发现新目标 → 通知
              ├── on_identify.py   # 识别完成 → 上报
              └── on_target_lost.py # 目标消批 → 通知
"""
from .monitor import start, stop, get_monitor
from .registry import REGISTRY

__all__ = ["start", "stop", "get_monitor", "REGISTRY"]


def install_actions():
    """加载所有 action 并注册到事件表"""
    from .actions import on_batch, on_new_target, on_identify, on_target_lost
    on_batch.register()
    on_new_target.register()
    on_identify.register()
    on_target_lost.register()
