"""自动化工具模块 - 让 AI 能够操控电脑
自进化验证: TASK-006 于 2025-06-08 验证通过
"""

import os
import subprocess
import json
import platform
import sys
import pyautogui
import pyperclip
from io import StringIO
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime

from core import plan_manager


# ====== 命令历史记录 ======

HISTORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "history")
HISTORY_FILE = os.path.join(HISTORY_DIR, "commands.json")

# 需要记录的工具（不记录鼠标/按键这类临时操作）
RECORDABLE_TOOLS = {"run_command", "run_python_code", "open_file", "read_file", "write_file", "list_directory", "screenshot"}


def load_history():
    """加载历史记录"""
    if not os.path.isfile(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_history(history: list):
    """保存历史记录"""
    os.makedirs(HISTORY_DIR, exist_ok=True)
    # 最多保留 500 条
    trimmed = history[-500:]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def record_execution(name: str, arguments: dict, result: str, success: bool = True):
    """记录一次工具执行"""
    if name not in RECORDABLE_TOOLS:
        return
    history = load_history()
    preview = str(result)[:300]
    entry = {
        "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
        "timestamp": datetime.now().isoformat(),
        "tool": name,
        "arguments": dict(arguments),
        "result_preview": preview,
        "success": success,
    }
    history.append(entry)
    save_history(history)


# ====== 本地记忆系统（去重 + 频率 + 环境感知） ======

MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "memory")
COMMAND_MEMORY_FILE = os.path.join(MEMORY_DIR, "commands.json")
ENV_FILE = os.path.join(MEMORY_DIR, "environment.json")
FREQUENCY_THRESHOLD = 10  # 执行 10 次后视为"已掌握"，不再累加次数


def load_command_memory() -> dict:
    """加载去重的命令记忆"""
    if not os.path.isfile(COMMAND_MEMORY_FILE):
        return {}
    try:
        with open(COMMAND_MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_command_memory(memory: dict):
    """保存命令记忆"""
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(COMMAND_MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=2)


def _build_command_key(tool: str, arguments: dict) -> str:
    """生成命令的 唯一标识 key（去重靠这个）"""
    if tool == "run_command":
        return f"cmd:{arguments.get('command', '')}"
    elif tool == "run_python_code":
        code = arguments.get("code", "")
        return f"py:{code[:300]}"
    elif tool == "screenshot":
        return "screenshot"
    else:
        path = arguments.get("path", "")
        return f"{tool}:{path}"


def update_command_memory(tool: str, arguments: dict, result: str, success: bool):
    """更新命令记忆：去重 + 累加频率"""
    if tool not in RECORDABLE_TOOLS:
        return
    memory = load_command_memory()
    key = _build_command_key(tool, arguments)
    now = datetime.now().isoformat()
    display_text = (
        arguments.get("command")
        or arguments.get("code", "")[:100]
        or arguments.get("path", "")
        or tool
    )

    if key in memory:
        entry = memory[key]
        entry["last_seen"] = now
        entry["recent_result"] = str(result)[:300]
        if entry["count"] < FREQUENCY_THRESHOLD:
            entry["count"] += 1
            if success:
                entry["success_count"] += 1
            else:
                entry["fail_count"] += 1
    else:
        memory[key] = {
            "key": key,
            "tool": tool,
            "arguments": dict(arguments),
            "display_text": display_text,
            "count": 1,
            "first_seen": now,
            "last_seen": now,
            "success_count": 1 if success else 0,
            "fail_count": 1 if not success else 0,
            "recent_result": str(result)[:300],
        }

    save_command_memory(memory)


def get_environment_info() -> dict:
    """收集当前运行环境信息"""
    info = {
        "os": platform.platform(),
        "python_version": sys.version.split()[0],
        "python_path": sys.executable,
        "project_root": os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "collected_at": datetime.now().isoformat(),
    }
    # 获取 pip 包列表
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--format=json"],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            pkgs = json.loads(r.stdout)
            info["packages"] = {p["name"]: p["version"] for p in pkgs}
    except Exception:
        info["packages"] = {}
    return info


def ensure_environment():
    """确保环境信息已记录（首次执行时收集）"""
    if not os.path.isfile(ENV_FILE):
        os.makedirs(MEMORY_DIR, exist_ok=True)
        info = get_environment_info()
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)


def load_environment() -> dict:
    """加载环境信息"""
    if not os.path.isfile(ENV_FILE):
        ensure_environment()
    try:
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ====== 工具定义 (给 LLM 看的 JSON Schema) ======

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "在终端/命令行中执行一条命令，返回输出结果",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "要执行的命令，例如 dir, python, ping 等",
                    }
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_file",
            "description": "用系统默认程序打开一个文件或文件夹",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件或文件夹的完整路径",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取文件内容 (文本文件)",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件的完整路径",
                    },
                    "encoding": {
                        "type": "string",
                        "description": "文件编码，默认 utf-8",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "写入内容到文件 (会覆盖已有内容)",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件的完整路径",
                    },
                    "content": {
                        "type": "string",
                        "description": "要写入的内容",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "screenshot",
            "description": "截取屏幕截图，返回保存的文件路径",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mouse_click",
            "description": "模拟鼠标点击 (默认左键)",
            "parameters": {
                "type": "object",
                "properties": {
                    "x": {
                        "type": "integer",
                        "description": "屏幕 X 坐标",
                    },
                    "y": {
                        "type": "integer",
                        "description": "屏幕 Y 坐标",
                    },
                    "button": {
                        "type": "string",
                        "description": "鼠标按键: left, right, middle，默认 left",
                    },
                },
                "required": ["x", "y"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "type_text",
            "description": "在当前位置输入文字",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "要输入的文字内容",
                    }
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "press_key",
            "description": "模拟按键，例如 enter, ctrl+c, win+r, alt+tab 等",
            "parameters": {
                "type": "object",
                "properties": {
                    "keys": {
                        "type": "string",
                        "description": "按键组合，例如 'enter', 'ctrl+c', 'win+r'",
                    }
                },
                "required": ["keys"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cursor_position",
            "description": "获取当前鼠标在屏幕上的位置坐标",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "列出指定目录中的文件和文件夹",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "目录路径，默认当前目录",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python_code",
            "description": "执行一段 Python 代码 (用于计算、数据处理等)，返回 print 输出",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要执行的 Python 代码",
                    }
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_memory",
            "description": "查询本地命令记忆库：搜索用户执行过的命令、执行频率、成功/失败记录。可以用关键词搜索，例如 'pip', 'python', 'git' 等",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词，留空返回最常用的命令",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回结果数量上限，默认 10",
                    },
                },
                "required": [],
            },
        },
    },
    # ── 系统感知工具 ──
    {
        "type": "function",
        "function": {
            "name": "list_processes",
            "description": "列出当前系统运行的进程（名称、PID、内存占用等），支持按名称筛选",
            "parameters": {
                "type": "object",
                "properties": {
                    "filter": {
                        "type": "string",
                        "description": "可选，按进程名称筛选，例如 'python', 'chrome', 'explorer'",
                    },
                    "top": {
                        "type": "integer",
                        "description": "可选，返回前 N 条结果，默认 20",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_ports",
            "description": "列出当前系统正在监听的网络端口及其对应的进程 PID",
            "parameters": {
                "type": "object",
                "properties": {
                    "port": {
                        "type": "integer",
                        "description": "可选，按端口号筛选",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_load",
            "description": "获取当前系统资源使用情况：CPU 使用率、内存使用量、磁盘使用量",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    # ── 计划管理工具 ──
    {
        "type": "function",
        "function": {
            "name": "read_plan",
            "description": "读取当前工作计划的完整内容，包括所有任务状态",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "advance_plan",
            "description": "完成当前任务并推进到下一个任务。调用前应确保任务所需的所有工作已完成（代码修改、文件创建等）",
            "parameters": {
                "type": "object",
                "properties": {
                    "note": {
                        "type": "string",
                        "description": "当前任务的完成备注，记录做了什么、有什么产出",
                    },
                },
                "required": ["note"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_plan_note",
            "description": "给当前任务添加备注信息，不推进任务。适用进行中需要记录中间进展",
            "parameters": {
                "type": "object",
                "properties": {
                    "note": {
                        "type": "string",
                        "description": "要添加的备注内容",
                    },
                },
                "required": ["note"],
            },
        },
    },
]


def tool_descriptions():
    """返回工具定义的 JSON，供 LLM 使用"""
    return TOOL_DEFINITIONS


# ====== 工具函数实现 ======

_TOOL_MAP = {}


def register(name):
    """装饰器：注册工具函数"""
    def decorator(func):
        _TOOL_MAP[name] = func
        return func
    return decorator


def execute_tool(name: str, arguments: dict) -> str:
    """执行工具，返回结果文本"""
    # 首次执行时确保环境信息已记录
    ensure_environment()

    func = _TOOL_MAP.get(name)
    if not func:
        return f"错误：未知工具 {name}"
    try:
        result = func(**arguments)
        record_execution(name, arguments, result, success=True)
        update_command_memory(name, arguments, result, True)
        return str(result)
    except Exception as e:
        err_msg = f"执行 {name} 出错: {e}"
        record_execution(name, arguments, err_msg, success=False)
        update_command_memory(name, arguments, err_msg, False)
        return err_msg


# ---------- 工具实现 ----------

@register("run_command")
def run_command(command: str):
    result = subprocess.run(
        command, shell=True, capture_output=True, text=True, timeout=60
    )
    output = ""
    if result.stdout:
        output += result.stdout
    if result.stderr:
        output += f"STDERR:\n{result.stderr}"
    if result.returncode != 0:
        output += f"\n退出码: {result.returncode}"
    return output[:3000]  # 限制长度


@register("open_file")
def open_file(path: str):
    os.startfile(path)
    return f"已打开: {path}"


@register("read_file")
def read_file(path: str, encoding: str = "utf-8"):
    with open(path, "r", encoding=encoding) as f:
        return f.read()[:5000]


@register("write_file")
def write_file(path: str, content: str):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"已写入 {len(content)} 字符到 {path}"


@register("screenshot")
def screenshot():
    os.makedirs("screenshots", exist_ok=True)
    path = os.path.join("screenshots", "screenshot.png")
    pyautogui.screenshot(path)
    return f"截图已保存: {os.path.abspath(path)}"


@register("mouse_click")
def mouse_click(x: int, y: int, button: str = "left"):
    pyautogui.click(x, y, button=button)
    return f"已在 ({x}, {y}) 处点击 {button}"


@register("type_text")
def type_text(text: str):
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")
    return f"已粘贴文字 ({len(text)} 字符)"


@register("press_key")
def press_key(keys: str):
    keys = keys.lower().replace("+", " ")
    parts = keys.split()
    pyautogui.hotkey(*parts)
    return f"已按键: {keys}"


@register("get_cursor_position")
def get_cursor_position():
    x, y = pyautogui.position()
    return f"鼠标位置: ({x}, {y})"


@register("list_directory")
def list_directory(path: str = "."):
    items = os.listdir(path)
    result = []
    for item in items[:50]:
        full = os.path.join(path, item)
        if os.path.isdir(full):
            result.append(f"  📁 {item}/")
        else:
            size = os.path.getsize(full)
            result.append(f"  📄 {item} ({size} bytes)")
    return "\n".join(result) if result else "(空目录)"


@register("run_python_code")
def run_python_code(code: str):
    f_out = StringIO()
    f_err = StringIO()
    try:
        with redirect_stdout(f_out), redirect_stderr(f_err):
            exec(code, {"__builtins__": __builtins__})
    except Exception as e:
        return f"代码执行出错: {e}"
    result = f_out.getvalue()
    err = f_err.getvalue()
    output = result[:2000]
    if err:
        output += f"\nSTDERR:\n{err[:1000]}"
    return output or "(无输出)"


# ====== 系统感知工具 ======

def _is_windows():
    return sys.platform == "win32"


@register("list_processes")
def list_processes(filter: str = "", top: int = 20) -> str:
    """列出系统进程"""
    try:
        if _is_windows():
            cmd = ["tasklist", "/FO", "CSV", "/NH"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if r.returncode != 0:
                return f"获取进程列表失败: {r.stderr}"
            lines = [l.strip().strip('"') for l in r.stdout.split("\n") if l.strip()]
            results = []
            for line in lines:
                parts = line.split('","')
                if len(parts) >= 5:
                    name = parts[0].strip('"')
                    pid = parts[1].strip('"')
                    mem = parts[4].strip('"')
                    if filter and filter.lower() not in name.lower():
                        continue
                    results.append(f"{name:<30} PID:{pid:<8} 内存:{mem}")
        else:
            cmd = ["ps", "aux"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            lines = r.stdout.strip().split("\n")
            results = []
            for line in lines[1:]:
                if filter and filter.lower() not in line.lower():
                    continue
                results.append(line.strip())

        if not results:
            return f"未找到进程" + (f" (筛选: {filter})" if filter else "")
        results = results[:top]
        header = f"进程列表" + (f" (筛选: {filter})" if filter else "") + f" — 共 {len(results)} 条\n"
        return header + "\n".join(results[:top])
    except subprocess.TimeoutExpired:
        return "获取进程列表超时"
    except Exception as e:
        return f"获取进程列表失败: {e}"


@register("list_ports")
def list_ports(port: int = 0) -> str:
    """列出网络端口"""
    try:
        if _is_windows():
            cmd = ["netstat", "-ano"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            lines = r.stdout.strip().split("\n")
        else:
            cmd = ["ss", "-tlnp"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            lines = r.stdout.strip().split("\n")

        results = []
        for line in lines:
            if "LISTEN" in line or "LISTENING" in line:
                if port and str(port) not in line:
                    continue
                results.append(line.strip())

        if not results:
            return f"未找到监听中的端口" + (f" (端口: {port})" if port else "")
        return f"监听中的端口 ({len(results)} 条):\n" + "\n".join(results[:30])
    except subprocess.TimeoutExpired:
        return "获取端口列表超时"
    except Exception as e:
        return f"获取端口列表失败: {e}"


@register("get_system_load")
def get_system_load() -> str:
    """获取系统负载信息"""
    parts = []
    try:
        if _is_windows():
            # CPU — 用 wmic
            r = subprocess.run(
                ["wmic", "cpu", "get", "loadpercentage"],
                capture_output=True, text=True, timeout=10,
            )
            for line in r.stdout.strip().split("\n"):
                line = line.strip()
                if line.replace(".", "", 1).isdigit():
                    parts.append(f"CPU 使用率: {line}%")
                    break

            # 内存
            r = subprocess.run(
                ["wmic", "OS", "get", "FreePhysicalMemory,TotalVisibleMemorySize", "/VALUE"],
                capture_output=True, text=True, timeout=10,
            )
            mem_info = {}
            for line in r.stdout.strip().split("\n"):
                if "=" in line:
                    k, v = line.split("=", 1)
                    mem_info[k.strip()] = v.strip()
            free_kb = int(mem_info.get("FreePhysicalMemory", 0))
            total_kb = int(mem_info.get("TotalVisibleMemorySize", 0))
            if total_kb:
                used_pct = (1 - free_kb / total_kb) * 100
                parts.append(
                    f"内存: 已用 {total_kb - free_kb:,} KB / {total_kb:,} KB ({used_pct:.1f}%)"
                )

            # 磁盘
            r = subprocess.run(
                ["wmic", "logicaldisk", "get", "caption,size,freespace", "/VALUE"],
                capture_output=True, text=True, timeout=10,
            )
            disk = {}
            for line in r.stdout.strip().split("\n"):
                if "=" in line:
                    k, v = line.split("=", 1)
                    disk[k.strip()] = v.strip()
                if "Caption" in disk and "Size" in disk and "FreeSpace" in disk:
                    caption = disk.pop("Caption", "")
                    total = int(disk.pop("Size", 0) or 0)
                    free = int(disk.pop("FreeSpace", 0) or 0)
                    if total:
                        used_pct = (1 - free / total) * 100
                        parts.append(
                            f"磁盘 {caption}: 已用 {total - free:,} / {total:,} bytes ({used_pct:.1f}%)"
                        )
                    disk = {}
        else:
            r = subprocess.run(["uptime"], capture_output=True, text=True, timeout=5)
            parts.append(f"系统负载: {r.stdout.strip()}")

        return "\n".join(parts) if parts else "获取系统负载失败"
    except subprocess.TimeoutExpired:
        return "获取系统负载超时"
    except Exception as e:
        return f"获取系统负载失败: {e}"


@register("query_memory")
def query_memory(query: str = "", limit: int = 10) -> str:
    """查询本地命令记忆库"""
    memory = load_command_memory()
    if not memory:
        return "暂无命令记忆。"

    q = query.lower().strip()
    results = []
    for key, entry in memory.items():
        if not q or q in key.lower() or q in entry.get("display_text", "").lower():
            results.append(entry)

    results.sort(key=lambda x: x.get("count", 0), reverse=True)
    results = results[:limit]

    if not results:
        return f"未找到与「{query}」相关的命令记忆。"

    lines = [f"找到 {len(results)} 条相关命令记忆：\n"]
    for r in results:
        total = r["count"]
        succ = r["success_count"]
        fail = r["fail_count"]
        rate = succ / (succ + fail or 1) * 100
        mastered = " ⭐已掌握" if total >= FREQUENCY_THRESHOLD else ""
        lines.append(
            f"{r['tool']}: {r.get('display_text', '')}{mastered}\n"
            f"  执行 {total} 次 · 成功率 {rate:.0f}%\n"
            f"  首次: {r['first_seen'][:19]} · 最近: {r['last_seen'][:19]}"
        )
    return "\n\n".join(lines)


# ====== 计划管理工具 ======

@register("read_plan")
def read_plan() -> str:
    """读取当前工作计划的完整内容"""
    try:
        plan = plan_manager.load_current_plan()
        formatted = plan_manager.format_plan_for_prompt(plan)
        if formatted:
            return formatted
        return "当前无活跃工作计划。"
    except Exception as e:
        return f"读取计划失败: {e}"


@register("advance_plan")
def advance_plan(note: str = "") -> str:
    """完成当前任务并推进到下一个"""
    try:
        plan = plan_manager.load_current_plan()
        tasks = plan.get("tasks", [])
        idx = plan.get("current_task_index", 0)

        if idx >= len(tasks):
            return "所有任务已完成，无需推进。"

        current = tasks[idx]
        current["notes"] = note or current.get("notes", "")
        current["completed_at"] = datetime.now().isoformat()

        plan_manager.advance_task(plan)
        new_plan = plan_manager.load_current_plan()
        new_idx = new_plan.get("current_task_index", 0)
        new_task = new_plan["tasks"][new_idx] if new_idx < len(new_plan["tasks"]) else None

        result = f"✅ 任务 [{current['id']}] {current['name']} 已完成！"
        if new_task:
            result += f"\n\n▶ 当前任务: [{new_task['id']}] {new_task['name']}"
            result += f"\n任务说明: {new_task.get('description', '')}"
        else:
            result += "\n\n🎉 所有任务已完成！"

        return result
    except Exception as e:
        return f"推进计划失败: {e}"


@register("add_plan_note")
def add_plan_note(note: str) -> str:
    """给当前任务添加备注"""
    if not note:
        return "备注内容不能为空。"
    try:
        plan = plan_manager.load_current_plan()
        tasks = plan.get("tasks", [])
        idx = plan.get("current_task_index", 0)
        if idx < len(tasks):
            existing = tasks[idx].get("notes", "")
            tasks[idx]["notes"] = (existing + "\n" + note) if existing else note
            plan_manager.save_current_plan(plan)
            return f"✅ 已添加备注到任务 [{tasks[idx]['id']}] {tasks[idx]['name']}"
        return "当前无活跃任务。"
    except Exception as e:
        return f"添加备注失败: {e}"
