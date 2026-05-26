"""错误弹窗 — 供 .pyw 入口调用（无第三方依赖）

用 tkinter 做一个带滚动条的大文本框弹窗，显示完整错误详情。
"""

import tkinter
from tkinter import scrolledtext
import traceback as tb_mod
import os
import sys
import threading


def show_error(title: str, message: str, detail: str = "", log_path: str = ""):
    """弹出一个大窗口，显示完整的错误信息

    参数：
      title:   窗口标题
      message: 简短错误摘要（头部显示）
      detail:  详细 traceback（滚动文本框显示）
      log_path: 同时写入的日志文件路径（可选）
    """
    root = tkinter.Tk()
    root.title(title)
    root.minsize(600, 400)
    root.geometry("700x500+200+100")

    # 让窗口置顶
    root.attributes("-topmost", True)

    # 头部：错误摘要
    header = tkinter.Frame(root, bg="#2d2d2d", padx=16, pady=12)
    header.pack(fill="x")
    tkinter.Label(
        header, text=message, fg="#f38ba8", bg="#2d2d2d",
        font=("Microsoft YaHei", 11, "bold"), wraplength=640, justify="left"
    ).pack(anchor="w")

    # 分隔线
    tkinter.Frame(root, height=1, bg="#555").pack(fill="x")

    # 文本框：详细错误
    text_area = scrolledtext.ScrolledText(
        root, wrap="word", font=("Consolas", 10),
        bg="#1e1e1e", fg="#e4e4e4", insertbackground="white",
        padx=12, pady=12, relief="flat", borderwidth=0,
    )
    text_area.pack(fill="both", expand=True, padx=8, pady=8)

    full_text = message
    if detail:
        full_text += "\n\n" + ("─" * 50) + "\n" + detail
    text_area.insert("1.0", full_text)
    text_area.configure(state="disabled")

    # 底部按钮栏
    btn_frame = tkinter.Frame(root, bg="#2d2d2d", padx=12, pady=8)
    btn_frame.pack(fill="x")

    def _open_file():
        if log_path:
            try:
                os.startfile(log_path)
            except Exception:
                pass

    def _copy():
        root.clipboard_clear()
        root.clipboard_append(full_text)

    btn_style = {"bg": "#444", "fg": "white", "font": ("Microsoft YaHei", 10), "padx": 14, "pady": 4, "relief": "flat", "cursor": "hand2"}

    if log_path and os.path.isfile(log_path) and hasattr(os, "startfile"):
        tkinter.Button(btn_frame, text="📂 打开日志文件", command=_open_file, **btn_style).pack(side="left", padx=4)
    tkinter.Button(btn_frame, text="📋 复制全部", command=_copy, **btn_style).pack(side="left", padx=4)
    tkinter.Button(btn_frame, text="✕ 关闭", command=root.destroy, **btn_style).pack(side="right", padx=4)

    root.mainloop()


def show_error_with_traceback(title: str, message: str, log_path: str = ""):
    """便捷函数：自动捕获当前异常栈"""
    detail = tb_mod.format_exc()
    if log_path:
        try:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            with open(log_path + ".traceback", "w", encoding="utf-8") as f:
                f.write(f"{title}\n{'='*60}\n{message}\n\n")
                tb_mod.print_exc(file=f)
        except Exception:
            pass
    show_error(title, message, detail, log_path)


def _exception_dialog(exc_type, exc_value, exc_tb, log_path=""):
    """统一的异常弹窗：写日志 + 弹出错误对话框"""
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n{'='*60}\n")
                f.write(f"未处理异常 [{exc_type.__name__}]: {exc_value}\n")
                tb_mod.print_tb(exc_tb, file=f)
                f.write(f"{'='*60}\n")
        except Exception:
            pass
    try:
        show_error(
            "轻衡系统 · 未处理异常",
            f"{exc_type.__name__}: {exc_value}",
            "".join(tb_mod.format_exception(exc_type, exc_value, exc_tb)),
            log_path,
        )
    except Exception:
        pass


def setup_excepthook(source: str = "app"):
    """安装全局异常钩子，所有未捕获异常自动弹窗

    应在主线程入口尽早调用，同时安装 sys.excepthook 和 threading.excepthook。
    """
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_path = os.path.join(ROOT, "debug_err.log")

    def _hook(exc_type, exc_value, exc_tb):
        _exception_dialog(exc_type, exc_value, exc_tb, log_path)

    sys.excepthook = _hook

    def _thread_hook(args):
        exc_type, exc_value, exc_tb = args.exc_type, args.exc_value, args.exc_traceback
        if exc_type is not None:
            _hook(exc_type, exc_value, exc_tb)

    threading.excepthook = _thread_hook
