"""衡天专用工具 — 确认、记忆、经验等扩展能力"""

import json
import os
from datetime import datetime
from core.tools import register_tool


def confirm_action(prompt: str) -> str:
    """在执行关键操作前请求用户确认

    当 LLM 判断某个操作可能有风险（删除文件、覆写配置、安装软件等），
    调用此工具向用户发起确认。用户确认后方可继续执行。

    参数:
        prompt: 向用户展示的确认问题
    """
    return f"⚠️ 需要你的确认：{prompt}\n请回复「确认」或「继续」以执行，回复「取消」以跳过。"


def save_experience(topic: str, summary: str) -> str:
    """保存经验教训到本地记忆库

    当 LLM 在任务中发现了有效的方法、踩过的坑、或总结出的最佳实践，
    调用此工具保存，下次遇到类似情况时可以读取参考。

    参数:
        topic: 经验主题（如 "WSL2 部署常见问题"）
        summary: 经验总结内容，描述做了什么、什么有效、什么不可行
    """
    try:
        mem_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "memory",
        )
        os.makedirs(mem_dir, exist_ok=True)
        exp_file = os.path.join(mem_dir, "experiences.json")

        if os.path.exists(exp_file):
            with open(exp_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = {"experiences": []}

        entry = {
            "topic": topic,
            "summary": summary,
            "saved_at": datetime.now().isoformat(),
        }
        data["experiences"].append(entry)

        with open(exp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return f"✅ 已保存经验：{topic}"
    except Exception as e:
        return f"❌ 保存失败：{e}"


register_tool(
    "confirm_action",
    "在执行关键操作前请求用户确认。当需要删除文件、覆写配置、安装软件等风险操作时调用，等待用户确认后再继续。",
    {
        "type": "object",
        "properties": {
            "prompt": {
                "type": "string",
                "description": "向用户展示的确认问题，清晰说明要做什么以及风险",
            },
        },
        "required": ["prompt"],
    },
)

register_tool(
    "save_experience",
    "保存经验教训到本地记忆库。当你在任务中发现了有效方法或踩过坑时，保存下来供后续参考。",
    {
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "description": "经验主题，简短概括（如 'WSL 部署问题'）",
            },
            "summary": {
                "type": "string",
                "description": "经验总结内容，说明做了什么、什么有效、什么不可行",
            },
        },
        "required": ["topic", "summary"],
    },
)
