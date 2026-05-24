"""工作计划管理器 - 加载/保存工作计划，注入到 Agent 上下文"""

import os
import json
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANS_DIR = os.path.join(ROOT, "plans")
CURRENT_PLAN_FILE = os.path.join(PLANS_DIR, "current_plan.json")
PLAN_HISTORY_DIR = os.path.join(PLANS_DIR, "history")


def ensure_dirs():
    """确保目录存在"""
    os.makedirs(PLANS_DIR, exist_ok=True)
    os.makedirs(PLAN_HISTORY_DIR, exist_ok=True)


def load_current_plan() -> dict:
    """加载当前工作计划，若不存在返回空计划"""
    ensure_dirs()
    if not os.path.isfile(CURRENT_PLAN_FILE):
        return {"plan_id": None, "name": "无工作计划", "status": "idle", "tasks": []}
    try:
        with open(CURRENT_PLAN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"plan_id": None, "name": f"计划读取失败: {e}", "status": "error", "tasks": []}


def save_current_plan(plan: dict):
    """保存当前工作计划"""
    ensure_dirs()
    with open(CURRENT_PLAN_FILE, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)


def archive_current_plan():
    """将当前工作计划存档（完成或替换时调用）"""
    ensure_dirs()
    plan = load_current_plan()
    if plan.get("plan_id"):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        plan_id = plan["plan_id"]
        archive_name = f"{timestamp}_{plan_id}.json"
        archive_path = os.path.join(PLAN_HISTORY_DIR, archive_name)
        with open(archive_path, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
    # 清空当前计划
    empty = {"plan_id": None, "name": "无工作计划", "status": "idle", "tasks": []}
    save_current_plan(empty)


def get_current_task(plan: dict = None) -> dict:
    """获取当前正在执行的任务"""
    if plan is None:
        plan = load_current_plan()
    tasks = plan.get("tasks", [])
    idx = plan.get("current_task_index", 0)
    if 0 <= idx < len(tasks):
        return tasks[idx]
    return {"id": None, "name": "所有任务已完成", "status": "completed"}


def advance_task(plan: dict = None):
    """将当前任务标记为完成，推进到下一个任务"""
    if plan is None:
        plan = load_current_plan()
    tasks = plan.get("tasks", [])
    idx = plan.get("current_task_index", 0)

    if 0 <= idx < len(tasks):
        tasks[idx]["status"] = "completed"
        tasks[idx]["completed_at"] = datetime.now().isoformat()

    # 推进到下一个
    next_idx = idx + 1
    if next_idx < len(tasks):
        tasks[next_idx]["status"] = "in_progress"
        plan["current_task_index"] = next_idx
    else:
        plan["status"] = "completed"
        plan["completed_at"] = datetime.now().isoformat()

    save_current_plan(plan)
    return plan


def format_plan_for_prompt(plan: dict = None) -> str:
    """将工作计划格式化为 system prompt 可读的文本"""
    if plan is None:
        plan = load_current_plan()

    if not plan.get("plan_id"):
        return ""

    lines = []
    lines.append(f"\n\n【当前工作计划】{plan['name']} (ID: {plan['plan_id']}, 状态: {plan['status']})")
    lines.append("")

    tasks = plan.get("tasks", [])
    current_idx = plan.get("current_task_index", 0)

    for i, task in enumerate(tasks):
        prefix = "  "
        if i == current_idx and task.get("status") != "completed":
            prefix = "▶ "
        elif task.get("status") == "completed":
            prefix = "✅ "
        elif task.get("status") == "failed":
            prefix = "❌ "
        else:
            prefix = "⏳ "

        lines.append(f"{prefix}[{task['id']}] {task['name']}")
        if task.get("notes"):
            lines.append(f"    备注: {task['notes']}")

    return "\n".join(lines)
