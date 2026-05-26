"""本地日志查看器 - 用于查看 chat_window_errors.log"""

import os
import json
import tkinter as tk
from tkinter import ttk, scrolledtext, font as tkfont
from datetime import datetime


def show_log_viewer():
    """打开本地日志查看器"""
    from ui.local_logger import LocalLogger
    
    log_file = LocalLogger.get_log_file_path()
    
    root = tk.Tk()
    root.title("轻衡系统 · 本地错误日志")
    root.minsize(700, 500)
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

    tk.Label(toolbar, text="📋 本地错误日志", fg=ACCENT, bg=HEADER_BG,
             font=("Microsoft YaHei", 11, "bold")).pack(side="left")

    def _refresh():
        _populate_tree()
    tk.Button(toolbar, text="🔄 刷新", bg=BTN_BG, fg=FG, relief="flat",
              font=("Microsoft YaHei", 9), padx=10, cursor="hand2",
              command=_refresh).pack(side="right", padx=2)

    def _clear():
        try:
            open(log_file, "w", encoding="utf-8").close()
            _populate_tree()
        except Exception:
            pass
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
            os.startfile(log_file)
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
        events = LocalLogger.read_recent_logs(500)
        for ev in reversed(events):
            level = ev.get("level", "INFO")
            source = ev.get("source", "unknown")
            ts = ev.get("timestamp", "")
            msg = ev.get("message", "")
            
            tag = ""
            if level == "ERROR":
                tag = "error"
            elif level == "WARNING":
                tag = "warn"
            tree.insert("", "end", values=(level, source, ts, msg[:80]), tags=(tag,))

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
        events = LocalLogger.read_recent_logs(500)
        for ev in reversed(events):
            if ev.get("message", "").startswith(msg[:40]) and ev.get("source") == source:
                _show_detail(ev)
                return

    def _show_detail(ev):
        detail_text.configure(state="normal")
        detail_text.delete("1.0", "end")
        lines = [
            f"级别：{ev.get('level', 'N/A')}    来源：{ev.get('source', 'N/A')}    时间：{ev.get('timestamp', 'N/A')}",
            "",
            f"消息：{ev.get('message', '')}",
        ]
        detail = ev.get("detail", "")
        if detail:
            lines.append("")
            lines.append("━" * 60)
            lines.append(detail)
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


if __name__ == "__main__":
    show_log_viewer()