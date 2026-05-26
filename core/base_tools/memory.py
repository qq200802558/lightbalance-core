"""本地记忆系统（去重 + 频率 + 环境感知）"""
import os
import json
import re
import platform
import subprocess
import sys
from datetime import datetime

MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "memory")
COMMAND_MEMORY_FILE = os.path.join(MEMORY_DIR, "commands.json")
ENV_FILE = os.path.join(MEMORY_DIR, "environment.json")
FREQUENCY_THRESHOLD = 10

from .history import RECORDABLE_TOOLS

SENSITIVE_PATTERNS = re.compile(r'sk-[a-zA-Z0-9]{20,}|ghp_[a-zA-Z0-9]{36}|github_pat_[a-zA-Z0-9]{22,}|gho_[a-zA-Z0-9]{36}')


def _filter_sensitive(text: str) -> str:
    return SENSITIVE_PATTERNS.sub('[REDACTED]', str(text))


def load_command_memory() -> dict:
    if not os.path.isfile(COMMAND_MEMORY_FILE):
        return {}
    try:
        with open(COMMAND_MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_command_memory(memory: dict):
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(COMMAND_MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=2)


def _build_command_key(tool: str, arguments: dict) -> str:
    if tool == "run_command":
        return f"cmd:{arguments.get('command', '')}"
    elif tool == "run_python_code":
        return f"py:{arguments.get('code', '')[:300]}"
    elif tool == "screenshot":
        return "screenshot"
    else:
        path = arguments.get("path", "")
        return f"{tool}:{path}"


def update_command_memory(tool: str, arguments: dict, result: str, success: bool):
    if tool not in RECORDABLE_TOOLS:
        return
    memory = load_command_memory()
    key = _build_command_key(tool, arguments)
    now = datetime.now().isoformat()
    display_text = arguments.get("command") or arguments.get("code", "")[:100] or arguments.get("path", "") or tool
    if key in memory:
        entry = memory[key]
        entry["last_seen"] = now
        entry["recent_result"] = _filter_sensitive(str(result))[:300]
        if entry["count"] < FREQUENCY_THRESHOLD:
            entry["count"] += 1
            if success:
                entry["success_count"] += 1
            else:
                entry["fail_count"] += 1
    else:
        memory[key] = {
            "key": key, "tool": tool, "arguments": dict(arguments),
            "display_text": display_text, "count": 1,
            "first_seen": now, "last_seen": now,
            "success_count": 1 if success else 0,
            "fail_count": 1 if not success else 0,
            "recent_result": _filter_sensitive(str(result))[:300],
        }
    save_command_memory(memory)


def get_environment_info() -> dict:
    info = {
        "os": platform.platform(),
        "python_version": sys.version.split()[0],
        "python_path": sys.executable,
        "project_root": os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "collected_at": datetime.now().isoformat(),
    }
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "list", "--format=json"], capture_output=True, text=True, timeout=30)
        if r.returncode == 0:
            pkgs = json.loads(r.stdout)
            info["packages"] = {p["name"]: p["version"] for p in pkgs}
    except Exception:
        info["packages"] = {}
    return info


def ensure_environment():
    if not os.path.isfile(ENV_FILE):
        os.makedirs(MEMORY_DIR, exist_ok=True)
        info = get_environment_info()
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)


def load_environment() -> dict:
    if not os.path.isfile(ENV_FILE):
        ensure_environment()
    try:
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}
