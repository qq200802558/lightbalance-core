"""轻衡守护托盘 — 核心实现

被 guardian/daemon.pyw 和 light.pyw 调用。
设计原则：一旦稳定，永不修改。是整个系统的信任锚点。
"""

import sys
import os
import json
import time
import subprocess
import threading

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
        return {"launched": [], "auto_once": [], "crash_count": 0}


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


# ── 崩溃检测（不自动重启 gui_b，它是一次性窗口） ──

def check_all():
    global _crash
    s = _state()

    for name in list(_procs.keys()):
        alive = _alive(name)
        if not alive:
            log(f"⚠️ {name} 已停止")
            _crash += 1
            _procs.pop(name, None)
            # gui_b 一次性窗口，永不自动重启
            if name == "gui_b":
                s["auto_once"] = [x for x in s.get("auto_once", []) if x != "gui_b"]
                continue
            if name == "gui_a":
                launch_gui_a()
            elif name in ("vA", "vB"):
                launch_instance(name)

    s["crash_count"] = _crash
    _save_state(s)


# ── 桌面悬浮球（看门狗指示灯） ──────────────────────

class _Badge:
    """桌面右下角悬浮状态球 — 托盘被 Win10/11 隐藏时也能看到"""

    _widget = None

    @classmethod
    def create(cls, status_getter, menu):
        """创建或返回已有悬浮球"""
        if cls._widget is not None:
            return cls._widget
        from PySide6.QtWidgets import QWidget, QMenu
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtGui import QPainter, QColor, QFont, QMouseEvent, QCursor
        from PySide6.QtGui import QGuiApplication

        class _CircleBadge(QWidget):
            def __init__(self):
                super().__init__()
                self._get_status = status_getter
                self._menu_ref = menu
                self._hovered = False
                self._drag_pos = None
                self.setWindowFlags(
                    Qt.WindowType.FramelessWindowHint |
                    Qt.WindowType.WindowStaysOnTopHint |
                    Qt.WindowType.Tool |
                    Qt.WindowType.X11BypassWindowManagerHint
                )
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
                self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
                self.setFixedSize(28, 28)
                self._font = QFont("Segoe UI", 8)
                self._pos_from_right = 12
                self._pos_from_bottom = 48
                self._reposition()
                self._flash_timer = QTimer()
                self._flash_timer.timeout.connect(self.update)
                self._flash_timer.start(1000)

            def _reposition(self):
                screen = QGuiApplication.primaryScreen()
                if screen:
                    g = screen.availableGeometry()
                    self.move(g.right() - self._pos_from_right - self.width(),
                              g.bottom() - self._pos_from_bottom - self.height())

            def paintEvent(self, event):
                from guardian.resources.icon import COLORS
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                _, color_key = self._get_status()
                color = COLORS.get(color_key, COLORS["stopped"])
                c = QColor(color)
                c.setAlpha(220 if not self._hovered else 255)
                painter.setBrush(c)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(2, 2, 24, 24)
                if self._hovered:
                    painter.setPen(QColor(255, 255, 255, 200))
                    painter.setFont(self._font)
                    painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "●")
                painter.end()

            def enterEvent(self, event):
                self._hovered = True
                self.update()

            def leaveEvent(self, event):
                self._hovered = False
                self.update()

            def mousePressEvent(self, event: QMouseEvent):
                if event.button() == Qt.MouseButton.LeftButton:
                    self._drag_pos = event.globalPosition().toPoint()
                elif event.button() == Qt.MouseButton.RightButton:
                    m = self._menu_ref() if callable(self._menu_ref) else self._menu_ref
                    if m:
                        m.exec(QCursor.pos())

            def mouseMoveEvent(self, event: QMouseEvent):
                if self._drag_pos:
                    delta = event.globalPosition().toPoint() - self._drag_pos
                    self.move(self.pos() + delta)
                    self._drag_pos = event.globalPosition().toPoint()

            def mouseReleaseEvent(self, event):
                self._drag_pos = None

            def wheelEvent(self, event):
                self.hide()

        cls._widget = _CircleBadge()
        return cls._widget

    @classmethod
    def show(cls):
        if cls._widget:
            cls._widget._reposition()
            cls._widget.show()
            cls._widget.raise_()

    @classmethod
    def hide(cls):
        if cls._widget:
            cls._widget.hide()

    @classmethod
    def update_color(cls):
        if cls._widget:
            cls._widget.update()

    @classmethod
    def destroy(cls):
        if cls._widget:
            cls._widget.deleteLater()
            cls._widget = None


# ── 托盘 UI ─────────────────────────────────────────

def run():
    try:
        from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QIcon
        from guardian.resources.icon import COLORS, create_circle_pixmap
    except ImportError:
        log("需要安装 PySide6: pip install pyside6")
        raise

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
    menu.addAction("🚪 退出守护").triggered.connect(lambda: (_Badge.destroy(), _stop_all(), app.quit()))
    tray.setContextMenu(menu)

    # 托盘点击：左键/双击显示/隐藏悬浮球
    def _toggle_badge():
        if _Badge._widget and _Badge._widget.isVisible():
            _Badge.hide()
        else:
            _Badge.show()
    tray.activated.connect(lambda reason: (
        _toggle_badge() if reason in (
            tray.ActivationReason.Trigger if hasattr(tray, 'ActivationReason') else
            tray.ActivationReason.DoubleClick if hasattr(tray, 'ActivationReason') else
            0
        ) else None
    ))

    # ── 状态聚合 ──
    _current_color = "stopped"
    _current_text = "● 空闲"

    def _get_status():
        return _current_text, _current_color

    def tick():
        nonlocal _current_color, _current_text
        check_all()
        alive = [k for k in _procs if _alive(k)]
        n = len(alive)
        if n == 0:
            c, s = COLORS["stopped"], "● 空闲"
        elif n == 1:
            c, s = COLORS["warning"], f"● 1 个运行"
        else:
            c, s = COLORS["running"], f"● {n} 个运行"
        _current_color, _current_text = c, s

        pix = create_circle_pixmap(c)
        if pix:
            tray.setIcon(QIcon(pix))
        tray.setToolTip(f"轻衡守护 · {s}")
        status_item.setText(s)

        _Badge.update_color()

    _timer = QTimer()
    _timer.timeout.connect(tick)
    _timer.start(1000)

    # ── 启动悬浮球 ──
    _Badge.create(_get_status, lambda: tray.contextMenu())
    _Badge.show()
    log("悬浮球就绪")

    # ── 自动启动 gui_b（仅一次） ──
    def _auto_launch():
        s = _state()
        if "gui_b" not in s.get("auto_once", []):
            log("自动启动 GUI B（增强版）")
            launch_gui_b()
            s["auto_once"] = s.get("auto_once", []) + ["gui_b"]
            _save_state(s)

    QTimer.singleShot(500, _auto_launch)

    tray.show()
    log("守护托盘就绪")

    # ── 启动通知（气泡） ──
    QTimer.singleShot(800, lambda: tray.showMessage(
        "轻衡守护", "已在后台运行 · 右下角悬浮球常亮 ✓",
        QSystemTrayIcon.MessageIcon.Information, 3000
    ))

    sys.exit(app.exec())


# 退出抢救：如果 sys.exit 没走通，确保进程清理
import atexit
atexit.register(_stop_all)
