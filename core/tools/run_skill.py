"""run_skill 工具 — AI 通过此工具调用本地预装技能

技能系统说明：
- 技能定义在 skills/*.skill.json 中（AI 可读可用 edit_file 修改）
- skills/index.json 维护索引（AI 每次对话自动获知）
- 每个技能独立文件，执行出错只影响当前技能
- 技能可以组合多个工具调用链，也可以执行 Python 代码
"""

from core.skill_engine import execute_skill
from core.tools import register_tool


def run_skill(name: str, inputs: dict = None) -> str:
    """调用本地预装技能，按技能定义自动执行步骤序列

    参数:
        name: 技能名称，对应 skills/index.json 中的 name 字段
        inputs: 可选，按 input_schema 传入的输入参数
    """
    return execute_skill(name, inputs)


register_tool("run_skill", "调用本地预装技能（工具链或代码片段），按名称自动执行", {
    "type": "object",
    "properties": {
        "name": {
            "type": "string",
            "description": "技能名称，如 self_check",
        },
        "inputs": {
            "type": "object",
            "description": "可选：按技能 input_schema 传入的参数",
            "additionalProperties": True,
        },
    },
    "required": ["name"],
})
