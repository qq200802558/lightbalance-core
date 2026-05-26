"""轻衡系统 A 界面 — 增强版聊天窗口（五元素闭环）

ChatWindow: FiveElementsAgent + 数据流可视化 + 工作流面板
启动命令:
  py -m app.gui_a
"""

import sys
import os


def _safe_print(*args, **kwargs):
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        try:
            out = " ".join(str(a).encode("utf-8", errors="replace").decode("gbk", errors="replace") for a in args)
            print(out, **kwargs)
        except Exception:
            pass


def run():
    # 防重复启动检查
    from guardian.singleton import ensure_single_instance
    ensure_single_instance("lightbalance_gui_a")
    
    from guardian.error_dialog import setup_excepthook
    setup_excepthook("gui_a")

    ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, ROOT_DIR)

    PANEL_PORT = 5173
    try:
        from core.state_bus.server import start_server
        start_server(host="127.0.0.1", port=PANEL_PORT, debug=False)
        _safe_print(f"[状态面板] http://127.0.0.1:{PANEL_PORT}")
    except Exception as e:
        _safe_print(f"[!] 状态面板启动失败: {e}")

    try:
        from ui.chat_window import run as _run
        _run()
    except ImportError as e:
        from guardian.error_dialog import show_error
        show_error("轻衡系统 · 启动失败", f"缺少依赖模块: {e}\n\npip install pyside6")
        sys.exit(1)
    except Exception:
        sys.exit(1)


if __name__ == "__main__":
    run()
