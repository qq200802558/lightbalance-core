"""数据模型 — dataclass 定义"""
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime


@dataclass
class TaskStep:
    id: int
    name: str
    status: str = "waiting"  # waiting / running / done / failed
    output: str = ""


@dataclass
class Task:
    id: str
    goal: str
    status: str = "pending"  # pending / running / paused / done / failed
    progress: int = 0
    created_at: str = ""
    updated_at: str = ""
    current_step: int = 0
    steps: list = field(default_factory=list)
    process_id: Optional[int] = None
    output_file: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.updated_at:
            self.updated_at = self.created_at


@dataclass
class Event:
    time: str
    type: str  # task_create / step_done / task_done / tool_call / error
    task: str = ""
    detail: str = ""


@dataclass
class Panel:
    id: str
    name: str
    file: str  # HTML 组件文件名
    visible: bool = True
    collapsed: bool = False
    width: int = 1  # CSS Grid 占位列数


def to_dict(obj):
    """dataclass → dict，递归处理嵌套"""
    return asdict(obj)
