"""计划管理工具 - LLM 通过此工具管理多步骤工作计划

这些工具的职责：
- start_plan: LLM 制定计划，进入计划模式
- complete_step: LLM 标记步骤完成
- complete_plan: LLM 结束计划，返回摘要

数据由 core/long_task 中的 PlanSession 管理。
同时也写入状态总线，供 UI 面板实时展示。
"""

from core.tools import register_tool
from core.long_task import set_active_session, get_active_session, PlanSession

# 状态总线同步（惰性导入，避免循环依赖）
_state_bus = None
def _get_state_bus():
    global _state_bus
    if _state_bus is None:
        try:
            from core.state_bus import StateStore, TaskManager, EventBuffer
            _store = StateStore()
            _state_bus = (TaskManager(_store), EventBuffer(_store))
        except Exception:
            _state_bus = (None, None)
    return _state_bus


def start_plan(goal: str, steps: list) -> str:
    """开始一个多步骤工作计划"""
    session = PlanSession(goal, steps)
    set_active_session(session)
    count = len(steps)

    # 同步到状态总线
    tm, ev = _get_state_bus()
    if tm:
        t = tm.create(goal, [{"name": s} for s in steps])
        tm.update(t.id, status="running", progress=0)
        if ev:
            ev.push("task_create", goal, f"共 {count} 步")

    return f"✅ 已创建工作计划: {goal}（共 {count} 步）\n\n{session.progress_text()}"


def complete_step(summary: str) -> str:
    """标记当前步骤完成，推进到下一步"""
    session = get_active_session()
    if not session:
        return "❌ 没有活跃的工作计划，请先调用 start_plan。"
    session.complete_current(summary)
    if session.is_complete():
        # 同步到状态总线
        tm, ev = _get_state_bus()
        if tm and ev:
            tasks = tm.list_all()
            for t in tasks:
                if t.status == "running":
                    t = tm.advance_step(t.id, summary)
                    if t and t.status == "done":
                        ev.push("task_done", t.goal, summary)
        return f"✅ 全部步骤已完成！\n\n{session.progress_text()}"
    
    # 同步到状态总线
    tm, ev = _get_state_bus()
    if tm:
        tasks = tm.list_all()
        for t in tasks:
            if t.status == "running":
                tm.advance_step(t.id, summary)
                if ev:
                    ev.push("step_done", t.goal, summary)
    
    return f"✅ 步骤已完成\n\n{session.progress_text()}"


def complete_plan(summary: str) -> str:
    """结束工作计划，返回摘要给用户"""
    session = get_active_session()
    if not session:
        return "❌ 没有活跃的工作计划。"
    done = sum(1 for s in session.steps if s.status == "completed")
    total = len(session.steps)
    text = session.progress_text()
    set_active_session(None)

    # 同步到状态总线
    tm, ev = _get_state_bus()
    if tm and ev:
        tasks = tm.list_all()
        for t in tasks:
            if t.status == "running":
                tm.update(t.id, status="done", progress=100)
                ev.push("task_done", t.goal, summary)

    return f"🏁 工作计划执行完毕（{done}/{total}）\n\n{text}\n\n**执行摘要**:\n{summary}"


def cancel_task(task_id: str) -> str:
    """取消指定任务"""
    tm, ev = _get_state_bus()
    if not tm:
        return "❌ 状态总线未就绪"
    t = tm.cancel(task_id)
    if not t:
        return f"❌ 任务不存在: {task_id}"
    if ev:
        ev.push("task_cancel", t.goal, "用户取消")
    return f"✅ 已取消任务: {t.goal}"


def remove_task(task_id: str) -> str:
    """删除指定任务"""
    tm, ev = _get_state_bus()
    if not tm:
        return "❌ 状态总线未就绪"
    goal = ""
    t = tm.get(task_id)
    if t:
        goal = t.goal
    ok = tm.remove(task_id)
    if not ok:
        return f"❌ 任务不存在: {task_id}"
    if ev:
        ev.push("task_remove", goal, "任务已删除")
    return f"✅ 已删除任务: {goal or task_id}"


def clear_tasks() -> str:
    """清除所有任务"""
    tm, ev = _get_state_bus()
    if not tm:
        return "❌ 状态总线未就绪"
    count = tm.clear_all()
    if ev:
        ev.push("tasks_clear", "", f"已清除 {count} 个任务")
    return f"✅ 已清除 {count} 个任务"


# ── 注册为动态工具 ──

register_tool("start_plan", 
    "开始一个多步骤工作计划。当你需要完成一个包含多个步骤的任务时（如修改多个代码文件、执行多项操作），"
    "调用此工具创建计划。创建后你可以自主执行所有步骤，无需等待用户确认。",
    {
        "type": "object",
        "properties": {
            "goal": {
                "type": "string",
                "description": "工作计划的目标描述，明确说明要做什么",
            },
            "steps": {
                "type": "array",
                "items": {"type": "string"},
                "description": "执行步骤列表，按顺序排列。每个步骤描述具体做什么",
            },
        },
        "required": ["goal", "steps"],
    },
)

register_tool("complete_step",
    "完成当前步骤并推进到下一步。每完成一个修改或操作步骤后调用，系统会自动记录进度。",
    {
        "type": "object",
        "properties": {
            "summary": {
                "type": "string",
                "description": "当前步骤的执行摘要，说明做了什么、结果如何",
            },
        },
        "required": ["summary"],
    },
)

register_tool("complete_plan",
    "结束整个工作计划，返回执行摘要给用户。所有步骤都完成后调用。",
    {
        "type": "object",
        "properties": {
            "summary": {
                "type": "string",
                "description": "整个计划的执行摘要，包括做了什么、修改了哪些文件、最终结果",
            },
        },
        "required": ["summary"],
    },
)

register_tool("cancel_task",
    "取消一个正在运行的任务，标记为已取消。适合用户说'取消这个任务'或任务卡住时调用。",
    {
        "type": "object",
        "properties": {
            "task_id": {
                "type": "string",
                "description": "要取消的任务 ID（如 task_1234567890）",
            },
        },
        "required": ["task_id"],
    },
)

register_tool("remove_task",
    "删除一个任务记录。注意：此操作不可恢复，通常应在确认后执行。",
    {
        "type": "object",
        "properties": {
            "task_id": {
                "type": "string",
                "description": "要删除的任务 ID",
            },
        },
        "required": ["task_id"],
    },
)

register_tool("clear_tasks",
    "清除所有任务记录。注意：此操作不可恢复，清除前最好先列出任务让用户确认。",
    {
        "type": "object",
        "properties": {},
        "required": [],
    },
)
