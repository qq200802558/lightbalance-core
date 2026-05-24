"""JSON 持久化存储 — 线程安全的文件读写"""
import os
import json
import threading
from datetime import datetime

STATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "state")


class StateStore:
    """状态文件读写器，带文件锁"""

    def __init__(self):
        os.makedirs(STATE_DIR, exist_ok=True)
        self._locks: dict[str, threading.Lock] = {}

    def _lock(self, name: str) -> threading.Lock:
        if name not in self._locks:
            self._locks[name] = threading.Lock()
        return self._locks[name]

    def _path(self, name: str) -> str:
        return os.path.join(STATE_DIR, f"{name}.json")

    def load(self, name: str, default: list | dict = None) -> list | dict:
        path = self._path(name)
        if not os.path.exists(path):
            return default if default is not None else {}
        with self._lock(name):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError):
                return default if default is not None else {}

    def save(self, name: str, data: list | dict) -> None:
        path = self._path(name)
        with self._lock(name):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
