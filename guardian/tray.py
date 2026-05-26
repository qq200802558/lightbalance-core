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
import traceback as tb_mod

from guardian.error_channel import EC
from guardian.singleton import ensure_single_instance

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
    
    # 修复 Qt DPI 问题 - 在启动 GUI 进程时设置必要的环境变量
    env['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
    env['QT_SCALE_FACTOR'] = '1'
    env['QT_ENABLE_HIGHDPI_SCALING'] = '0'
    env['QT_DPI_AWARENESS'] = '0'
    
    try:
        p = subprocess.Popen(
            [sys.executable, "-m", mod], cwd=ROOT, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
        _procs[name] = p
        log(f"启动 {name}  ({mod})  PID={p.pid}")
        EC.emit_info("guardian", f"启动 {name}  ({mod})  PID={p.pid}")

        # 后台读取 stderr，实时喂入错误通道
        def _pipe_stderr():
            try:
                for line in iter(p.stderr.readline, ""):
                    if line.strip():
                        EC.emit_warning(name, line.strip())
            except Exception:
                pass
            finally:
                # 进程退出后，检查是否有完整错误
                ret = p.poll()
                if ret is not None and ret != 0 and ret not in (0, -15, 0xC000013A):
                    EC.emit_error("guardian", f"{name} 异常退出 (code={ret})")

        t = threading.Thread(target=_pipe_stderr, daemon=True)
        t.start()
        # 同样捕获 stdout 中的 ERROR/WARNING 行
        def _pipe_stdout():
            try:
                for line in iter(p.stdout.readline, ""):
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("❌") or line.startswith("ERROR") or "Traceback" in line:
                        EC.emit_error(name, line)
                    elif line.startswith("⚠️") or line.startswith("WARNING"):
                        EC.emit_warning(name, line)
                    elif line.startswith("✅"):
                        EC.emit_info(name, line)
            except Exception:
                pass

        t2 = threading.Thread(target=_pipe_stdout, daemon=True)
        t2.start()
        return True
    except Exception as e:
        msg = f"启动 {name} 失败: {e}"
        log(msg)
        EC.emit_error("guardian", msg, tb_mod.format_exc())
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


# ── 崩溃检测（仅 A/B 实例自恢复，GUI 窗口关闭不重开） ──

def check_all():
    global _crash
    s = _state()

    for name in list(_procs.keys()):
        alive = _alive(name)
        if not alive:
            log(f"⚠️ {name} 已停止")
            _crash += 1
            _procs.pop(name, None)
            EC.emit_warning("guardian", f"{name} 已停止 (crash #{_crash})")
            # GUI 窗口：用户手动关闭的，永不自动重启
            if name in ("gui_a", "gui_b"):
                s["auto_once"] = [x for x in s.get("auto_once", []) if x != name]
                continue
            # A/B 实例：核心进程，自动恢复
            if name in ("vA", "vB"):
                EC.emit_info("guardian", f"自动恢复 {name}")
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
        from PySide6.QtWidgets import QWidget, QMenu, QHBoxLayout, QPushButton
        from PySide6.QtCore import Qt, QTimer, QPropertyAnimation
        from PySide6.QtGui import QPainter, QColor, QFont, QMouseEvent, QCursor, QAction, QPen
        from PySide6.QtGui import QGuiApplication

        # ── 控制条：左键点击展开 ──
        class _ControlBar(QWidget):
            def __init__(self, badge):
                super().__init__()
                self._badge = badge
                self.setWindowFlags(
                    Qt.WindowType.FramelessWindowHint |
                    Qt.WindowType.WindowStaysOnTopHint |
                    Qt.WindowType.Tool |
                    Qt.WindowType.X11BypassWindowManagerHint
                )
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
                self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
                self.setFixedSize(200, 36)
                self._build_ui()
                self._hide_timer = QTimer()
                self._hide_timer.setSingleShot(True)
                self._hide_timer.timeout.connect(self.hide)

            def _build_ui(self):
                layout = QHBoxLayout(self)
                layout.setContentsMargins(4, 2, 4, 2)
                layout.setSpacing(4)
                btn_b = QPushButton("▶ B")
                btn_a = QPushButton("◈ A")
                btn_stop = QPushButton("⏹")
                btn_quit = QPushButton("✕")
                style = (
                    "QPushButton { background:#3a3a3a; color:#eee; border:none; "
                    "border-radius:4px; padding:3px 8px; font:9pt 'Microsoft YaHei'; }"
                    "QPushButton:hover { background:#555; }"
                )
                for b in (btn_b, btn_a, btn_stop, btn_quit):
                    b.setStyleSheet(style)
                    b.setFixedHeight(28)
                    layout.addWidget(b)
                btn_a.clicked.connect(lambda: (launch_gui_a(), self.hide()))
                btn_b.clicked.connect(lambda: (launch_gui_b(), self.hide()))
                btn_stop.clicked.connect(lambda: (_stop_all(), self._refresh()))
                btn_quit.clicked.connect(lambda: (_Badge.destroy(), _stop_all(), QApplication.quit()))

            def show_next_to(self, badge_widget):
                p = badge_widget.pos()
                self.move(p.x() - self.width() - 4, p.y() + (badge_widget.height() - self.height()) // 2)
                self.show()
                self.raise_()
                self._schedule_hide()

            def _schedule_hide(self):
                self._hide_timer.start(5000)

            def _refresh(self):
                self._hide_timer.start(5000)

            def enterEvent(self, event):
                self._hide_timer.stop()

            def leaveEvent(self, event):
                self._schedule_hide()

            def paintEvent(self, event):
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setBrush(QColor(30, 30, 30, 210))
                painter.setPen(QPen(QColor(80, 80, 80, 160), 1))
                painter.drawRoundedRect(self.rect().adjusted(1, 1, -2, -2), 8, 8)
                painter.end()

        # ── 悬浮球本体 ──
        class _CircleBadge(QWidget):
            def __init__(self):
                super().__init__()
                self._get_status = status_getter
                self._menu_ref = menu
                self._hovered = False
                self._drag_pos = None
                self._click_drag_threshold = 5
                self._press_pos = None
                self._flash_phase = 0
                self._flashing = True
                self._flash_count = 0
                self._bar = None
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

                # 启动闪烁动画
                self._flash_timer = QTimer()
                self._flash_timer.timeout.connect(self._flash_tick)
                self._flash_timer.start(120)

            def _flash_tick(self):
                self._flash_count += 1
                self._flash_phase = (self._flash_phase + 1) % 4
                self.update()
                if self._flash_count > 30:
                    self._flashing = False
                    self._flash_timer.stop()
                    self._flash_timer.timeout.disconnect()
                    # 恢复为正常刷新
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
                if self._flashing:
                    # 闪烁：alpha 在 120-255 之间跳动
                    alphas = [180, 255, 140, 255]
                    c.setAlpha(alphas[self._flash_phase % 4])
                    # 闪烁时画两个同心圆（脉冲效果）
                    painter.setBrush(c)
                    painter.setPen(QPen(QColor(color, 120), 2))
                    painter.drawEllipse(1, 1, 26, 26)
                    # 外圈脉冲
                    c2 = QColor(color)
                    c2.setAlpha(80)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(c2, 2))
                    painter.drawEllipse(0, 0, 28, 28)
                else:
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
                    self._press_pos = event.globalPosition().toPoint()
                    self._drag_pos = event.globalPosition().toPoint()
                elif event.button() == Qt.MouseButton.RightButton:
                    self._show_right_menu(event)

            def mouseMoveEvent(self, event: QMouseEvent):
                if self._drag_pos:
                    delta = (event.globalPosition().toPoint() - self._drag_pos).manhattanLength()
                    if delta > self._click_drag_threshold:
                        moved = event.globalPosition().toPoint() - self._press_pos
                        self.move(self.pos() + moved)
                        self._press_pos = event.globalPosition().toPoint()
                        self._drag_pos = event.globalPosition().toPoint()
                        # 拖动时隐藏控制条
                        if self._bar:
                            self._bar.hide()

            def mouseReleaseEvent(self, event):
                if event.button() == Qt.MouseButton.LeftButton and self._press_pos:
                    delta = (event.globalPosition().toPoint() - self._press_pos).manhattanLength()
                    if delta < self._click_drag_threshold:
                        # 单击 → 展开/收起控制条
                        self._toggle_bar()
                self._drag_pos = None
                self._press_pos = None

            def _toggle_bar(self):
                if self._bar is None:
                    self._bar = _ControlBar(self)
                if self._bar.isVisible():
                    self._bar.hide()
                else:
                    self._bar.show_next_to(self)

            def wheelEvent(self, event):
                self.hide()
                if self._bar:
                    self._bar.hide()

            def _show_right_menu(self, event):
                m = QMenu(self)
                m.setStyleSheet(
                    "QMenu { background:#2d2d2d; border:1px solid #555; padding:4px; }"
                    "QMenu::item { color:#eee; padding:6px 20px; border-radius:3px; }"
                    "QMenu::item:selected { background:#444; }"
                )
                m.addAction("📋 错误日志中心").triggered.connect(
                    lambda: threading.Thread(target=show_viewer, daemon=True).start()
                )
                m.addSeparator()
                m.addAction("🚪 退出守护").triggered.connect(
                    lambda: (_Badge.destroy(), _stop_all(), QApplication.quit())
                )
                m.exec(event.globalPosition().toPoint())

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
            if cls._widget._bar:
                cls._widget._bar.deleteLater()
                cls._widget._bar = None
            cls._widget.deleteLater()
            cls._widget = None


# ── 托盘 UI ─────────────────────────────────────────

def run():
    # ── 防重复启动检查 ──
    ensure_single_instance("lightbalance_guardian")
    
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

    # 导入错误通道查看器
    from guardian.error_channel import show_viewer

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

    def _show_tk_viewer():
        threading.Thread(target=show_viewer, daemon=True).start()

    menu.addAction("📋 错误日志中心").triggered.connect(
        _show_tk_viewer
    )
    menu.addAction("📂 原始日志文件").triggered.connect(
        lambda: os.startfile(LOG_FILE) if hasattr(os, 'startfile') else None
    )
    menu.addSeparator()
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
        "轻衡守护 · 已就绪",
        "右下角悬浮球常亮 ✓  右键 → 错误日志中心查看所有异常",
        QSystemTrayIcon.MessageIcon.Information, 4000
    ))

    sys.exit(app.exec())


# 退出抢救：如果 sys.exit 没走通，确保进程清理
import atexit
atexit.register(_stop_all)
