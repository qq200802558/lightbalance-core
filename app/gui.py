"""轻衡系统 - AI 个人助手 启动入口（GUI）"""

import sys
import os
import traceback

def _global_excepthook(exc_type, exc_value, exc_tb):
    log_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "debug_err.log")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"\n{'='*60}\n")
        f.write(f"未处理异常 [{exc_type.__name__}]: {exc_value}\n")
        traceback.print_tb(exc_tb, file=f)
        f.write(f"{'='*60}\n")
    print(f"❌ 未处理异常: {exc_type.__name__}: {exc_value}", file=sys.stderr)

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

from ui.main_window import run

if __name__ == "__main__":
    run()
