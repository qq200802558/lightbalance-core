"""信息素数据结构 - 五层闭环的标准通信格式

信息素（Pheromone）是五层之间传递的标准数据结构，
代表全域环境信号、事件、任务在系统内的流动形态。
"""

from dataclasses import dataclass, field
from typing import Any, Optional, Dict, List
from datetime import datetime
from enum import Enum
import uuid


class SignalType(Enum):
    USER_TEXT = "user_text"
    USER_VOICE = "user_voice"
    USER_ACTION = "user_action"
    HARDWARE_SENSOR = "hardware_sensor"
    SYSTEM_STATUS = "system_status"
    NETWORK_DATA = "network_data"
    MEMORY_RECALL = "memory_recall"
    INTERNAL_EVENT = "internal_event"


class Priority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3
    CRITICAL = 4


@dataclass
class Pheromone:
    """信息素数据结构 - 五层闭环的唯一通信格式"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    source: str = ""
    source_type: SignalType = SignalType.USER_TEXT
    content: Any = None

    priority: Priority = Priority.NORMAL
    tags: List[str] = field(default_factory=list)

    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.source:
            self.source = "unknown"

    def with_priority(self, priority: Priority) -> "Pheromone":
        self.priority = priority
        return self

    def add_tag(self, tag: str) -> "Pheromone":
        if tag not in self.tags:
            self.tags.append(tag)
        return self

    def set_metadata(self, key: str, value: Any) -> "Pheromone":
        self.metadata[key] = value
        return self


@dataclass
class Task:
    """任务数据结构 - 由处理中枢生成"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    description: str = ""
    task_type: str = "general"

    priority: Priority = Priority.NORMAL
    status: str = "pending"

    requires_heavy_reasoning: bool = False
    requires_tool: bool = False
    tool_name: Optional[str] = None
    tool_params: Dict[str, Any] = field(default_factory=dict)

    result: Any = None
    error: Optional[str] = None

    metadata: Dict[str, Any] = field(default_factory=dict)

    execution_time: Optional[float] = None
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class ActionResult:
    """动作执行结果"""
    task_id: str
    success: bool
    result: Any = None
    error: Optional[str] = None
    execution_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LoopRecord:
    """一轮完整闭环的记录"""
    loop_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    started_at: str = field(default_factory=lambda: datetime.now().isoformat())
    ended_at: Optional[str] = None

    input_pheromones: List[Pheromone] = field(default_factory=list)
    tasks: List[Task] = field(default_factory=list)
    actions: List[ActionResult] = field(default_factory=list)
    outputs: List[Any] = field(default_factory=list)

    final_state: str = "unknown"
    self_reflection: Optional[str] = None

    def complete(self, state: str = "completed"):
        self.ended_at = datetime.now().isoformat()
        self.final_state = state
