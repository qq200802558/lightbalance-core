"""技能执行：替换变量、执行步骤、递增频率"""
import os
import json
from .schema import validate_against_schema, _log_contract_violation
from .store import _load_skill, list_skills, SKILLS_DIR


def _substitute_vars(value, inputs: dict):
    if isinstance(value, str):
        for k, v in (inputs or {}).items():
            placeholder = "{" + k + "}"
            if placeholder in value:
                value = value.replace(placeholder, str(v))
        return value
    elif isinstance(value, dict):
        return {k: _substitute_vars(v, inputs) for k, v in value.items()}
    elif isinstance(value, list):
        return [_substitute_vars(v, inputs) for v in value]
    return value


def _increment_frequency(name: str):
    try:
        index_path = os.path.join(SKILLS_DIR, "index.json")
        with open(index_path, "r", encoding="utf-8") as f:
            index = json.load(f)
        for sk in index.get("skills", []):
            if sk["name"] == name:
                sk["frequency"] = sk.get("frequency", 0) + 1
                break
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def execute_skill(name: str, inputs: dict = None) -> str:
    skill = _load_skill(name)
    if skill is None:
        return f"❌ 未知技能: {name}。可用技能: {', '.join(s['name'] for s in list_skills())}"
    if "error" in skill:
        return f"❌ {skill['error']}"
    steps = skill.get("steps", [])
    if not steps:
        return f"⚠️ 技能「{name}」没有定义执行步骤"
    from core.tools import execute_tool

    input_schema = skill.get("input_schema")
    if input_schema and inputs is not None:
        input_errors = validate_against_schema(inputs, input_schema)
        if input_errors:
            detail = "; ".join(input_errors)
            _log_contract_violation(name, "input", detail)
            return f"❌ 技能「{name}」输入校验失败: {detail}"

    results = []
    total = len(steps)
    for i, step in enumerate(steps, 1):
        tool_name = step.get("tool", "")
        args = _substitute_vars(step.get("args", {}), inputs or {})
        try:
            result = execute_tool(tool_name, args)
            results.append(f"[步骤 {i}/{total}] 执行 {tool_name}: ✅ 成功")
        except Exception as e:
            results.append(f"[步骤 {i}/{total}] 执行 {tool_name}: ❌ 失败 - {e}")

    output_schema = skill.get("output_schema")
    full_report = f"✅ 技能「{name}」执行完成 ({len(results)} 步骤)\n" + "\n".join(results)
    if output_schema:
        output_value = {"report": full_report}
        output_errors = validate_against_schema(output_value, output_schema)
        if output_errors:
            _log_contract_violation(name, "output", "; ".join(output_errors))
    _increment_frequency(name)
    return full_report
