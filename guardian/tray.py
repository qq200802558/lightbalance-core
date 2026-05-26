"""轻衡守护托盘 — 核心实现

被 guardian/daemon.pyw 和 light.pyw 调用。
设计原则：一旦稳定，永不修改。是整个系统的信任锚点。
"""

import sys
import os
import json
import time
import subprocess

GUARDIAN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(GUARDIAN_DIR)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

LOG_FILE = os.path.join(GUARDIAN_DIR, "guardian.log")


def log(msg: str):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass


# ── 状态/配置 ───────────────────────────────────────

def _cfg():
    return json.load(open(os.path.join(GUARDIAN_DIR, "config.json"), encoding="utf-8"))


def _state() -> dict:
    p = os.path.join(GUARDIAN_DIR, "state.json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"launched": [], "crash_count": 0}


def _save_state(s: dict):
    with open(os.path.join(GUARDIAN_DIR, "state.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


# ── 进程池 ──────────────────────────────────────────

_procs: dict[str, subprocess.Popen] = {}
_crash = 0


def _start(mod: str, name: str, env_add: dict = None) -> bool:
    if name in _procs and _procs[name].poll() is None:
        return True
    env = os.environ.copy()
    if env_add:
        env.update(env_add)
    try:
        p = subprocess.Popen([sys.executable, "-m", mod], cwd=ROOT, env=env)
        _procs[name] = p
        log(f"启动 {name}  ({mod})  PID={p.pid}")
        return True
    except Exception as e:
        log(f"启动 {name} 失败: {e}")
        return False


def _stop(name: str):
    p = _procs.pop(name, None)
    if p and p.poll() is None:
        try:
            p.terminate(); p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
        log(f"停止 {name}")


def _stop_all():
    for n in list(_procs.keys()):
        _stop(n)


def _alive(name: str) -> bool:
    p = _procs.get(name)
    return p is not None and p.poll() is None


# ── 快捷启动项 ──────────────────────────────────────

def launch_gui_a():
    _start("app.gui_a", "gui_a")


def launch_gui_b():
    _start("app.gui_b", "gui_b")


def launch_instance(vid: str):
    port = "9002" if vid == "vA" else "9001"
    _start(f"releases.{vid}.app.chat_app", vid, {"INSTANCE_ID": vid, "PEER_PORT": port})


def launch_vA():
    launch_instance("vA")


def launch_vB():
    launch_instance("vB")


def launch_both_instances():
    launch_vA()
    launch_vB()


# ── 崩溃检测 ────────────────────────────────────────

def check_all():
    global _crash
    s = _state()

    for name in list(_procs.keys()):
        alive = _alive(name)
        if not alive:
            log(f"⚠️ {name} 已停止")
            _crash += 1
            _procs.pop(name, None)
            # 自动重启
            if name == "gui_a":
                launch_gui_a()
            elif name == "gui_b":
                launch_gui_b()
            elif name in ("vA", "vB"):
                launch_instance(name)

    s["crash_count"] = _crash
    _save_state(s)


# ── 托盘 UI ─────────────────────────────────────────

def run():
    try:
        from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QIcon
        from guardian.resources.icon import COLORS, create_circle_pixmap
    except ImportError:
        log("需要安装 PySide6: pip install pyside6")
        print("[guardian] 需要安装 PySide6: pip install pyside6")
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    pixmap = create_circle_pixmap(COLORS["stopped"])
    icon = QIcon(pixmap) if pixmap else QIcon()
    tray = QSystemTrayIcon(icon)
    tray.setToolTip("轻衡守护")

    menu = QMenu()
    status_item = menu.addAction("● 空闲")
    status_item.setEnabled(False)
    menu.addSeparator()

    menu.addAction("🟦 启动 GUI A（经典版）").triggered.connect(launch_gui_a)
    menu.addAction("🟩 启动 GUI B（增强版）").triggered.connect(launch_gui_b)
    menu.addSeparator()
    menu.addAction("🔴 启动 vA 实例").triggered.connect(launch_vA)
    menu.addAction("🔴 启动 vB 实例").triggered.connect(launch_vB)
    menu.addAction("🔴 启动 A/B 双实例").triggered.connect(launch_both_instances)
    menu.addAction("⏹ 停止所有").triggered.connect(_stop_all)
    menu.addSeparator()
    menu.addAction("📋 日志").triggered.connect(
        lambda: os.startfile(LOG_FILE) if hasattr(os, 'startfile') else None
    )
    menu.addAction("🚪 退出守护").triggered.connect(lambda: (_stop_all(), app.quit()))
    tray.setContextMenu(menu)

    def tick():
        check_all()
        alive = [k for k in _procs if _alive(k)]
        n = len(alive)
        if n == 0:
            c, s = COLORS["stopped"], "● 空闲"
        elif n == 1:
            c, s = COLORS["warning"], f"● 1 个运行"
        else:
            c, s = COLORS["running"], f"● {n} 个运行"

        pix = create_circle_pixmap(c)
        if pix:
            tray.setIcon(QIcon(pix))
        tray.setToolTip(f"轻衡守护 · {s}")
        status_item.setText(s)

    QTimer().timeout.connect(tick)
    QTimer().start(1000)

    tray.show()
    log("守护托盘就绪")
    sys.exit(app.exec())
