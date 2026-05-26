#!/usr/bin/env python
"""⚡ 轻衡系统 — 唯一启动入口

双击运行 → 守护程序进系统托盘 → 右键菜单管理一切。
.pyw 后缀 = 无控制台窗口。
"""

import sys, os, traceback

_ERROR_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guardian", "startup_error.log")


def _alert_full(title: str, message: str):
    """启动期错误弹窗（运行后错误走 error_channel）"""
    try:
        from guardian.error_dialog import show_error
        show_error(title, message, traceback.format_exc(), _ERROR_LOG)
    except Exception:
        try:
            import tkinter
            from tkinter import messagebox
            root = tkinter.Tk()
            root.withdraw()
            messagebox.showerror(title, message + "\n\n(无法加载错误详情窗口)")
            root.destroy()
        except Exception:
            pass
    try:
        os.makedirs(os.path.dirname(_ERROR_LOG), exist_ok=True)
        with open(_ERROR_LOG, "w", encoding="utf-8") as f:
            f.write(f"{title}\n{'='*60}\n{message}\n\n")
            traceback.print_exc(file=f)
    except Exception:
        pass


def main():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from guardian.error_channel import EC, capture_exception
        from guardian.tray import run
        run()
    except ImportError as e:
        _alert_full(
            "轻衡系统 · 启动失败",
            f"缺少依赖模块：{e}\n\n"
            f"可能原因：PySide6 未安装\n"
            f"解决办法：pip install pyside6"
        )
    except Exception:
        _alert_full("轻衡系统 · 启动异常", "启动过程中发生未预期的错误，详情如下：")


if __name__ == "__main__":
    main()
