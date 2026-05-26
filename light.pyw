#!/usr/bin/env python
"""⚡ 轻衡系统 — 唯一启动入口

双击运行 → 守护程序进系统托盘 → 右键菜单管理一切。
.pyw 后缀 = 无控制台窗口。启动错误会弹出提示框。
"""

import sys, os, traceback

_ERROR_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guardian", "startup_error.log")


def _alert(title: str, msg: str):
    """弹窗显示错误（不依赖 PySide6）"""
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror(title, msg)
        root.destroy()
    except Exception:
        pass
    # 同时写入日志
    try:
        with open(_ERROR_LOG, "w", encoding="utf-8") as f:
            f.write(f"{title}\n{msg}\n")
    except Exception:
        pass


def main():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from guardian.tray import run
        run()
    except ImportError as e:
        _alert(
            "轻衡系统 · 启动失败",
            f"缺少依赖模块:\n\n{e}\n\n"
            f"可能原因：PySide6 未安装\n"
            f"解决办法：pip install pyside6\n\n"
            f"详细日志: {_ERROR_LOG}"
        )
    except Exception as e:
        _alert(
            "轻衡系统 · 启动异常",
            f"{type(e).__name__}: {e}\n\n"
            f"详细日志: {_ERROR_LOG}"
        )
        traceback.print_exc()
        with open(_ERROR_LOG, "a", encoding="utf-8") as f:
            traceback.print_exc(file=f)


if __name__ == "__main__":
    main()
