"""Plaw 安全监控 — 核心文件完整性保护

工作方式：
- 启动时核验所有核心文件的 SHA256 指纹并缓存
- 每次 execute_tool 调用后自动检查是否有文件被篡改
- 发现篡改只记录日志，不自动修复（AI 不动核心文件）
- 系统毁灭级命令黑名单
"""

import os
import hashlib
import logging
from datetime import datetime

# ── 日志 ──
SECURITY_LOG = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "debug_err.log"
)

logging.basicConfig(
    filename=SECURITY_LOG,
    level=logging.WARNING,
    format="%(asctime)s [SECURITY] %(message)s",
)


# ── 受保护的核心文件 ──
PROTECTED_PATHS = [
    "core/agent.py",
    "core/base_tools.py",
    "core/llm.py",
    "core/skill_engine.py",
    "core/security.py",          # 保护自身
    "core/tools/__init__.py",
    "core/tools/run_skill.py",
    "core/plan_manager.py",
    "config.py",
    "config.json",
    "main.py",
    "skills/index.json",
]


# ── 系统毁灭级命令模式 ──
# 这些命令一旦被执行可能破坏整个操作系统
SYSTEM_KILLER_PATTERNS = [
    # Linux 删库跑路
    "rm -rf /", "rm -rf /*", "rm -rf --no-preserve-root",
    # Windows 毁灭
    "format c:", "format d:", "format e:",
    "del /f /s /q c:", "del /f /s /q d:",
    "rmdir /s /q c:", "rmdir /s /q d:",
    "diskpart", "clean all",
    # BIOS / 固件
    "flash", "bios",
    # 权限提升
    "sudo rm -rf", "sudo dd",
    # 文件系统损坏
    "mkfs", "fdisk", "mkswap",
    "dd if=/dev/zero", "dd if=/dev/random",
    # 网络攻击
    "> /dev/sda", "> /dev/hda",
    # Fork 炸弹
    ":(){ :|:& };:",
    "while true; do mkdir",
]

# ── 运行时文件指纹缓存 ──
_FILE_HASHES = {}
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sha256(path: str) -> str:
    """计算文件的 SHA256 指纹"""
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception:
        return None


def checkin() -> str:
    """启动时核验：记录所有核心文件指纹。返回核验摘要"""
    lines = []
    clean = True
    for rel in PROTECTED_PATHS:
        full = os.path.join(_ROOT, rel.replace("/", os.sep))
        if not os.path.isfile(full):
            lines.append(f"  ⚠️ 文件不存在: {rel}")
            clean = False
            continue
        h = _sha256(full)
        _FILE_HASHES[rel] = h
        lines.append(f"  ✅ {rel}")
    if clean:
        summary = f"[SECURITY] 完整性核验通过，{len(_FILE_HASHES)} 个核心文件已注册指纹"
    else:
        summary = f"[SECURITY] ⚠️ 完整性核验发现缺失文件，请检查"
    with open(SECURITY_LOG, "a", encoding="utf-8") as f:
        f.write(f"\n{datetime.now().isoformat()} {summary}\n")
    return summary + "\n" + "\n".join(lines)


def patrol() -> list:
    """运行时巡逻：检查是否有核心文件被修改。返回变更记录列表"""
    changes = []
    for rel, old_hash in list(_FILE_HASHES.items()):
        full = os.path.join(_ROOT, rel.replace("/", os.sep))
        if not os.path.isfile(full):
            changes.append({"file": rel, "status": "deleted", "old_hash": old_hash})
            continue
        new_hash = _sha256(full)
        if new_hash != old_hash:
            changes.append({
                "file": rel,
                "status": "modified",
                "old_hash": old_hash,
                "new_hash": new_hash,
            })
            # 更新缓存
            _FILE_HASHES[rel] = new_hash
    if changes:
        for c in changes:
            msg = f"[SECURITY] ⛔ 核心文件被篡改: {c['file']} ({c['status']})"
            logging.warning(msg)
            with open(SECURITY_LOG, "a", encoding="utf-8") as f:
                f.write(f"\n{datetime.now().isoformat()} {msg}\n")
    return changes


def check_run_command(cmd: str) -> str:
    """检查命令行是否包含系统毁灭操作。返回 None 安全，否则拦截消息"""
    cmd_lower = cmd.lower().strip()
    for pattern in SYSTEM_KILLER_PATTERNS:
        if pattern.lower() in cmd_lower:
            msg = f"⛔ 安全拦截：命令包含系统毁灭操作「{pattern}」"
            logging.warning(f"[SECURITY] 拦截危险命令: {cmd[:200]}")
            return msg
    return None


def check_write_file(path: str) -> str:
    """检查写入目标是否在保护名单中"""
    # 统一为相对路径
    abs_path = path
    if not os.path.isabs(path):
        abs_path = os.path.join(_ROOT, path)
    try:
        rel = os.path.relpath(abs_path, _ROOT)
    except ValueError:
        rel = path
    rel = rel.replace("\\", "/")
    for protected in PROTECTED_PATHS:
        if protected == rel or rel.endswith(protected):
            msg = f"⛔ 安全拦截：禁止修改核心文件 {protected}"
            logging.warning(f"[SECURITY] 拦截写操作: {abs_path}")
            return msg
    return None
