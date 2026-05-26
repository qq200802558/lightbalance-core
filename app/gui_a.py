"""轻衡系统 A 界面 — 经典三栏布局（传统 Agent）

main_window: QSplitter 文件浏览器 + 对话 + 输出面板
启动命令:
  py -m app.gui_a
"""

import sys
import os
import traceback

def run():
    _global_excepthook = _make_excepthook()
    sys.excepthook = _global_excepthook

    ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, ROOT_DIR)

    PANEL_PORT = 5173
    try:
        from core.state_bus.server import start_server
        start_server(host="127.0.0.1", port=PANEL_PORT, debug=False)
        print(f"🌐 状态面板: http://127.0.0.1:{PANEL_PORT}")
    except Exception as e:
        print(f"⚠️ 状态面板启动失败: {e}")

    try:
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{PANEL_PORT}")
    except Exception:
        pass

    from ui.main_window import run as _run
    _run()


def _make_excepthook():
    def _hook(exc_type, exc_value, exc_tb):
        log_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "debug_err.log"
        )
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n{'='*60}\n")
            f.write(f"未处理异常 [{exc_type.__name__}]: {exc_value}\n")
            traceback.print_tb(exc_tb, file=f)
            f.write(f"{'='*60}\n")
        print(f"❌ 未处理异常: {exc_type.__name__}: {exc_value}", file=sys.stderr)
    return _hook


if __name__ == "__main__":
    run()
