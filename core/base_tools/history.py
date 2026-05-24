"""命令历史记录系统"""
import os
import json
from datetime import datetime

HISTORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "history")
HISTORY_FILE = os.path.join(HISTORY_DIR, "commands.json")

RECORDABLE_TOOLS = {"run_command", "run_python_code", "open_file", "read_file", "write_file", "list_directory", "screenshot", "save_template"}


def load_history():
    if not os.path.isfile(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_history(history: list):
    os.makedirs(HISTORY_DIR, exist_ok=True)
    trimmed = history[-500:]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def record_execution(name: str, arguments: dict, result: str, success: bool = True):
    if name not in RECORDABLE_TOOLS:
        return
    history = load_history()
    entry = {
        "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
        "timestamp": datetime.now().isoformat(),
        "tool": name,
        "arguments": dict(arguments),
        "result_preview": str(result)[:300],
        "success": success,
    }
    history.append(entry)
    save_history(history)
