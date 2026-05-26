#!/usr/bin/env python
"""轻衡守护 — 双击进托盘（无控制台窗口）

启动错误走统一错误通道。
"""

import sys, os, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    try:
        from guardian.error_channel import EC, capture_exception
        from guardian.tray import run
        run()
    except ImportError as e:
        _alert_full(
            "轻衡守护 · 启动失败",
            f"缺少依赖模块：{e}\n\n"
            f"可能原因：PySide6 未安装\n"
            f"解决办法：pip install pyside6"
        )
    except Exception:
        _alert_full("轻衡守护 · 启动异常", "启动过程中发生未预期的错误，详情如下：")


def _alert_full(title: str, message: str):
    _LOG = os.path.join(os.path.dirname(__file__), "startup_error.log")
    try:
        from guardian.error_dialog import show_error
        show_error(title, message, traceback.format_exc(), _LOG)
    except Exception:
        try:
            import tkinter
            from tkinter import messagebox
            root = tkinter.Tk()
            root.withdraw()
            messagebox.showerror(title, message)
            root.destroy()
        except Exception:
            pass
    try:
        os.makedirs(os.path.dirname(_LOG), exist_ok=True)
        with open(_LOG, "w", encoding="utf-8") as f:
            f.write(f"{title}\n{'='*60}\n{message}\n\n")
            traceback.print_exc(file=f)
    except Exception:
        pass


if __name__ == "__main__":
    main()
