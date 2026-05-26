#!/usr/bin/env python
"""轻衡守护 — 双击进托盘（无控制台窗口）

启动错误会弹出提示框。
"""

import sys, os, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    try:
        from guardian.tray import run
        run()
    except ImportError as e:
        _alert(
            "轻衡守护 · 启动失败",
            f"缺少依赖模块:\n\n{e}\n\n"
            f"可能原因：PySide6 未安装\n"
            f"解决办法：pip install pyside6"
        )
    except Exception as e:
        _alert("轻衡守护 · 启动异常", f"{type(e).__name__}: {e}")
        traceback.print_exc()


def _alert(title: str, msg: str):
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror(title, msg)
        root.destroy()
    except Exception:
        pass
    try:
        with open(os.path.join(os.path.dirname(__file__), "startup_error.log"), "w", encoding="utf-8") as f:
            f.write(f"{title}\n{msg}\n")
    except Exception:
        pass


if __name__ == "__main__":
    main()
