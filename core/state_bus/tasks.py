"""任务管理器 — CRUD + 进度管理（每任务独立文件）"""
import os
import json
from datetime import datetime
from .models import Task, to_dict

TASKS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "state", "tasks")


class TaskManager:
    def __init__(self, store=None):
        """store 参数保留兼容，实际不再使用"""
        os.makedirs(TASKS_DIR, exist_ok=True)

    def _path(self, task_id: str) -> str:
        return os.path.join(TASKS_DIR, f"{task_id}.json")

    def _read(self, task_id: str) -> dict | None:
        path = self._path(task_id)
        if not os.path.isfile(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return None

    def _write(self, data: dict):
        path = self._path(data["id"])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def list_all(self) -> list[Task]:
        if not os.path.isdir(TASKS_DIR):
            return []
        tasks = []
        for fname in sorted(os.listdir(TASKS_DIR)):
            if not fname.endswith(".json"):
                continue
            data = self._read(fname[:-5])
            if data:
                try:
                    tasks.append(Task(**data))
                except Exception:
                    continue  # 单个文件损坏跳过
        return tasks

    def get(self, task_id: str) -> Task | None:
        data = self._read(task_id)
        return Task(**data) if data else None

    def create(self, goal: str, steps: list[dict] = None) -> Task:
        ts = datetime.now().isoformat()
        task_id = f"task_{int(datetime.now().timestamp())}"
        task = Task(
            id=task_id, goal=goal,
            steps=[{"id": i + 1, "name": s["name"], "status": "waiting"}
                   for i, s in enumerate(steps or [])] if steps else [],
        )
        self._write(to_dict(task))
        return task

    def update(self, task_id: str, **kwargs) -> Task | None:
        data = self._read(task_id)
        if not data:
            return None
        data.update(kwargs)
        data["updated_at"] = datetime.now().isoformat()
        self._write(data)
        return Task(**data)

    def advance_step(self, task_id: str, summary: str = "") -> Task | None:
        data = self._read(task_id)
        if not data:
            return None
        steps = data.get("steps", [])
        for s in steps:
            if s["status"] == "running":
                s["status"] = "done"
                if summary:
                    s["output"] = summary
                break
        for s in steps:
            if s["status"] == "waiting":
                s["status"] = "running"
                break
        done = sum(1 for s in steps if s["status"] == "done")
        total = len(steps)
        data["progress"] = int(done / total * 100) if total else 100
        data["current_step"] = done + 1
        all_done = all(s["status"] in ("done", "failed") for s in steps)
        if all_done:
            data["status"] = "done"
            data["progress"] = 100
        data["updated_at"] = datetime.now().isoformat()
        self._write(data)
        return Task(**data)

    def cancel(self, task_id: str) -> Task | None:
        """取消任务（标记为 failed）"""
        return self.update(task_id, status="failed", progress=0)

    def remove(self, task_id: str) -> bool:
        """删除任务文件"""
        path = self._path(task_id)
        if os.path.isfile(path):
            os.remove(path)
            return True
        return False

    def clear_all(self) -> int:
        """清除所有任务，返回清除数量"""
        if not os.path.isdir(TASKS_DIR):
            return 0
        count = 0
        for fname in os.listdir(TASKS_DIR):
            if fname.endswith(".json"):
                os.remove(os.path.join(TASKS_DIR, fname))
                count += 1
        return count
