"""代码审核 — 修改前检查：文件名、行数、核心契约、回滚预案"""

import os
from .constants import IMMUTABLE_LAWS

CORE_MODULES = [
    "core/five_elements/",
    "core/llm.py",
    "core/agent/",
]

AMPLITUDE_LIMIT = 20


def is_core_file(filepath: str) -> bool:
    """判断是否为核心模块文件"""
    normalised = filepath.replace("\\", "/")
    for prefix in CORE_MODULES:
        if normalised.startswith(prefix) or normalised.startswith("releases/" + prefix):
            return True
    return False


class ReviewError(Exception):
    pass


def check_amplitude(diff_lines: list[str]) -> list[str]:
    """检查修改幅度（不超过 AMPLITUDE_LIMIT 连续行）"""
    warnings = []
    added = [l for l in diff_lines if l.startswith("+") and not l.startswith("+++")]
    removed = [l for l in diff_lines if l.startswith("-") and not l.startswith("---")]

    if len(added) > AMPLITUDE_LIMIT:
        warnings.append(
            f"新增 {len(added)} 行，超过限制 {AMPLITUDE_LIMIT} 行。建议拆分修改。"
        )
    if len(removed) > AMPLITUDE_LIMIT:
        warnings.append(
            f"删除 {len(removed)} 行，超过限制 {AMPLITUDE_LIMIT} 行。建议拆分修改。"
        )
    return warnings


def check_immutable_rules(code: str) -> list[str]:
    """检查修改是否违反 7 条不可变法则"""
    warnings = []
    if "exec(" in code or "eval(" in code:
        warnings.append(IMMUTABLE_LAWS["never_exec"])
    if "__import__('os').system" in code or "os.system(" in code:
        warnings.append("禁止动态执行系统命令: os.system()")
    return warnings


def check_self_modify(modifier_id: str, target_path: str) -> list[str]:
    """检查实例是否试图修改自己的代码"""
    warnings = []
    if modifier_id == "standalone":
        return warnings
    releases_prefix = f"releases{os.sep}{modifier_id}"
    if releases_prefix in target_path:
        warnings.append(
            f"实例 {modifier_id} 试图修改自己 ({releases_prefix})，"
            f"违反了 {IMMUTABLE_LAWS['never_self_modify']}"
        )
    return warnings


def generate_rollback_plan(original_content: str, target_path: str) -> str:
    """生成回滚命令（写入 guardian/request.json）"""
    rollback = {
        "action": "rollback",
        "target": target_path,
        "backup": f"data/rollback/{os.path.basename(target_path)}.{int(__import__('time').time())}.bak",
    }
    os.makedirs(os.path.dirname(rollback["backup"]), exist_ok=True)
    with open(rollback["backup"], "w", encoding="utf-8") as f:
        f.write(original_content)
    return rollback["backup"]


def review_modification(
    modifier_id: str,
    target_path: str,
    original_code: str,
    new_code: str,
    diff_lines: list[str],
    is_proposal: bool = False,
) -> dict:
    """完整审核流水线"""
    issues = []
    warnings = []

    warnings.extend(check_amplitude(diff_lines))
    warnings.extend(check_immutable_rules(new_code))
    warnings.extend(check_self_modify(modifier_id, target_path))

    backup_path = ""
    if not is_proposal:
        backup_path = generate_rollback_plan(original_code, target_path)

    return {
        "passed": len(warnings) == 0,
        "issues": issues,
        "warnings": warnings,
        "backup_path": backup_path,
        "is_core": is_core_file(target_path),
        "needs_ab_mode": is_core_file(target_path) and modifier_id != "standalone",
    }
