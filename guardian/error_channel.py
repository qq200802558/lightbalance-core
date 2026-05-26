"""统一错误通道 — 所有模块的日志/错误汇聚到此处

架构：
  任何模块 → ErrorChannel.emit() → 结构化日志文件 + 内存环形缓冲区
                                    → 可选弹窗
                                    → 自动匹配常见解决方案

用法：
  from guardian.error_channel import EC
  EC.error("gui_b", "连接失败", detail="...")
  EC.show_viewer()  # 打开日志查看器（tkinter）
"""

import sys
import os
import json
import time
import threading
import traceback as tb_mod
from collections import deque
from dataclasses import dataclass, field, asdict

CHANNEL_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(CHANNEL_DIR, "error_channel.jsonl")


# ── 常见错误 → 解决方案知识库 ─────────────────────

_COMMON_SOLUTIONS: list[tuple[list[str], str]] = [
    (["ModuleNotFoundError", "No module named 'PySide6'"],
     "pip install pyside6"),
    (["ModuleNotFoundError", "No module named 'openai'"],
     "pip install openai"),
    (["ModuleNotFoundError"],
     "pip install -r requirements.txt"),
    (["Address already in use", "端口被占用", "OSError: [Errno 98]"],
     "端口被占用，换个端口或杀掉占用进程：\n  netstat -ano | findstr :5173\n  taskkill /PID <PID> /F"),
    (["Connection refused", "连接被拒绝"],
     "目标服务没启动，先启动对应的服务端"),
    (["Timeout", "timed out", "超时"],
     "网络超时，检查网络连接或 API 地址是否正确"),
    (["cuDNN", "CUDA", "GPU"],
     "GPU 相关错误，尝试：\n  pip install torch --index-url https://download.pytorch.org/whl/cpu"),
    (["SyntaxError", "语法错误"],
     "代码有语法错误，检查最近的修改"),
    (["Permission denied", "权限不足"],
     "以管理员身份运行，或检查文件是否被占用"),
    (["Errno 111", "Connection refused"],
     "连接被拒绝，目标端口没开"),
    (["RecursionError", "递归过深"],
     "递归调用超出限制，检查是否有无限递归循环"),
    (["MemoryError", "内存不足"],
     "内存不足，关闭部分窗口或重启电脑"),
    (["FileNotFoundError", "No such file or directory"],
     "文件路径不对，检查路径是否存在"),
    (["Signal source has been deleted", "RuntimeError"],
     "Qt 对象被提前回收，检查临时对象是否忘了保持引用"),
    (["TLS", "SSL", "certificate"],
     "SSL 证书错误，尝试设置环境变量：\n  set SSL_CERT_FILE=..."),
]


def _match_solutions(error_text: str) -> list[str]:
    """在知识库中匹配常见解决方案"""
    results = []
    for patterns, solution in _COMMON_SOLUTIONS:
        if any(p.lower() in error_text.lower() for p in patterns):
            results.append(solution)
    return results


# ── 数据结构 ──────────────────────────────────────

@dataclass
class ErrorEvent:
    source: str          # "gui_a", "gui_b", "guardian", "vA", "cli", etc.
    level: str           # "ERROR", "WARNING", "INFO"
    message: str         # 简短描述
    detail: str = ""     # traceback 或详细日志
    suggestions: list = field(default_factory=list)
    timestamp: float = 0.0

    def to_dict(self):
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d: dict):
        return cls(**d)


# ── 错误通道（单例） ──────────────────────────────

class ErrorChannel:
    """统一错误通道 — 线程安全"""

    _lock = threading.Lock()
    _buffer: deque[ErrorEvent] = deque(maxlen=200)
    _listeners: list = []

    @classmethod
    def emit(cls, source: str, level: str, message: str,
             detail: str = "", show: bool = False):
        """发射一条日志/错误

        参数：
          source: 来源标识 (gui_a, gui_b, guardian, vA, vB ...)
          level:  ERROR / WARNING / INFO
          message: 简短描述
          detail:  traceback 或详细内容（可选）
          show:    True 时自动弹出查看器
        """
        event = ErrorEvent(
            source=source,
            level=level,
            message=message,
            detail=detail,
            suggestions=_match_solutions(message + "\n" + detail),
            timestamp=time.time(),
        )

        with cls._lock:
            cls._buffer.append(event)
            cls._write_log(event)
            for cb in cls._listeners:
                try:
                    cb(event)
                except Exception:
                    pass

        if show or level == "ERROR":
            cls._notify(event)

    @classmethod
    def emit_error(cls, source: str, message: str, detail: str = ""):
        """便捷：发射一条错误"""
        cls.emit(source, "ERROR", message, detail, show=True)

    @classmethod
    def emit_warning(cls, source: str, message: str, detail: str = ""):
        cls.emit(source, "WARNING", message, detail)

    @classmethod
    def emit_info(cls, source: str, message: str):
        cls.emit(source, "INFO", message)

    @classmethod
    def _write_log(cls, event: ErrorEvent):
        """追加到结构化日志文件"""
        try:
            os.makedirs(CHANNEL_DIR, exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
        except Exception:
            pass

    @classmethod
    def get_recent(cls, count: int = 100) -> list[ErrorEvent]:
        """获取最近的错误事件"""
        with cls._lock:
            return list(cls._buffer)[-count:]

    @classmethod
    def get_history(cls, count: int = 200) -> list[ErrorEvent]:
        """从日志文件读取历史记录"""
        results = []
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            results.append(ErrorEvent.from_dict(json.loads(line)))
                        except (json.JSONDecodeError, TypeError):
                            pass
                        if len(results) > count:
                            break
        except FileNotFoundError:
            pass
        return results[-count:]

    @classmethod
    def clear_log(cls):
        """清空日志文件"""
        with cls._lock:
            cls._buffer.clear()
            try:
                open(LOG_FILE, "w", encoding="utf-8").close()
            except Exception:
                pass

    @classmethod
    def _notify(cls, event: ErrorEvent):
        """有错误时尝试弹出通知（通过监听器实现）"""
        with cls._lock:
            for cb in cls._listeners:
                try:
                    cb(event)
                except Exception:
                    pass

    @classmethod
    def subscribe(cls, callback):
        """订阅错误事件（回调接收 ErrorEvent 参数）"""
        with cls._lock:
            cls._listeners.append(callback)

    @classmethod
    def unsubscribe(cls, callback):
        with cls._lock:
            if callback in cls._listeners:
                cls._listeners.remove(callback)


# ── 单例别名 ──────────────────────────────────────

EC = ErrorChannel


# ── Log Viewer（tkinter 窗口） ─────────────────────

def show_viewer():
    """打开完整的错误日志查看器窗口"""
    import tkinter as tk
    from tkinter import ttk, scrolledtext, font as tkfont

    root = tk.Tk()
    root.title("轻衡守护 · 错误日志中心")
    root.minsize(750, 500)
    root.geometry("850x600+150+100")
    root.attributes("-topmost", True)

    # 配色
    BG = "#1e1e1e"
    FG = "#e4e4e4"
    ACCENT = "#a6e3a1"
    WARN = "#f9e2af"
    ERR = "#f38ba8"
    HEADER_BG = "#2d2d2d"
    BTN_BG = "#3a3a3a"

    root.configure(bg=HEADER_BG)
    style = ttk.Style()
    style.theme_use("default")
    style.configure("Treeview", background=BG, foreground=FG, fieldbackground=BG, rowheight=24)
    style.configure("Treeview.Heading", background=HEADER_BG, foreground=FG, relief="flat")
    style.map("Treeview", background=[("selected", "#444")])

    # ── 顶部工具栏 ──
    toolbar = tk.Frame(root, bg=HEADER_BG, padx=10, pady=6)
    toolbar.pack(fill="x")

    tk.Label(toolbar, text="🛡️ 轻衡错误日志中心", fg=ACCENT, bg=HEADER_BG,
             font=("Microsoft YaHei", 11, "bold")).pack(side="left")

    def _refresh():
        _populate_tree()
    tk.Button(toolbar, text="🔄 刷新", bg=BTN_BG, fg=FG, relief="flat",
              font=("Microsoft YaHei", 9), padx=10, cursor="hand2",
              command=_refresh).pack(side="right", padx=2)

    def _clear():
        EC.clear_log()
        _populate_tree()
    tk.Button(toolbar, text="🗑 清空", bg=BTN_BG, fg=FG, relief="flat",
              font=("Microsoft YaHei", 9), padx=10, cursor="hand2",
              command=_clear).pack(side="right", padx=2)

    # ── 切分：上方列表框 / 下方详情 ──
    paned = tk.PanedWindow(root, orient="vertical", bg=BG, sashrelief="flat", sashwidth=4)
    paned.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    # 上：树形列表
    tree_frame = tk.Frame(paned, bg=BG)
    paned.add(tree_frame, height=280)

    columns = ("level", "source", "time", "message")
    tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
    tree.heading("level", text="级别")
    tree.heading("source", text="来源")
    tree.heading("time", text="时间")
    tree.heading("message", text="消息")
    tree.column("level", width=60, anchor="center")
    tree.column("source", width=80, anchor="center")
    tree.column("time", width=140)
    tree.column("message", width=400)

    scroll_y = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll_y.set)
    scroll_y.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)

    # 下：详情面板
    detail_frame = tk.Frame(paned, bg=BG)
    paned.add(detail_frame)

    detail_text = scrolledtext.ScrolledText(
        detail_frame, wrap="word", font=("Consolas", 10),
        bg=BG, fg=FG, insertbackground="white",
        padx=12, pady=8, relief="flat", borderwidth=0,
    )
    detail_text.pack(fill="both", expand=True, padx=4, pady=4)

    # ── 底部按钮栏 ──
    btn_frame = tk.Frame(root, bg=HEADER_BG, padx=10, pady=6)
    btn_frame.pack(fill="x")

    def _copy_detail():
        root.clipboard_clear()
        root.clipboard_append(detail_text.get("1.0", "end-1c"))

    tk.Button(btn_frame, text="📋 复制详情", bg=BTN_BG, fg=FG, relief="flat",
              font=("Microsoft YaHei", 9), padx=12, cursor="hand2",
              command=_copy_detail).pack(side="left", padx=2)

    def _open_log_file():
        try:
            os.startfile(LOG_FILE)
        except Exception:
            pass
    tk.Button(btn_frame, text="📂 日志文件", bg=BTN_BG, fg=FG, relief="flat",
              font=("Microsoft YaHei", 9), padx=12, cursor="hand2",
              command=_open_log_file).pack(side="left", padx=2)

    tk.Button(btn_frame, text="✕ 关闭", bg=BTN_BG, fg=FG, relief="flat",
              font=("Microsoft YaHei", 9), padx=12, cursor="hand2",
              command=root.destroy).pack(side="right", padx=2)

    # ── 填充数据 ──
    def _populate_tree():
        for item in tree.get_children():
            tree.delete(item)
        events = EC.get_history(500)
        for ev in reversed(events):
            level_tag = ev.level
            ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ev.timestamp))
            tag = ""
            if ev.level == "ERROR":
                tag = "error"
            elif ev.level == "WARNING":
                tag = "warn"
            tree.insert("", "end", values=(ev.level, ev.source, ts, ev.message[:80]), tags=(tag,))

    tree.tag_configure("error", foreground=ERR)
    tree.tag_configure("warn", foreground=WARN)

    def _on_select(event):
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        if not vals:
            return
        level, source, ts, msg = vals
        events = EC.get_history(500)
        for ev in reversed(events):
            if ev.message.startswith(msg[:40]) and ev.source == source:
                _show_detail(ev)
                return

    def _show_detail(ev: ErrorEvent):
        detail_text.configure(state="normal")
        detail_text.delete("1.0", "end")
        lines = [
            f"级别：{ev.level}    来源：{ev.source}    时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ev.timestamp))}",
            "",
            f"消息：{ev.message}",
        ]
        if ev.detail:
            lines.append("")
            lines.append("━" * 60)
            lines.append(ev.detail)
        if ev.suggestions:
            lines.append("")
            lines.append("━" * 60)
            lines.append("💡 建议解决方案：")
            for s in ev.suggestions:
                lines.append(f"  • {s}")
        detail_text.insert("1.0", "\n".join(lines))
        detail_text.configure(state="disabled")

    tree.bind("<<TreeviewSelect>>", _on_select)

    _populate_tree()
    # 选中最新一条
    children = tree.get_children()
    if children:
        tree.selection_set(children[0])
        tree.see(children[0])

    root.mainloop()


# ── 便捷：从异常捕获 ─────────────────────────────

def capture_exception(source: str, message: str = ""):
    """捕获当前异常上下文并发射到错误通道"""
    detail = tb_mod.format_exc()
    if not message:
        message = str(sys.exc_info()[1]) if sys.exc_info()[1] else "未知错误"
    EC.emit_error(source, message, detail)
