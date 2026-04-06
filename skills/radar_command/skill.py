# -*- coding: utf-8 -*-
"""
RadarCommandSkill
雷达控制 Skill（进程内共享内存版本）
"""
import sys
import os
import json

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from agent.tools import Skill, ToolResult
from agent.memory import get_memory

# 直接 import 同进程的 radar_simulator（共享内存）
from radar_cli.radar_simulator import get_radar_instance


VALID_MODES = ["search", "track", "sleep"]


class RadarCommandSkill(Skill):
    """
    雷达控制 Skill
    进程内直接调用 radar_simulator，无文件 I/O，实时航迹零延迟
    """

    @property
    def name(self) -> str:
        return "radar_command"

    @property
    def description(self) -> str:
        return "雷达控制系统，用于设置雷达工作模式、天线角度、搜索扇区等参数"

    def get_tools(self) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "set_mode",
                    "description": "设置雷达工作模式",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "mode": {
                                "type": "string",
                                "enum": VALID_MODES,
                                "description": "工作模式：search（搜索）、track（跟踪）、sleep（休眠）",
                            }
                        },
                        "required": ["mode"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "set_angle",
                    "description": "设置天线方位角",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "degrees": {
                                "type": "number",
                                "minimum": 0,
                                "maximum": 360,
                                "description": "方位角（0-360度）",
                            }
                        },
                        "required": ["degrees"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "set_sector",
                    "description": "设置搜索扇区",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "start": {
                                "type": "number",
                                "minimum": 0,
                                "maximum": 360,
                                "description": "扇区起始角度（度）",
                            },
                            "end": {
                                "type": "number",
                                "minimum": 0,
                                "maximum": 360,
                                "description": "扇区结束角度（度）",
                            },
                        },
                        "required": ["start", "end"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "set_prf",
                    "description": "设置脉冲重复频率（PRF）",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "value": {
                                "type": "number",
                                "minimum": 100,
                                "maximum": 10000,
                                "description": "PRF 值（Hz）",
                            }
                        },
                        "required": ["value"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_status",
                    "description": "获取雷达完整状态",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_tracks",
                    "description": "获取当前跟踪的目标列表",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                    },
                },
            },
        ]

    def execute(self, action: str, params: dict, context: dict) -> ToolResult:
        """执行雷达控制命令（进程内直接调用）"""
        radar = get_radar_instance()
        memory = get_memory()

        try:
            if action == "set_mode":
                result = radar.set_mode(params.get("mode"))
                if result.get("status") == "ok":
                    memory.update_state(mode=result["mode"])
                return self._result_to_tool_result(result)

            elif action == "set_angle":
                result = radar.set_angle(params.get("degrees"))
                if result.get("status") == "ok":
                    memory.update_state(angle=result["angle"])
                return self._result_to_tool_result(result)

            elif action == "set_sector":
                start = params.get("start")
                end = params.get("end")
                result = radar.set_sector(start, end)
                if result.get("status") == "ok":
                    memory.update_state(sector_start=start, sector_end=end)
                return self._result_to_tool_result(result)

            elif action == "set_prf":
                result = radar.set_prf(params.get("value"))
                if result.get("status") == "ok":
                    memory.update_state(prf=result["prf"])
                return self._result_to_tool_result(result)

            elif action == "get_status":
                result = radar.get_status()
                # 同步到 Memory
                state = radar.to_dict()
                memory.set_state(state)
                return self._result_to_tool_result(result)

            elif action == "get_tracks":
                result = radar.get_tracks()
                # 同步航迹到 Memory
                memory.update_state(tracks=result.get("tracks", []))
                return self._result_to_tool_result(result)

            else:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Unknown action: {action}",
                )

        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"RadarCommandSkill 执行错误: {str(e)}",
            )

    def _result_to_tool_result(self, result: dict) -> ToolResult:
        """将 radar_simulator 的返回转换为 ToolResult"""
        status = result.get("status", "error")
        if status == "ok":
            output = json.dumps(result, ensure_ascii=False, indent=2)
            return ToolResult(success=True, output=output)
        else:
            return ToolResult(
                success=False,
                output="",
                error=result.get("message", "Unknown error"),
            )

    def get_state(self) -> dict:
        """获取当前雷达状态"""
        radar = get_radar_instance()
        return radar.to_dict()
