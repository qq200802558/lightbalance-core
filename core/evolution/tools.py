"""进化工具 — 供 LLM 调用的自我进化能力

这些工具需要注入到 Agent 的 tool_defs 中，LLM 决定何时使用。
"""

from ..evolution.diff_sensor import AggregatedDiffSensor
from shared.identity import InstanceIdentity
from shared.dialogue import DialogueChannel, DialogueMessage
from shared.constants import IMMUTABLE_LAWS


def tool_diff_sensor_summary() -> dict:
    """查看当前差分感知状态（各维度的偏差值）"""
    sensor = AggregatedDiffSensor()
    summary = sensor.summary()
    signals = sensor.collect_all()
    data = {
        "summary": summary,
        "signals": [s.to_dict() for s in signals],
        "triggered_count": sum(1 for s in signals if s.triggered),
    }
    return data


def tool_propose_change(
    target_file: str,
    proposed_diff: str,
    evidence: str = "",
    content: str = "",
) -> dict:
    """向对方实例提案代码修改"""
    identity = InstanceIdentity.get()
    if identity.is_standalone:
        return {"status": "skipped", "message": "非双实例模式，跳过提案"}

    channel = DialogueChannel()
    ok = channel.send_proposal(
        content=content or f"提议修改 {target_file}",
        target_file=target_file,
        diff=proposed_diff,
        evidence=evidence,
    )
    return {
        "status": "sent" if ok else "failed",
        "message": "已发送提案到对方实例" if ok else "对方实例不可达",
    }


def tool_self_test() -> dict:
    """运行基本自检：导入 core.llm + core.agent 验证系统完整性"""
    import traceback
    results = []
    modules = [
        "core.llm", "core.agent", "core.tools",
        "core.five_elements", "core.skill_engine",
    ]
    for mod_name in modules:
        try:
            __import__(mod_name)
            results.append({"module": mod_name, "status": "ok"})
        except Exception as e:
            results.append({"module": mod_name, "status": "fail", "error": str(e)})

    identity = InstanceIdentity.get()
    return {
        "instance": identity.me,
        "results": results,
        "all_ok": all(r["status"] == "ok" for r in results),
    }


def tool_request_switch(version: str = "", reason: str = "") -> dict:
    """请求守护程序切换活跃版本"""
    from guardian.launcher import write_request
    write_request({
        "request": "switch_version",
        "target": version,
        "reason": reason,
        "from": InstanceIdentity.get().me,
    })
    return {"status": "requested", "target": version}


def get_evolution_tool_descriptions() -> list:
    """返回进化工具的 OpenAI tool format 定义"""
    return [
        {
            "type": "function",
            "function": {
                "name": "check_diff_sensor",
                "description": "查看当前差分感知状态，了解各维度是否需要进化",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "propose_change",
                "description": "向对方实例提案代码修改（仅在 AB 双实例模式下使用）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target_file": {"type": "string", "description": "目标文件路径（相对于项目根目录）"},
                        "proposed_diff": {"type": "string", "description": "修改内容 diff"},
                        "evidence": {"type": "string", "description": "触发修改的差分证据"},
                        "content": {"type": "string", "description": "提案说明"},
                    },
                    "required": ["target_file", "proposed_diff"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "run_self_test",
                "description": "运行系统自检，验证所有核心模块可正常导入",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
    ]


def get_evolution_tool_handlers() -> dict:
    """返回工具名称到函数的映射"""
    return {
        "check_diff_sensor": tool_diff_sensor_summary,
        "propose_change": tool_propose_change,
        "run_self_test": tool_self_test,
    }
