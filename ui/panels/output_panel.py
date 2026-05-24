"""Plaw - 底部输出面板（控制台 + 工作流 + 工具日志 + LLM 调试）"""

import time
import json
from datetime import datetime

import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QTabWidget, QLabel, QFrame, QProgressBar, QListWidget,
    QListWidgetItem, QApplication,
)
from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QFont, QColor, QTextCursor

# HTML 预览面板使用的目录
UI_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "skills", "ui",
)


# ===================================================================
#  控制台面板
# ===================================================================

class ConsolePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFont("Consolas", 10))
        self.output.setStyleSheet("""
            QTextEdit { background:#11111b; color:#cdd6f4; border:none; padding:8px 12px; font-size:12px; }
            QScrollBar:vertical { background:#11111b; width:6px; margin:0; }
            QScrollBar::handle:vertical { background:#45475a; border-radius:3px; min-height:20px; }
            QScrollBar::handle:vertical:hover { background:#585b70; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
        """)
        layout.addWidget(self.output, 1)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(8, 4, 8, 4)
        self.clear_btn = QPushButton(" 清空")
        self.clear_btn.setStyleSheet("""
            QPushButton { background:#313244; color:#6c7086; border:1px solid #45475a; border-radius:4px; padding:3px 10px; font-size:10px; }
            QPushButton:hover { background:#45475a; color:#cdd6f4; }
        """)
        self.clear_btn.clicked.connect(self.output.clear)
        toolbar.addWidget(self.clear_btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

    def append_output(self, text: str, style: str = "default"):
        color_map = {"default":"#cdd6f4","info":"#89b4fa","success":"#a6e3a1","error":"#f38ba8","warning":"#f9e2af","command":"#f5c2e7","dim":"#6c7086"}
        html = f'<span style="color:{color_map.get(style,color_map["default"])};">{text}</span><br>'
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        self.output.setTextCursor(cursor)
        sb = self.output.verticalScrollBar()
        sb.setValue(sb.maximum())

    def append_command(self, cmd: str):
        self.append_output(f"$ {cmd}", "command")

    def append_result(self, result: str, success: bool = True):
        self.append_output(result, "success" if success else "error")


# ===================================================================
#  LLM 调试面板（新增：显示 LLM 的原始输入输出）
# ===================================================================

class LLMDebugPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._call_count = 0
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Consolas", 10))
        self.log.setStyleSheet("""
            QTextEdit { background:#0d0d1a; color:#cdd6f4; border:none; padding:8px 12px; font-size:11px; }
            QScrollBar:vertical { background:#0d0d1a; width:6px; margin:0; }
            QScrollBar::handle:vertical { background:#45475a; border-radius:3px; min-height:20px; }
            QScrollBar::handle:vertical:hover { background:#585b70; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
        """)
        layout.addWidget(self.log, 1)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(8, 4, 8, 4)
        self.clear_btn = QPushButton(" 清空")
        self.clear_btn.setStyleSheet("""
            QPushButton { background:#313244; color:#6c7086; border:1px solid #45475a; border-radius:4px; padding:3px 10px; font-size:10px; }
            QPushButton:hover { background:#45475a; color:#cdd6f4; }
        """)
        self.clear_btn.clicked.connect(self.log.clear)
        toolbar.addWidget(self.clear_btn)

        self.copy_btn = QPushButton(" 复制最后一条")
        self.copy_btn.setStyleSheet("""
            QPushButton { background:#313244; color:#6c7086; border:1px solid #45475a; border-radius:4px; padding:3px 10px; font-size:10px; }
            QPushButton:hover { background:#45475a; color:#cdd6f4; }
        """)
        self.copy_btn.clicked.connect(self._copy_last)
        toolbar.addWidget(self.copy_btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

    def _copy_last(self):
        """复制最后一条调试信息到剪贴板"""
        from PySide6.QtWidgets import QApplication
        text = self.log.toPlainText()
        parts = text.strip().split("─" * 50)
        if len(parts) > 1:
            QApplication.clipboard().setText(parts[-1].strip())

    def log_request(self, messages: list, tool_names: list = None):
        """记录一次 LLM 请求（仅存关键摘要，不存完整 messages 防止爆内存）"""
        self._call_count += 1
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        count = self._call_count

        # 提取摘要
        user_msgs = [m for m in messages if m.get("role") == "user"]
        last_user = user_msgs[-1]["content"][:200] if user_msgs else "(无)"
        sys_len = len([m for m in messages if m.get("role") == "system"][0]["content"]) if any(m.get("role")=="system" for m in messages) else 0
        total_msgs = len(messages)
        tools_str = ", ".join(tool_names) if tool_names else "无"

        html = (
            f'<div style="margin:4px 0; padding:6px; border-left:3px solid #89b4fa; '
            f'background:#181825; border-radius:4px;">'
            f'<div style="color:#6c7086; font-size:10px;">[{ts}] 调用 #{count}</div>'
            f'<div><span style="color:#f5c2e7; font-size:11px;"> 请求</span> '
            f'<span style="color:#6c7086; font-size:10px;">{total_msgs}条消息 | sys={sys_len}c | tools=[{tools_str}]</span></div>'
            f'<div style="color:#a6e3a1; font-size:10px; white-space:pre-wrap; margin-top:2px;">最后用户: {last_user}</div>'
            f'</div>'
        )
        self._insert_html(html)

    def log_response(self, response_summary: str, duration_ms: float = 0):
        """记录 LLM 响应摘要"""
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        dur_str = f"{duration_ms:.0f}ms" if duration_ms else ""
        html = (
            f'<div style="margin:2px 0 6px 0; padding:4px 6px 4px 9px; '
            f'border-left:3px solid #a6e3a1; background:#11111b; border-radius:4px;">'
            f'<div><span style="color:#a6e3a1; font-size:11px;"> 响应</span> '
            f'<span style="color:#6c7086; font-size:10px;">{dur_str}</span></div>'
            f'<div style="color:#cdd6f4; font-size:10px; white-space:pre-wrap;">{response_summary}</div>'
            f'</div>'
            f'<div style="border-top:1px solid #313244; margin:2px 0;"></div>'
        )
        self._insert_html(html)

    def log_error(self, error: str):
        """记录 LLM 错误"""
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        html = (
            f'<div style="margin:4px 0; padding:6px; border-left:3px solid #f38ba8; '
            f'background:#1e1e2e; border-radius:4px;">'
            f'<span style="color:#6c7086; font-size:10px;">[{ts}]</span> '
            f'<span style="color:#f38ba8; font-size:11px;"> 错误: {error}</span>'
            f'</div>'
            f'<div style="border-top:1px solid #313244; margin:2px 0;"></div>'
        )
        self._insert_html(html)

    def log_tool_call(self, func_name: str, args: dict, result: str = ""):
        """记录工具调用"""
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        args_str = json.dumps(args, ensure_ascii=False)[:200]
        result_str = str(result)[:200] if result else ""
        html = (
            f'<div style="margin:2px 0; padding:4px 6px; border-left:3px solid #f9e2af; '
            f'border-radius:4px;">'
            f'<span style="color:#6c7086; font-size:10px;">[{ts}]</span> '
            f'<span style="color:#f9e2af; font-size:11px;"> </span>'
            f'<span style="color:#f5c2e7; font-size:11px;">{func_name}</span> '
            f'<span style="color:#6c7086; font-size:10px;">{args_str}</span>'
            + (f'<div style="color:#a6e3a1; font-size:10px; margin-top:2px;">{result_str}</div>' if result_str else "")
            + f'</div>'
        )
        self._insert_html(html)

    def _insert_html(self, html: str):
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        self.log.setTextCursor(cursor)
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())


# ===================================================================
#  工作流进度面板
# ===================================================================

class WorkflowProgressPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tasks = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        title_row = QHBoxLayout()
        title = QLabel(" 工作流进度")
        title.setStyleSheet("color:#cdd6f4; font-size:12px; font-weight:bold;")
        title_row.addWidget(title)
        self.status_label = QLabel("无活动计划")
        self.status_label.setStyleSheet("color:#6c7086; font-size:10px;")
        title_row.addWidget(self.status_label)
        title_row.addStretch()
        layout.addLayout(title_row)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        self.progress_bar.setStyleSheet("""
            QProgressBar { background:#313244; border:none; border-radius:4px; text-align:center; color:#cdd6f4; font-size:10px; }
            QProgressBar::chunk { background:#89b4fa; border-radius:4px; }
        """)
        layout.addWidget(self.progress_bar)
        self.task_list = QListWidget()
        self.task_list.setStyleSheet("""
            QListWidget { background:transparent; color:#cdd6f4; border:1px solid #313244; border-radius:6px; font-size:11px; padding:4px; }
            QListWidget::item { padding:6px 8px; border-bottom:1px solid #1e1e2e; border-radius:4px; }
            QListWidget::item:hover { background:#313244; }
        """)
        layout.addWidget(self.task_list, 1)

    def update_from_plan(self, plan_data: dict):
        if not plan_data:
            self.status_label.setText("无活动计划")
            self.progress_bar.setValue(0)
            self.task_list.clear()
            return
        tasks = plan_data.get("tasks", [])
        total = len(tasks)
        if total == 0:
            return
        done = sum(1 for t in tasks if t.get("status") == "completed")
        percent = int(done / total * 100)
        self.status_label.setText(f"{plan_data.get('name','未命名')}  ({done}/{total})")
        self.progress_bar.setValue(percent)
        self.task_list.clear()
        for t in tasks:
            status = t.get("status", "pending")
            title = t.get("title", "")
            tid = t.get("id", "")
            icon = {"completed":"✅","in_progress":"▶"}.get(status, "○")
            color = {"completed":"#a6e3a1","in_progress":"#89b4fa"}.get(status, "#6c7086")
            item = QListWidgetItem(f"{icon} [{tid}] {title}")
            item.setForeground(QColor(color))
            self.task_list.addItem(item)


# ===================================================================
#  工具调用日志面板
# ===================================================================

TOOL_TYPE_COLORS = {
    "run_command": "#f5c2e7", "run_python_code": "#a6e3a1",
    "open_file": "#89b4fa", "read_file": "#89b4fa",
    "write_file": "#f9e2af", "edit_file": "#f9e2af",
    "screenshot": "#fab387", "mouse_click": "#fab387",
    "type_text": "#fab387", "press_key": "#fab387",
    "search_in_files": "#89b4fa", "find_files": "#89b4fa",
    "check_syntax": "#a6e3a1", "backup_file": "#89b4fa",
    "read_plan": "#94e2d5", "advance_plan": "#94e2d5", "add_plan_note": "#94e2d5",
}

TOOL_ICONS = {
    "run_command": " ", "run_python_code": " ",
    "open_file": " ", "read_file": " ",
    "write_file": " ", "edit_file": " ",
    "screenshot": " ", "mouse_click": " ",
    "type_text": " ", "press_key": " ",
    "get_cursor_position": " ", "list_directory": " ",
    "search_in_files": " ", "find_files": " ",
    "check_syntax": " ", "backup_file": " ",
    "read_plan": " ", "advance_plan": " ", "add_plan_note": " ",
}


class ToolCallPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Consolas", 10))
        self.log.setStyleSheet("""
            QTextEdit { background:#11111b; color:#cdd6f4; border:none; padding:8px 12px; font-size:11px; }
            QScrollBar:vertical { background:#11111b; width:6px; margin:0; }
            QScrollBar::handle:vertical { background:#45475a; border-radius:3px; min-height:20px; }
            QScrollBar::handle:vertical:hover { background:#585b70; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
        """)
        layout.addWidget(self.log, 1)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(8, 4, 8, 4)
        self.clear_btn = QPushButton(" 清空")
        self.clear_btn.setStyleSheet("""
            QPushButton { background:#313244; color:#6c7086; border:1px solid #45475a; border-radius:4px; padding:3px 10px; font-size:10px; }
            QPushButton:hover { background:#45475a; color:#cdd6f4; }
        """)
        self.clear_btn.clicked.connect(self.log.clear)
        toolbar.addWidget(self.clear_btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

    def add_call(self, tool_name: str, arguments: dict, status: str = "running"):
        icon = TOOL_ICONS.get(tool_name, " ")
        color = TOOL_TYPE_COLORS.get(tool_name, "#cdd6f4")
        status_icon = {"running":" ","success":" ","error":" "}.get(status, " ")
        ts = datetime.now().strftime("%H:%M:%S")
        args_str = ", ".join(f"{k}={str(v)[:50]}" for k, v in arguments.items())
        if len(args_str) > 120:
            args_str = args_str[:120] + " "
        html = (
            f'<div style="margin:2px 0; padding:4px 0; border-bottom:1px solid #1e1e2e;">'
            f'<span style="color:#6c7086; font-size:10px;">{ts}</span> '
            f'<span style="color:{color};">{icon} {tool_name}</span> '
            f'<span style="color:#6c7086;">{args_str}</span> '
            f'<span style="color:{"#a6e3a1" if status=="success" else "#f38ba8" if status=="error" else "#f9e2af"};">{status_icon}</span>'
            f'</div>'
        )
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        self.log.setTextCursor(cursor)
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def update_call_status(self, tool_name: str, status: str):
        status_icon = {"running":" ","success":" ","error":" "}.get(status, " ")
        ts = datetime.now().strftime("%H:%M:%S")
        color = "#a6e3a1" if status == "success" else "#f38ba8" if status == "error" else "#f9e2af"
        html = (
            f'<div style="margin:2px 0; padding:4px 0; border-bottom:1px solid #1e1e2e;">'
            f'<span style="color:#6c7086; font-size:10px;">{ts}</span> '
            f'<span style="color:{color};">{status_icon} {tool_name}  {status}</span>'
            f'</div>'
        )
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        self.log.setTextCursor(cursor)
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())


# ===================================================================
#  Web 预览面板（HTML 技能组件渲染）
# ===================================================================

class WebPreviewPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_file = None
        self._webview = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 工具栏
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(8, 4, 8, 4)
        self.file_label = QLabel("无页面加载")
        self.file_label.setStyleSheet("color:#6c7086; font-size:10px; padding:0 4px;")
        toolbar.addWidget(self.file_label)
        toolbar.addStretch()
        self.reload_btn = QPushButton(" 刷新")
        self.reload_btn.setStyleSheet("""
            QPushButton { background:#313244; color:#6c7086; border:1px solid #45475a; border-radius:4px; padding:3px 10px; font-size:10px; }
            QPushButton:hover { background:#45475a; color:#cdd6f4; }
        """)
        self.reload_btn.clicked.connect(self._reload)
        toolbar.addWidget(self.reload_btn)

        self.open_dir_btn = QPushButton(" 打开目录")
        self.open_dir_btn.setStyleSheet("""
            QPushButton { background:#313244; color:#6c7086; border:1px solid #45475a; border-radius:4px; padding:3px 10px; font-size:10px; }
            QPushButton:hover { background:#45475a; color:#cdd6f4; }
        """)
        self.open_dir_btn.clicked.connect(self._open_ui_dir)
        toolbar.addWidget(self.open_dir_btn)
        layout.addLayout(toolbar)

        # 尝试初始化 QWebEngineView
        try:
            from PySide6.QtWebEngineWidgets import QWebEngineView
            self._webview = QWebEngineView()
            layout.addWidget(self._webview, 1)

            # 初始页面：显示 UI 目录文件列表
            self._show_file_list()
        except ImportError:
            self._fallback = QTextEdit()
            self._fallback.setReadOnly(True)
            self._fallback.setStyleSheet("background:#11111b; color:#6c7086; border:none; font-size:12px; padding:20px;")
            self._fallback.setText("WebEngine 未安装，无法渲染 HTML 页面。\n\n安装: pip install PySide6-WebEngine")
            layout.addWidget(self._fallback, 1)

    def load_file(self, filename: str):
        """加载 skills/ui/ 下的 HTML 文件"""
        filepath = os.path.join(UI_DIR, filename)
        if not os.path.isfile(filepath):
            # 尝试加 .html 后缀
            filepath2 = filepath + ".html" if not filepath.endswith(".html") else filepath
            if os.path.isfile(filepath2):
                filepath = filepath2
            else:
                self.file_label.setText(f"⚠️ 未找到: {filename}")
                return

        self._current_file = filepath
        rel = os.path.relpath(filepath, UI_DIR)
        self.file_label.setText(f"  {rel}")

        if self._webview:
            url = QUrl.fromLocalFile(os.path.abspath(filepath))
            self._webview.load(url)

    def _reload(self):
        if self._webview and self._current_file:
            self._webview.reload()

    def _show_file_list(self):
        """初始页面：列出可用的 HTML 文件"""
        html_parts = [
            '<html><body style="background:#11111b; color:#6c7086; font-family:monospace; padding:20px;">',
            '<h2 style="color:#cdd6f4; font-size:14px;">  HTML 预览</h2>',
        ]
        if os.path.isdir(UI_DIR):
            files = sorted(f for f in os.listdir(UI_DIR) if f.endswith(".html"))
            if files:
                html_parts.append('<p style="font-size:11px; margin:8px 0;">可用页面:</p>')
                for f in files:
                    html_parts.append(
                        f'<div style="padding:4px 8px; margin:2px 0; border:1px solid #313244; '
                        f'border-radius:4px; font-size:11px;">'
                        f'<span style="color:#89b4fa;">{f}</span></div>'
                    )
            else:
                html_parts.append('<p style="font-size:11px;">暂无页面，AI 可通过 write_file 创建。</p>')
        else:
            html_parts.append('<p style="font-size:11px;">skills/ui/ 目录不存在。</p>')
        html_parts.append('</body></html>')

        if self._webview:
            self._webview.setHtml("\n".join(html_parts))

    def _open_ui_dir(self):
        """打开 UI 目录"""
        import subprocess
        if os.path.isdir(UI_DIR):
            subprocess.Popen(["explorer", os.path.normpath(UI_DIR)])


# ===================================================================
#  输出面板主容器（5 个 Tab）
# ===================================================================

class OutputPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border:none; background:#11111b; }
            QTabBar::tab { background:#1e1e2e; color:#6c7086; padding:6px 16px; font-size:11px; border:none; border-right:1px solid #313244; }
            QTabBar::tab:selected { background:#11111b; color:#cdd6f4; border-bottom:2px solid #89b4fa; }
            QTabBar::tab:hover { color:#cdd6f4; }
        """)

        # Tab 1: 控制台
        self.console = ConsolePanel()
        self.tabs.addTab(self.console, "  控制台")

        # Tab 2: 工作流
        self.workflow = WorkflowProgressPanel()
        self.tabs.addTab(self.workflow, "  工作流")

        # Tab 3: 工具调用
        self.tool_calls = ToolCallPanel()
        self.tabs.addTab(self.tool_calls, "  工具调用")

        # Tab 4: LLM 调试
        self.llm_debug = LLMDebugPanel()
        self.tabs.addTab(self.llm_debug, "  LLM 调试")

        # Tab 5: HTML 预览（AI 生成的交互式技能组件）
        self.web_preview = WebPreviewPanel()
        self.tabs.addTab(self.web_preview, "  HTML 预览")

        layout.addWidget(self.tabs)

    def append_console(self, text: str, style: str = "default"):
        self.console.append_output(text, style)

    def append_command(self, cmd: str):
        self.console.append_command(cmd)

    def append_result(self, result: str, success: bool = True):
        self.console.append_result(result, success)

    def update_workflow(self, plan_data: dict):
        self.workflow.update_from_plan(plan_data)

    def add_tool_call(self, tool_name: str, arguments: dict, status: str = "running"):
        self.tool_calls.add_call(tool_name, arguments, status)

    def switch_to_tab(self, index: int):
        self.tabs.setCurrentIndex(index)

    def load_html_page(self, filename: str):
        """加载 HTML 预览页面 (Tab 5)"""
        self.web_preview.load_file(filename)
        self.tabs.setCurrentIndex(4)  # 切换到 HTML 预览 Tab

    # ---- LLM 调试代理方法 ----
    def log_llm_request(self, messages: list, tool_names: list = None):
        self.llm_debug.log_request(messages, tool_names)

    def log_llm_response(self, summary: str, duration_ms: float = 0):
        self.llm_debug.log_response(summary, duration_ms)

    def log_llm_error(self, error: str):
        self.llm_debug.log_error(error)

    def log_tool_debug(self, func_name: str, args: dict = None, result: str = ""):
        self.llm_debug.log_tool_call(func_name, args or {}, result)
