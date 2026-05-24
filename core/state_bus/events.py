"""事件缓冲 — 环形缓冲区，保留最近 N 条"""
from datetime import datetime
from .store import StateStore
from .models import Event, to_dict

MAX_EVENTS = 50


class EventBuffer:
    def __init__(self, store: StateStore):
        self._store = store

    def push(self, type: str, task: str = "", detail: str = "") -> Event:
        ev = Event(
            time=datetime.now().strftime("%H:%M:%S"),
            type=type, task=task, detail=detail,
        )
        events = self._store.load("events", [])
        events.append(to_dict(ev))
        # 环形裁剪
        if len(events) > MAX_EVENTS:
            events = events[-MAX_EVENTS:]
        self._store.save("events", events)
        return ev

    def recent(self, limit: int = 10) -> list[Event]:
        events = self._store.load("events", [])
        return [Event(**e) for e in events[-limit:]]

    def clear(self):
        self._store.save("events", [])
