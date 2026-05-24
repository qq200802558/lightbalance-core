"""代码编辑工具 - 让 Plaw 具备搜索、编辑、检查代码的能力"""

import os
import sys
import re
import fnmatch
import subprocess
from datetime import datetime

from core.tools import register_tool


def _get_project_root() -> str:
    """获取项目根目录"""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── search_in_files ──────────────────────────────────────

def search_in_files(pattern: str, path: str = ".", glob: str = "*.py") -> str:
    """在代码中搜索文本（类似 grep）"""
    root = _get_project_root()
    search_dir = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isdir(search_dir):
        return f"路径不存在: {search_dir}"

    results = []
    for dirpath, dirnames, filenames in os.walk(search_dir):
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
            except Exception:
                pass
            if len(results) >= 50:
                break
        if len(results) >= 50:
            break

    if not results:
        return f"未找到匹配「{pattern}」的内容。"
    return f"搜索「{pattern}」找到 {len(results)} 处:\n" + "\n".join(results)


register_tool("search_in_files", "在代码文件中搜索文本（支持正则），返回文件名+行号+内容", {
    "type": "object",
    "properties": {
        "pattern": {"type": "string", "description": "搜索的文本或正则表达式"},
        "path": {"type": "string", "description": "搜索路径，默认项目根目录"},
        "glob": {"type": "string", "description": "文件通配符，默认 *.py"},
    },
    "required": ["pattern"],
})


# ── find_files ───────────────────────────────────────────

def find_files(pattern: str, path: str = ".") -> str:
    """按名称模式搜索文件"""
    root = _get_project_root()
    search_dir = os.path.join(root, path) if not os.path.isabs(path) else path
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
        return f"未找到「{pattern}」。"
    return f"找到 {len(results)} 个文件:\n" + "\n".join(results[:100])


register_tool("find_files", "按文件名模式搜索文件，如 *.py, agent*, config*", {
    "type": "object",
    "properties": {
        "pattern": {"type": "string", "description": "文件名模式，如 *.py"},
        "path": {"type": "string", "description": "搜索目录"},
    },
    "required": ["pattern"],
})


# ── edit_file ────────────────────────────────────────────

def edit_file(path: str, old_str: str, new_str: str) -> str:
    """在文件中做精确文本替换"""
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"

    try:
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return f"读取失败: {e}"

    count = content.count(old_str)
    if count == 0:
        return "未找到要替换的文本，请检查 old_str 是否精确匹配（包括缩进和空格）。"
    if count > 1:
        return f"找到 {count} 处匹配，old_str 必须唯一。请提供更多上下文。"

    new_content = content.replace(old_str, new_str, 1)
    try:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(new_content)
        rel = os.path.relpath(full_path, root)
        return f"已编辑 {rel}，替换 1 处。"
    except Exception as e:
        return f"写入失败: {e}"


register_tool("edit_file", "在文件中执行精确文本替换，用于修改代码。old_str 必须在文件中唯一存在。", {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "文件路径"},
        "old_str": {"type": "string", "description": "要被替换的精确文本（必须唯一）"},
        "new_str": {"type": "string", "description": "替换后的新文本"},
    },
    "required": ["path", "old_str", "new_str"],
})


# ── read_file_range ──────────────────────────────────────

def read_file_range(path: str, start_line: int = 1, end_line: int = None) -> str:
    """读取文件指定行范围"""
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        return f"读取失败: {e}"

    total = len(lines)
    start = max(0, start_line - 1)
    end = end_line if end_line else total
    selected = lines[start:end]
    result = [f"{os.path.relpath(full_path, root)} (行 {start_line}-{min(end, total)}/{total}):"]
    for i, line in enumerate(selected, start_line):
        result.append(f"  {i:4d}: {line.rstrip()}")
    return "\n".join(result)


register_tool("read_file_range", "读取文件的指定行范围，适合查看代码特定部分", {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "文件路径"},
        "start_line": {"type": "integer", "description": "起始行号，默认 1"},
        "end_line": {"type": "integer", "description": "结束行号，默认到文件末尾"},
    },
    "required": ["path"],
})


# ── check_syntax ─────────────────────────────────────────

def check_syntax(path: str) -> str:
    """检查 Python 文件语法"""
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"
    r = subprocess.run(
        [sys.executable, "-m", "py_compile", full_path],
        capture_output=True, text=True, timeout=10,
    )
    rel = os.path.relpath(full_path, root)
    if r.returncode == 0:
        return f"语法检查通过: {rel}"
    return f"语法错误:\n{r.stderr.strip() or r.stdout.strip()}"


register_tool("check_syntax", "检查 Python 文件的语法是否正确，修改代码后建议调用", {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "文件路径"},
    },
    "required": ["path"],
})


# ── backup_file ──────────────────────────────────────────

def backup_file(path: str) -> str:
    """备份文件到 backups/"""
    root = _get_project_root()
    full_path = os.path.join(root, path) if not os.path.isabs(path) else path
    if not os.path.isfile(full_path):
        return f"文件不存在: {full_path}"
    backups_dir = os.path.join(root, "backups")
    os.makedirs(backups_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = os.path.relpath(full_path, root).replace("\\", "_").replace("/", "_")
    backup_path = os.path.join(backups_dir, f"{ts}_{safe_name}")
    try:
        import shutil
        shutil.copy2(full_path, backup_path)
        return f"已备份: {os.path.relpath(backup_path, root)}"
    except Exception as e:
        return f"备份失败: {e}"


register_tool("backup_file", "修改前备份文件到 backups/ 目录，方便回滚", {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "要备份的文件路径"},
    },
    "required": ["path"],
})
