"""长任务规划 - 多步骤自主执行的计划数据模型"""


class PlanStep:
    """单个计划步骤"""
    def __init__(self, index: int, title: str):
        self.index = index
        self.title = title
        self.status = "pending"  # pending / running / completed / failed

    def to_dict(self):
        return {"index": self.index, "title": self.title, "status": self.status}


class PlanSession:
    """计划会话 - 跟踪多步骤任务进度"""

    def __init__(self, goal: str, steps: list):
        self.goal = goal
        self.steps = [PlanStep(i, s) for i, s in enumerate(steps)]
        self.log = []
        if self.steps:
            self.steps[0].status = "running"

    def complete_current(self, summary: str):
        """标记当前步骤为完成，推进到下一步"""
        idx = self._running_idx()
        if idx < len(self.steps):
            self.steps[idx].status = "completed"
            self.log.append(f"步骤{idx+1}: {summary}")
        next_idx = idx + 1
        if next_idx < len(self.steps):
            self.steps[next_idx].status = "running"

    def _running_idx(self) -> int:
        for i, s in enumerate(self.steps):
            if s.status == "running":
                return i
        return len(self.steps)

    def is_complete(self) -> bool:
        return all(s.status in ("completed", "failed") for s in self.steps)

    def progress_text(self) -> str:
        """格式化为 LLM 可读的进度文本"""
        done = sum(1 for s in self.steps if s.status in ("completed", "failed"))
        total = len(self.steps)
        lines = [
            f"📋 当前工作计划（{done}/{total}）",
            f"目标: {self.goal}",
        ]
        for s in self.steps:
            icon = {"completed": "✅", "running": "▶", "failed": "❌", "pending": "○"}.get(s.status, "○")
            lines.append(f"  {icon} 步骤{s.index+1}: {s.title}")
        if self.log:
            lines.append(f"  执行记录: {' | '.join(self.log[-3:])}")
        return "\n".join(lines)


# ── 模块级活跃会话（供 plan_tools 访问） ──
_active_session = None


def get_active_session():
    return _active_session


def set_active_session(session):
    global _active_session
    _active_session = session
