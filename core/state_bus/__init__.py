"""状态总线 — AI 助手全息状态管理 + HTTP 服务

三层职责：
1. store    — JSON 文件持久化（tasks / events / panels）
2. models   — 数据模型
3. server   — HTTP API 服务器
"""
from .store import StateStore
from .models import Task, Event, Panel
from .tasks import TaskManager
from .events import EventBuffer
from .panels import PanelRegistry
from .server import start_server

__all__ = [
    "StateStore", "Task", "Event", "Panel",
    "TaskManager", "EventBuffer", "PanelRegistry", "start_server",
]
