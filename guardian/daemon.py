#!/usr/bin/env python3
"""轻衡守护程序 — 双实例保底 + 托盘监控

两种运行模式：
  python guardian/daemon.py            ← GUI 模式（系统托盘）
  python guardian/daemon.py --headless ← CLI 模式（无界面，纯日志）

设计原则：一旦稳定，永不修改。是整个系统的信任锚点。
"""

import sys
import os
import json
import time
import threading

GUARDIAN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(GUARDIAN_DIR)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from guardian.launcher import ProcessManager, load_config, load_state, save_state, read_request


def get_status_text() -> str:
    """生成当前状态的文本摘要"""
    state = load_state()
    instances = state.get("instances", {})
    alive = [k for k, v in instances.items() if v.get("alive", False)]
    return f"存活: {len(alive)}/{len(load_config().get('instances', ['vA','vB']))} | 崩溃: {state.get('crash_count', 0)}次"


# ═══════════════════════════════════════════════════════
#  核心监控循环（GUI 和 CLI 模式共用）
# ═══════════════════════════════════════════════════════

class GuardianCore:
    """守护核心 — 不依赖任何 GUI 框架，两种模式共用"""

    def __init__(self):
        self.pm = ProcessManager()
        self.running = True

    def tick(self):
        """每秒执行一次的心跳检查"""
        state = load_state()
        if "instances" not in state:
            state["instances"] = {}
        instances = state["instances"]

        cfg = load_config()
        for vid in cfg.get("instances", ["vA", "vB"]):
            was_alive = instances.get(vid, {}).get("alive", False)
            is_alive = self.pm.check_heartbeat(vid)

            if vid not in instances:
                instances[vid] = {}
            instances[vid]["alive"] = is_alive
            instances[vid]["last_check"] = time.time()

            if not is_alive and was_alive:
                print(f"[guardian] ⚠️ {vid} 心跳丢失，尝试恢复...")
                result = self.pm.recover(vid)
                print(f"[guardian] 恢复结果: {result}")

        state["instances"] = instances
        save_state(state)

        # 检查主应用发送的请求
        req = read_request()
        if req.get("request") == "switch_version":
            target = req.get("target", "")
            print(f"[guardian] 收到切换请求 → {target}")
            self.pm.terminate_all()
            self.pm.launch(target)

    def run_loop(self, interval: float = 1.0):
        """主循环"""
        print(f"[guardian] 守护程序启动 ({'GUI' if _has_gui() else 'CLI'})")
        while self.running:
            try:
                self.tick()
                time.sleep(interval)
            except KeyboardInterrupt:
                print("\n[guardian] 收到退出信号")
                self.running = False
                self.pm.terminate_all()
                break
            except Exception as e:
                print(f"[guardian] 异常: {e}")
                time.sleep(interval)


def _has_gui():
    try:
        import PySide6  # noqa
        return True
    except ImportError:
        return False


# ═══════════════════════════════════════════════════════
#  CLI 模式
# ═══════════════════════════════════════════════════════

def run_headless():
    """无界面模式 — 纯控制台守护"""
    core = GuardianCore()
    core.run_loop()


# ═══════════════════════════════════════════════════════
#  GUI 模式（系统托盘）
# ═══════════════════════════════════════════════════════

def run_gui():
    """GUI 模式 — 系统托盘图标"""
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QIcon, QAction
    from guardian.resources.icon import COLORS, create_circle_pixmap

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    core = GuardianCore()
    pixmap = create_circle_pixmap(COLORS["running"])
    if pixmap:
        icon = QIcon(pixmap)
    else:
        icon = QIcon()
    tray = QSystemTrayIcon(icon)
    tray.setToolTip("轻衡守护 · 运行中")

    menu = QMenu()
    status_action = menu.addAction("状态: 检查中...")
    status_action.setEnabled(False)
    menu.addSeparator()

    menu.addAction("▶ 启动所有实例").triggered.connect(
        lambda: [core.pm.launch(v) for v in load_config().get("instances", ["vA", "vB"])]
    )
    menu.addAction("⏹ 停止所有实例").triggered.connect(core.pm.terminate_all)
    menu.addSeparator()
    menu.addAction("📋 查看日志").triggered.connect(lambda: print(get_status_text()))
    menu.addAction("🚪 退出守护").triggered.connect(app.quit)
    tray.setContextMenu(menu)

    def _tick():
        core.tick()
        state = load_state()
        instances = state.get("instances", {})
        alive_count = sum(1 for v in instances.values() if v.get("alive", False))
        total = len(load_config().get("instances", ["vA", "vB"]))

        if alive_count == total:
            color = COLORS["running"]
            status = f"● {alive_count}/{total} 运行中"
        elif alive_count > 0:
            color = COLORS["warning"]
            status = f"● {alive_count}/{total} (部分异常)"
        else:
            color = COLORS["error"]
            status = f"● {alive_count}/{total} (全部停止)"

        pix = create_circle_pixmap(color)
        if pix:
            tray.setIcon(QIcon(pix))
        tray.setToolTip(f"轻衡守护 · {status}")
        status_action.setText(f"状态: {status}")

    timer = QTimer()
    timer.timeout.connect(_tick)
    timer.start(1000)

    tray.show()
    sys.exit(app.exec())


# ═══════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════

def main():
    if "--headless" in sys.argv:
        run_headless()
    elif _has_gui():
        run_gui()
    else:
        print("[guardian] 未检测到 PySide6，启动 CLI 模式")
        print("[guardian] 提示: 安装 PySide6 获得系统托盘功能")
        run_headless()


if __name__ == "__main__":
    main()
