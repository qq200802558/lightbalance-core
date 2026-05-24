"""工具脚本系统 - 合并静态工具 + 动态加载 + 代码编辑工具

工作方式：
- 所有静态工具定义在 core/tools.py → 重命名为 core/base_tools.py
- 本文件从 base_tools 导入所有静态内容
- core/tools/*.py 作为动态工具脚本被自动扫描加载
- 合并后对外提供统一的 tool_descriptions() 和 execute_tool()
"""

import os
import sys
import re
import fnmatch
import importlib
import importlib.util
import inspect
import subprocess
from datetime import datetime

# ===================================================================
#  导入 base_tools 中的所有静态工具
# ===================================================================

from core.base_tools import (
    # 常量
    HISTORY_DIR, HISTORY_FILE,
    RECORDABLE_TOOLS,
    MEMORY_DIR, COMMAND_MEMORY_FILE, ENV_FILE,
    FREQUENCY_THRESHOLD,

    # 历史记录
    load_history, save_history, record_execution,

    # 记忆系统
    load_command_memory, save_command_memory, update_command_memory,
    get_environment_info, ensure_environment, load_environment,

    # 工具注册与执行
    _TOOL_MAP, register, execute_tool,

    # 工具定义列表（静态部分）
    TOOL_DEFINITIONS,

    # 基础内部函数
    _build_command_key, _is_windows,

    # 工具函数（已注册）
    run_command, open_file, read_file, write_file,
    screenshot, mouse_click, type_text, press_key,
    get_cursor_position, list_directory, run_python_code,

    # 系统感知
    list_processes, list_ports, get_system_load,

    # 记忆查询
    query_memory,

    # 计划管理
    read_plan, advance_plan, add_plan_note,
)

# ===================================================================
#  动态加载系统
# ===================================================================

_DYNAMIC_TOOLS = {}
_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_tool_scripts():
    """扫描 core/tools/ 目录，加载所有 .py 工具脚本"""
    _DYNAMIC_TOOLS.clear()
    if not os.path.isdir(_TOOLS_DIR):
        return
    for filename in sorted(os.listdir(_TOOLS_DIR)):
        if not filename.endswith(".py") or filename == "__init__.py":
            continue
        module_name = f"core.tools.{filename[:-3]}"
        filepath = os.path.join(_TOOLS_DIR, filename)
        try:
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            if hasattr(module, "_TOOL_REGISTRATIONS"):
                for name, info in module._TOOL_REGISTRATIONS.items():
                    _DYNAMIC_TOOLS[name] = info
                    # 同时注册到 _TOOL_MAP，让 execute_tool 能找到
                    if info.get("func") and name not in _TOOL_MAP:
                        _TOOL_MAP[name] = info["func"]
        except Exception as e:
            print(f"[tools] 加载 {filename} 失败: {e}")


def register_tool(name: str, description: str, parameters: dict):
    """供工具脚本使用的注册函数"""
    frame = inspect.currentframe()
    if frame and frame.f_back:
        module_globals = frame.f_back.f_globals
        if "_TOOL_REGISTRATIONS" not in module_globals:
            module_globals["_TOOL_REGISTRATIONS"] = {}
        module_globals["_TOOL_REGISTRATIONS"][name] = {
            "func": module_globals.get(name),
            "description": description,
            "parameters": parameters,
        }


# ===================================================================
#  合并静态 + 动态工具
# ===================================================================

def tool_descriptions():
    """合并静态 TOOL_DEFINITIONS 和动态工具定义"""
    static = list(TOOL_DEFINITIONS)
    for dyn_def in get_dynamic_tool_definitions():
        name = dyn_def["function"]["name"]
        # 不覆盖已有工具
        if not any(t["function"]["name"] == name for t in static):
            static.append(dyn_def)
    return static


def get_dynamic_tool_definitions() -> list:
    """获取动态工具的定义列表"""
    _load_tool_scripts()
    definitions = []
    for name, info in _DYNAMIC_TOOLS.items():
        func = info.get("func")
        if func is None:
            continue
        definitions.append({
            "type": "function",
            "function": {
                "name": name,
                "description": info.get("description", ""),
                "parameters": info.get("parameters", {
                    "type": "object", "properties": {}, "required": [],
                }),
            },
        })
    return definitions


def get_dynamic_tool_map() -> dict:
    """获取动态工具的函数映射 {name: func}"""
    _load_tool_scripts()
    return {name: info["func"] for name, info in _DYNAMIC_TOOLS.items() if info.get("func")}


def reload_tools():
    """重新加载所有工具脚本"""
    _load_tool_scripts()
    return list(_DYNAMIC_TOOLS.keys())


# 第一次导入时自动加载动态工具
_load_tool_scripts()


# ===================================================================
#  代码编辑工具（增强 Plaw 的自修改能力）
# ===================================================================

def _safe_read(path, encoding="utf-8") -> str:
    """安全读取文件"""
    try:
        with open(path, "r", encoding=encoding) as f:
            return f.read()
    except Exception as e:
        return None


def _get_project_root() -> str:
    """获取项目根目录"""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── 核心保护：从 SAFE_MANIFEST.json 加载 ──
_MANIFEST_PATH = os.path.join(_get_project_root(), "SAFE_MANIFEST.json")

def _load_protected() -> set:
    """加载受保护目录列表"""
    try:
        import json
        if os.path.isfile(_MANIFEST_PATH):
            m = json.load(open(_MANIFEST_PATH, encoding="utf-8"))
            dirs = set(m.get("protected", {}).get("dirs", []))
            files = set(m.get("protected", {}).get("files", []))
            return dirs | set(f.split("/")[0] for f in files if "/" not in f)
    except Exception:
        pass
    return {"core", "ui"}  # 降级默认值


_PROTECTED = _load_protected()


def load_manifest_context() -> str:
    """生成安全清单的文本摘要，供 LLM 参考"""
    try:
        import json
        if os.path.isfile(_MANIFEST_PATH):
            m = json.load(open(_MANIFEST_PATH, encoding="utf-8"))
            lines = ["【项目文件安全清单】"]
            for section, data in m.items():
                if section.startswith("_"):
                    continue
                desc = data.get("_说明", "")
                lines.append(f"\n{section} ({desc})")
                if "files" in data:
                    lines.append(f"  文件: {', '.join(data['files'])}")
                if "dirs" in data:
                    lines.append(f"  目录: {', '.join(data['dirs'])}")
            return "\n".join(lines)
    except Exception:
        pass
    return ""


def _check_write_permission(path: str) -> str | None:
    """检查是否有写入权限，返回 None=允许，返回 str=拒绝原因"""
    root = _get_project_root()
    full = os.path.join(root, path) if not os.path.isabs(path) else path
    full = os.path.normpath(full)
    # 检查是否在保护目录下
    rel = os.path.relpath(full, root).replace("\\", "/")
    parts = rel.split("/")
    if parts and parts[0] in _PROTECTED:
        return f"⛔ 禁止写入受保护目录 '{parts[0]}/'"
    return None


@register("search_in_files")
def search_in_files(pattern: str, path: str = ".", glob: str = "*.py") -> str:
    """在文件中搜索文本模式（类似 grep），返回匹配的文件和行

    参数:
        pattern: 要搜索的文本或正则表达式
        path: 搜索路径，相对于项目根目录，默认 "."
        glob: 文件通配符过滤，默认 "*.py"
    """
    root = _get_project_root()
    search_dir = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isdir(search_dir):
        return f"路径不存在: {search_dir}"

    results = []
    matched_files = 0
    for dirpath, dirnames, filenames in os.walk(search_dir):
        # 跳过隐藏目录和 __pycache__
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__"]
        for fn in sorted(filenames):
            if not fnmatch.fnmatch(fn, glob):
                continue
            filepath = os.path.join(dirpath, fn)
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    for line_no, line in enumerate(f, 1):
                        if re.search(pattern, line, re.IGNORECASE):
                            rel = os.path.relpath(filepath, root)
                            results.append(f"{rel}:{line_no}: {line.rstrip()[:200]}")
                            matched_files += 1
            except Exception:
                pass
            if len(results) >= 50:
                break
        if len(results) >= 50:
            break

    if not results:
        return f"未找到匹配「{pattern}」的内容。"

    return f"搜索「{pattern}」在 {glob} 中找到 {len(results)} 处匹配（显示前 50 条）:\n\n" + "\n".join(results)


@register("find_files")
def find_files(pattern: str, path: str = ".") -> str:
    """按文件名模式搜索文件（类似 find/find 命令）

    参数:
        pattern: 文件名称模式，如 "*.py", "agent*", "config*"
        path: 搜索路径，相对于项目根目录
    """
    root = _get_project_root()
    search_dir = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isdir(search_dir):
        return f"路径不存在: {search_dir}"

    results = []
    for dirpath, dirnames, filenames in os.walk(search_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__"]
        for fn in sorted(filenames):
            if fnmatch.fnmatch(fn, pattern):
                rel = os.path.relpath(os.path.join(dirpath, fn), root)
                results.append(rel)
        if len(results) >= 100:
            break

    if not results:
        return f"未找到匹配「{pattern}」的文件。"
    return f"找到 {len(results)} 个文件（显示前 100 个）:\n" + "\n".join(results[:100])


@register("edit_file")
def edit_file(path: str, old_str: str, new_str: str) -> str:
    """在文件中执行精确的文本替换（编辑代码用）

    参数:
        path: 文件路径（相对于项目根目录或绝对路径）
        old_str: 要被替换的旧文本（必须唯一存在于文件中）
        new_str: 替换后的新文本
    """
    # 权限检查
    perm = _check_write_permission(path)
    if perm:
        return perm

    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path

    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"

    content = _safe_read(full_path)
    if content is None:
        return f"无法读取文件: {full_path}"

    count = content.count(old_str)
    if count == 0:
        return f"错误：在文件中未找到要替换的文本。请检查 old_str 是否精确匹配。"
    if count > 1:
        return f"错误：找到 {count} 处匹配，text 必须唯一。请提供更多上下文。"

    new_content = content.replace(old_str, new_str, 1)

    try:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(new_content)
        rel = os.path.relpath(full_path, root)
        return f"✅ 已编辑 {rel}：替换了 1 处文本。"
    except Exception as e:
        return f"写入文件失败: {e}"


@register("read_file_range")
def read_file_range(path: str, start_line: int = 1, end_line: int = None) -> str:
    """读取文件指定行范围

    参数:
        path: 文件路径
        start_line: 起始行号，从 1 开始
        end_line: 结束行号，不填则读到文件末尾
    """
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"

    try:
        with open(full_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        return f"读取文件失败: {e}"

    total = len(lines)
    start = max(0, start_line - 1)
    end = end_line if end_line else total
    selected = lines[start:end]

    result = [f"📄 {os.path.relpath(full_path, root)} (行 {start_line}-{min(end, total)} / 共 {total} 行):\n"]
    for i, line in enumerate(selected, start_line):
        result.append(f"  {i:4d}: {line.rstrip()}")
    return "\n".join(result)


@register("check_syntax")
def check_syntax(path: str) -> str:
    """检查 Python 文件的语法

    参数:
        path: 文件路径
    """
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"

    result = subprocess.run(
        [sys.executable, "-m", "py_compile", full_path],
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode == 0:
        rel = os.path.relpath(full_path, root)
        return f"✅ {rel} 语法检查通过"
    else:
        return f"❌ 语法错误:\n{result.stderr.strip() or result.stdout.strip()}"


@register("backup_file")
def backup_file(path: str) -> str:
    """备份文件到 backups/ 目录

    参数:
        path: 文件路径
    """
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"

    backups_dir = os.path.join(root, "backups")
    os.makedirs(backups_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    rel = os.path.relpath(full_path, root).replace("\\", "_").replace("/", "_")
    backup_path = os.path.join(backups_dir, f"{ts}_{rel}")

    try:
        import shutil
        shutil.copy2(full_path, backup_path)
        rel_orig = os.path.relpath(full_path, root)
        rel_backup = os.path.relpath(backup_path, root)
        return f"✅ 已备份 {rel_orig} → {rel_backup}"
    except Exception as e:
        return f"备份失败: {e}"
