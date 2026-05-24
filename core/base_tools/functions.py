"""工具函数实现 - 每个函数都是一个可被 LLM 调用的工具"""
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

from .system import register
from .memory import load_command_memory, save_command_memory, update_command_memory
from core import plan_manager

# 核心目录保护（从 SAFE_MANIFEST.json 加载）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_MANIFEST_PATH = os.path.join(_PROJECT_ROOT, "SAFE_MANIFEST.json")


def _load_protected_dirs() -> set:
    try:
        import json
        if os.path.isfile(_MANIFEST_PATH):
            m = json.load(open(_MANIFEST_PATH, encoding="utf-8"))
            dirs = m.get("protected", {}).get("dirs", [])
            files = m.get("protected", {}).get("files", [])
            return set(dirs) | set(f.split("/")[0] for f in files if "/" not in f)
    except Exception:
        pass
    return {"core", "ui"}


_PROTECTED = _load_protected_dirs()


def _check_core_path(path: str):
    """如果文件在受保护目录下，抛出权限异常"""
    full = os.path.normpath(os.path.abspath(path))
    rel = os.path.relpath(full, _PROJECT_ROOT).replace("\\", "/")
    parts = rel.split("/")
    if parts and parts[0] in _PROTECTED:
        raise PermissionError(
            f"⛔ 禁止写入受保护目录 '{parts[0]}/'"
        )


def _is_windows():
    return sys.platform == "win32"


@register("run_command")
def run_command(command: str):
    result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
    output = ""
    if result.stdout:
        output += result.stdout
    if result.stderr:
        output += f"STDERR:\n{result.stderr}"
    if result.returncode != 0:
        output = f"退出码 {result.returncode}\n{output}" if output else f"退出码 {result.returncode}"
    return output.strip() or "(命令无输出)"


@register("open_file")
def open_file(path: str):
    os.startfile(path) if _is_windows() else subprocess.run(["xdg-open", path] if not sys.platform == "darwin" else ["open", path])
    return f"已打开: {path}"


@register("read_file")
def read_file(path: str, encoding: str = "utf-8"):
    """读取文件内容。支持 encoding 参数，默认 UTF-8。若指定编码失败，自动尝试常见编码降级。"""
    try:
        with open(path, "r", encoding=encoding) as f:
            return f.read()
    except UnicodeDecodeError:
        # 自动降级尝试
        for fallback in ["gbk", "utf-8", "latin-1", "gb18030"]:
            if fallback == encoding:
                continue
            try:
                with open(path, "r", encoding=fallback) as f:
                    content = f.read()
                return f"(编码：{encoding} 失败，已自动切换为 {fallback})\n{content}"
            except (UnicodeDecodeError, LookupError):
                continue
        # 全部失败，用 binary + replace
        with open(path, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8", errors="replace")
        return f"(编码：{encoding} 失败，自动降级后可能包含乱码)\n{text}"


@register("write_file")
def write_file(path: str, content: str):
    # 核心目录保护
    _check_core_path(path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"已写入 {len(content)} 字符到 {path}"


@register("screenshot")
def screenshot():
    img = pyautogui.screenshot()
    ss_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "screenshots")
    os.makedirs(ss_dir, exist_ok=True)
    path = os.path.join(ss_dir, f"ss_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
    img.save(path)
    return path


@register("mouse_click")
def mouse_click(x: int, y: int, button: str = "left"):
    pyautogui.click(x, y, button=button)
    return f"已点击 ({x}, {y})"


@register("type_text")
def type_text(text: str):
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")
    return f"已粘贴: {text[:50]}..."


@register("press_key")
def press_key(keys: str):
    parts = keys.split("+")
    pyautogui.hotkey(*parts)
    return f"已按键: {keys}"


@register("get_cursor_position")
def get_cursor_position():
    x, y = pyautogui.position()
    return f"鼠标位置: ({x}, {y})"


@register("list_directory")
def list_directory(path: str = "."):
    if not os.path.isdir(path):
        return f"目录不存在: {path}"
    items = []
    for f in sorted(os.listdir(path)):
        fp = os.path.join(path, f)
        typ = "📁" if os.path.isdir(fp) else "📄"
        size = os.path.getsize(fp) if os.path.isfile(fp) else 0
        items.append(f"{typ} {f} ({size} bytes)" if size else f"{typ} {f}")
    return "\n".join(items)


@register("run_python_code")
def run_python_code(code: str):
    local_ns = {}
    f_out, f_err = StringIO(), StringIO()
    try:
        with redirect_stdout(f_out), redirect_stderr(f_err):
            exec(code, {"__builtins__": __builtins__}, local_ns)
    except Exception as e:
        return f"❌ 执行错误: {e}"
    output = f_out.getvalue().strip()
    if f_err.getvalue().strip():
        output += f"\nSTDERR:\n{f_err.getvalue().strip()}" if output else f_err.getvalue().strip()
    return output or "(无输出)"


@register("query_memory")
def query_memory(query: str = "", limit: int = 10):
    memory = load_command_memory()
    if not query:
        items = sorted(memory.values(), key=lambda x: x.get("count", 0), reverse=True)[:limit]
        return "\n".join(f"{i.get('tool','')}: {i.get('display_text','')} (执行 {i.get('count',0)} 次, {'✅' if i.get('success_count',0)>i.get('fail_count',0) else '❌'})" for i in items) or "(暂无记录)"
    results = [v for k, v in memory.items() if query.lower() in k.lower() or query.lower() in str(v.get('arguments','')).lower()]
    results.sort(key=lambda x: x.get("count", 0), reverse=True)
    return "\n".join(f"{r.get('tool','')}: {r.get('display_text','')[:60]} (执行 {r.get('count',0)} 次)" for r in results[:limit]) or f"未找到匹配「{query}」的记录"


@register("list_processes")
def list_processes(filter: str = "", top: int = 20):
    if _is_windows():
        cmd = "tasklist /NH /FO CSV"
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        lines = []
        for line in r.stdout.strip().split("\n"):
            parts = line.strip().strip('"').split('","')
            if len(parts) >= 2:
                name, pid = parts[0], parts[1]
                if not filter or filter.lower() in name.lower():
                    lines.append(f"{pid}: {name}")
        return "\n".join(lines[:top])
    else:
        cmd = f"ps aux --sort=-%mem | head -{top + 1}"
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        lines = [l for l in r.stdout.strip().split("\n") if not filter or filter.lower() in l.lower()]
        return "\n".join(lines[:top])


@register("list_ports")
def list_ports(port: int = None):
    if _is_windows():
        cmd = "netstat -ano"
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        lines = []
        for line in r.stdout.strip().split("\n"):
            if "LISTENING" in line:
                parts = line.strip().split()
                if len(parts) >= 5:
                    addr = parts[1]
                    p = addr.rsplit(":", 1)[-1]
                    pid = parts[-1]
                    if not port or str(port) == p:
                        lines.append(f"端口 {p} (PID {pid})")
        return "\n".join(lines) or "未发现监听端口"
    else:
        cmd = "ss -tlnp" if not port else f"ss -tlnp sport = :{port}"
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or "未发现监听端口"


@register("get_system_load")
def get_system_load():
    import psutil
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    return f"CPU: {cpu}% | 内存: {mem.used // (1024**3)}GB/{mem.total // (1024**3)}GB ({mem.percent}%) | 磁盘: {disk.used // (1024**3)}GB/{disk.total // (1024**3)}GB ({disk.percent}%)"


@register("read_plan")
def read_plan():
    data = plan_manager.load_current_plan()
    return plan_manager.format_plan_for_prompt(data)


@register("advance_plan")
def advance_plan(note: str):
    data = plan_manager.load_current_plan()
    result = plan_manager.advance_plan(data, note)
    plan_manager.save_plan(data)
    return result


@register("add_plan_note")
def add_plan_note(note: str):
    data = plan_manager.load_current_plan()
    result = plan_manager.add_plan_note(data, note)
    plan_manager.save_plan(data)
    return result
