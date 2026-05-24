"""Plaw - AI 个人助手 桌面主界面"""

import sys
import os
import json
import time
import base64
import re
from datetime import datetime
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QLabel, QMessageBox, QDialog,
    QFormLayout, QComboBox, QDialogButtonBox, QSpinBox,
    QPlainTextEdit, QFileDialog, QFrame, QListWidget, QListWidgetItem,
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QTextCursor

# ── 项目路径 ──────────────────────────────────────────
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import load_config, save_config, get_llm_config
from core.llm import LLMClient
from core.agent import Agent
from core.tools import execute_tool, load_history, save_history

CONVERSATIONS_DIR = os.path.join(ROOT, "conversations")
AUTO_SAVE_FILE = os.path.join(CONVERSATIONS_DIR, "auto_save.json")
HISTORY_DIR = os.path.join(ROOT, "history")


# ===================================================================
#  辅助函数
# ===================================================================

def html_escape(text: str) -> str:
    """HTML 转义"""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#39;")
    return text


def render_markdown(text: str) -> str:
    """简易 markdown → HTML（支持代码块、行内代码、加粗、列表）"""
    # 代码块 ```...```
    text = re.sub(
        r'```(\w*)\n(.*?)```',
        lambda m: (
            '<div style="margin:10px 0;">'
            '<pre style="background:#11111b; color:#a6e3a1; padding:14px; '
            'border-radius:8px; font-family:Consolas,\'Courier New\',monospace; '
            f'font-size:11px; line-height:1.6; overflow-x:auto; border:1px solid #313244;">'
            f'{html_escape(m.group(2))}'
            '</pre></div>'
        ),
        text, flags=re.DOTALL,
    )
    # 行内代码 `...`
    text = re.sub(
        r'`([^`]+)`',
        lambda m: (
            '<code style="background:#45475a; color:#f5c2e7; padding:2px 7px; '
            'border-radius:4px; font-family:Consolas,\'Courier New\',monospace; '
            f'font-size:11px;">{html_escape(m.group(1))}</code>'
        ),
        text,
    )
    # **加粗**
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    # *斜体*
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<i>\1</i>', text)
    # 简单列表行 (行首 -  或 1. )
    text = re.sub(r'^- (.+)', r'• \1', text, flags=re.MULTILINE)
    # 换行
    text = text.replace('\n', '<br>')
    return text


# ===================================================================
#  后台线程：避免界面卡死
# ===================================================================

class WorkerThread(QThread):
    output = Signal(str)
    finished_signal = Signal()

    def __init__(self, agent, user_input):
        super().__init__()
        self.agent = agent
        self.user_input = user_input

    def run(self):
        try:
            for text_chunk in self.agent.chat_stream(self.user_input):
                self.output.emit(text_chunk)
                # 如果 agent 触发了停止，generator 内部会 return
        except Exception as e:
            self.output.emit(f"\n\n❌ 错误: {e}")
        finally:
            self.finished_signal.emit()


# ===================================================================
#  命令历史对话框
# ===================================================================

TOOL_ICONS = {
    "run_command": "💻 ",
    "run_python_code": "🐍 ",
    "open_file": "📂 ",
    "read_file": "📖 ",
    "write_file": "✏️ ",
    "list_directory": "📋 ",
    "screenshot": "📸 ",
}


class CommandHistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📋 命令历史")
        self.setMinimumSize(640, 460)
        self.resize(720, 520)
        self._setup_ui()
        self._refresh()

    def _setup_ui(self):
        self.setStyleSheet("""
            QDialog { background:#11111b; }
            QLabel { color:#cdd6f4; }
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 列表
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                background:#1e1e2e; color:#cdd6f4;
                border:1px solid #313244; border-radius:6px;
                font-size:12px; padding:4px;
            }
            QListWidget::item {
                padding:8px 10px; border-bottom:1px solid #313244;
            }
            QListWidget::item:hover { background:#313244; }
            QListWidget::item:selected { background:#45475a; }
        """)
        self.list_widget.currentRowChanged.connect(self._on_selection_changed)
        layout.addWidget(self.list_widget, 1)

        # 详情/结果预览
        self.detail_label = QLabel("选择一个命令查看详情")
        self.detail_label.setWordWrap(True)
        self.detail_label.setStyleSheet("""
            background:#1e1e2e; border:1px solid #313244;
            border-radius:6px; padding:10px; font-size:12px;
            color:#a6e3a1; min-height:40px;
        """)
        layout.addWidget(self.detail_label)

        # 操作按钮
        btn_row = QHBoxLayout()
        btn_style = """
            QPushButton {
                background:#313244; color:#cdd6f4;
                border:1px solid #45475a; border-radius:6px;
                padding:7px 16px; font-size:12px;
            }
            QPushButton:hover { background:#45475a; }
        """
        self.run_btn = QPushButton("▶ 重新执行")
        self.run_btn.setStyleSheet(btn_style)
        self.run_btn.setEnabled(False)
        btn_row.addWidget(self.run_btn)

        self.delete_btn = QPushButton("🗑 删除")
        self.delete_btn.setStyleSheet(btn_style)
        self.delete_btn.setEnabled(False)
        btn_row.addWidget(self.delete_btn)

        btn_row.addStretch()

        self.clear_btn = QPushButton("清空全部")
        self.clear_btn.setStyleSheet(btn_style)
        btn_row.addWidget(self.clear_btn)

        self.close_btn = QPushButton("关闭")
        self.close_btn.setStyleSheet(btn_style)
        btn_row.addWidget(self.close_btn)

        layout.addLayout(btn_row)

        self.run_btn.clicked.connect(self._on_run)
        self.delete_btn.clicked.connect(self._on_delete)
        self.clear_btn.clicked.connect(self._on_clear)
        self.close_btn.clicked.connect(self.accept)

    def _refresh(self):
        self.history = load_history()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for entry in reversed(self.history):
            tool = entry.get("tool", "")
            args = entry.get("arguments", {})
            ts = entry.get("timestamp", "")[11:19]
            icon = TOOL_ICONS.get(tool, "🔧 ")
            if tool == "run_command":
                label = f"{icon}{args.get('command', '')}"
            elif tool == "run_python_code":
                code = args.get("code", "")[:60]
                label = f"{icon}{code}"
            elif tool == "open_file":
                label = f"{icon}{args.get('path', '')}"
            elif tool == "read_file":
                label = f"{icon}{args.get('path', '')}"
            elif tool == "write_file":
                label = f"{icon}{args.get('path', '')}"
            elif tool == "list_directory":
                label = f"{icon}{args.get('path', '.')}"
            elif tool == "screenshot":
                label = f"{icon}屏幕截图"
            else:
                label = f"{icon}{tool}"
            label += f"  ｜ {ts}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, len(self.history) - 1 - self.list_widget.count())
            self.list_widget.addItem(item)
        self.list_widget.blockSignals(False)
        self.detail_label.clear()
        self.run_btn.setEnabled(False)
        self.delete_btn.setEnabled(False)

    def _on_selection_changed(self, row):
        if row < 0 or row >= len(self.history):
            self.detail_label.clear()
            self.run_btn.setEnabled(False)
            self.delete_btn.setEnabled(False)
            return
        entry = self.history[-row - 1]
        tool = entry.get("tool", "")
        args = entry.get("arguments", {})
        result = entry.get("result_preview", "")
        ts = entry.get("timestamp", "")
        ok = "✅" if entry.get("success") else "❌"
        text = f"<b>{ok} {TOOL_ICONS.get(tool,'')}{tool}</b><br>"
        text += f"<span style='color:#6c7086;'>{ts}</span><br><br>"
        text += f"<b>参数：</b><br><code style='color:#f5c2e7;'>{json.dumps(args, ensure_ascii=False, indent=2)}</code><br><br>"
        text += f"<b>结果：</b><br><code style='color:#a6e3a1;'>{html_escape(result)}</code>"
        self.detail_label.setText(text)
        self.run_btn.setEnabled(True)
        self.delete_btn.setEnabled(True)

    def _on_run(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.history):
            return
        entry = self.history[-row - 1]
        tool = entry.get("tool", "")
        args = entry.get("arguments", {})
        try:
            result = execute_tool(tool, args)
            ok = True
        except Exception as e:
            result = str(e)
            ok = False
        QMessageBox.information(
            self,
            f"{'✅' if ok else '❌'} 执行结果",
            f"命令: {tool}\n参数: {json.dumps(args, ensure_ascii=False)}\n\n{result[:2000]}",
        )

    def _on_delete(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.history):
            return
        idx = len(self.history) - row - 1
        del self.history[idx]
        save_history(self.history)
        self._refresh()

    def _on_clear(self):
        reply = QMessageBox.question(
            self, "确认清空", "确定删除所有命令历史？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            save_history([])
            self._refresh()


# ===================================================================
#  设置对话框
# ===================================================================

PROVIDER_MAP = {
    "deepseek": {
        "label": "DeepSeek",
        "key_field": "deepseek_api_key",
        "model_field": "deepseek_model",
        "default_model": "deepseek-chat",
    },
    "qwen": {
        "label": "通义千问",
        "key_field": "qwen_api_key",
        "model_field": "qwen_model",
        "default_model": "qwen-plus",
    },
    "glm": {
        "label": "智谱 GLM",
        "key_field": "glm_api_key",
        "model_field": "glm_model",
        "default_model": "glm-4-plus",
    },
}


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg.copy()
        self.setWindowTitle("⚙️ 设置")
        self.setMinimumWidth(520)
        self.setMinimumHeight(420)
        self._setup_ui()
        self._on_provider_changed(self.provider.currentIndex())

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight)

        # Provider
        self.provider = QComboBox()
        for k, v in PROVIDER_MAP.items():
            self.provider.addItem(v["label"], k)
        current = self.cfg.get("llm_provider", "deepseek")
        idx = self.provider.findData(current)
        if idx >= 0:
            self.provider.setCurrentIndex(idx)
        self.provider.currentIndexChanged.connect(self._on_provider_changed)
        form.addRow("AI 模型:", self.provider)

        # API Key
        self.api_key = QPlainTextEdit()
        self.api_key.setMaximumHeight(36)
        self.api_key.setPlaceholderText("输入 API Key…")
        self.api_key.setStyleSheet(
            "QPlainTextEdit { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:6px; }"
        )
        form.addRow("API Key:", self.api_key)

        # 模型名称
        self.model_name = QComboBox()
        self.model_name.setEditable(True)
        self.model_name.setStyleSheet(
            "QComboBox { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:4px; }"
        )
        form.addRow("模型:", self.model_name)

        # 最大工具轮数
        self.max_rounds = QSpinBox()
        self.max_rounds.setRange(1, 50)
        self.max_rounds.setValue(self.cfg.get("max_tool_rounds", 10))
        self.max_rounds.setStyleSheet(
            "QSpinBox { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:4px; }"
        )
        form.addRow("最大工具调用轮数:", self.max_rounds)

        layout.addLayout(form)

        # System Prompt
        sys_label = QLabel("系统提示词 (System Prompt)：")
        sys_label.setStyleSheet("color:#a6e3a1; font-weight:bold;")
        layout.addWidget(sys_label)

        self.system_prompt = QPlainTextEdit()
        self.system_prompt.setPlainText(self.cfg.get("system_prompt", ""))
        self.system_prompt.setMinimumHeight(80)
        self.system_prompt.setStyleSheet(
            "QPlainTextEdit { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:8px; "
            "font-size:12px; }"
        )
        layout.addWidget(self.system_prompt)

        # Buttons
        btns = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        btns.accepted.connect(self._on_ok)
        btns.rejected.connect(self.reject)
        btns.setStyleSheet(
            "QPushButton { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:6px 20px; }"
            "QPushButton:hover { background:#45475a; }"
        )
        layout.addWidget(btns)

    def _on_provider_changed(self, idx):
        """切换 provider 时更新表单提示"""
        provider_key = self.provider.itemData(idx)
        info = PROVIDER_MAP.get(provider_key, PROVIDER_MAP["deepseek"])

        # 读取已有值
        existing_key = self.cfg.get(info["key_field"], "")
        existing_model = self.cfg.get(info["model_field"], info["default_model"])

        self.api_key.setPlainText(existing_key)

        # 知名模型列表
        model_presets = {
            "deepseek": ["deepseek-chat", "deepseek-reasoner"],
            "qwen": ["qwen-plus", "qwen-max", "qwen-turbo"],
            "glm": ["glm-4-plus", "glm-4-flash", "glm-4-air"],
        }
        self.model_name.clear()
        presets = model_presets.get(provider_key, [info["default_model"]])
        for m in presets:
            self.model_name.addItem(m)
        # 设置当前值
        if existing_model and existing_model not in presets:
            self.model_name.setEditText(existing_model)
        else:
            idx = self.model_name.findText(existing_model)
            if idx >= 0:
                self.model_name.setCurrentIndex(idx)

    def _on_ok(self):
        provider_key = self.provider.itemData(self.provider.currentIndex())
        self.cfg["llm_provider"] = provider_key

        info = PROVIDER_MAP.get(provider_key, PROVIDER_MAP["deepseek"])
        self.cfg[info["key_field"]] = self.api_key.toPlainText().strip()
        self.cfg[info["model_field"]] = self.model_name.currentText().strip()
        self.cfg["max_tool_rounds"] = self.max_rounds.value()
        self.cfg["system_prompt"] = self.system_prompt.toPlainText().strip()

        save_config(self.cfg)
        self.accept()

    def get_config(self):
        return self.cfg


# ===================================================================
#  主窗口
# ===================================================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.agent = None
        self.worker = None
        self.conversation_log = []  # 纯 UI 层对话记录
        self._setup_ui()
        self._check_config()
        self._check_auto_save()

    # ── UI 构建 ────────────────────────────────────────

    def _setup_ui(self):
        self.setWindowTitle("Plaw - AI 个人助手")
        self.setMinimumSize(920, 680)
        self.resize(1100, 760)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self._setup_header(main_layout)
        self._setup_chat(main_layout)
        self._setup_input(main_layout)

        # 状态栏
        self.statusBar().setStyleSheet("""
            QStatusBar {
                background-color: #181825;
                color: #6c7086;
                border-top: 1px solid #313244;
                font-size: 11px;
                padding: 2px 10px;
            }
        """)
        self.statusBar().showMessage("就绪")

    def _setup_header(self, parent_layout):
        hdr = QFrame()
        hdr.setFixedHeight(48)
        hdr.setStyleSheet(
            "QFrame { background:#1e1e2e; border-bottom:1px solid #313244; }"
        )
        row = QHBoxLayout(hdr)
        row.setContentsMargins(16, 0, 16, 0)

        title = QLabel("🤖 Plaw")
        title.setStyleSheet("color:#cdd6f4; font-size:16px; font-weight:bold;")
        row.addWidget(title)

        subtitle = QLabel("AI 个人助手")
        subtitle.setStyleSheet("color:#6c7086; font-size:12px; margin-left:4px;")
        row.addWidget(subtitle)

        row.addStretch()

        self.status_icon = QLabel("●")
        self.status_icon.setStyleSheet("color:#a6e3a1; font-size:14px;")
        row.addWidget(self.status_icon)

        self.status_text = QLabel("就绪")
        self.status_text.setStyleSheet("color:#6c7086; font-size:11px; margin-left:4px;")
        row.addWidget(self.status_text)

        parent_layout.addWidget(hdr)

    def _setup_chat(self, parent_layout):
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setFont(QFont("Microsoft YaHei", 10))
        self.chat_display.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.chat_display.setStyleSheet("""
            QTextEdit {
                background-color: #11111b;
                color: #cdd6f4;
                border: none;
                padding: 16px 20px;
            }
            QScrollBar:vertical {
                background: #11111b;
                width: 8px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #45475a;
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: #585b70; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
        parent_layout.addWidget(self.chat_display, 1)

    def _setup_input(self, parent_layout):
        container = QFrame()
        container.setStyleSheet(
            "QFrame { background:#1e1e2e; border-top:1px solid #313244; }"
        )
        cl = QVBoxLayout(container)
        cl.setContentsMargins(16, 8, 16, 10)
        cl.setSpacing(8)

        # ── 输入行 ──
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_box = QTextEdit()
        self.input_box.setMaximumHeight(72)
        self.input_box.setFont(QFont("Microsoft YaHei", 10))
        self.input_box.setPlaceholderText("输入需求…  (Enter 发送 · Shift+Enter 换行)")
        self.input_box.setStyleSheet("""
            QTextEdit {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                padding: 10px 12px;
                font-size: 13px;
            }
            QTextEdit:focus { border-color: #89b4fa; }
        """)
        input_row.addWidget(self.input_box, 1)

        self.send_btn = QPushButton("发送")
        self.send_btn.setFixedSize(72, 40)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa; color: #1e1e2e;
                border: none; border-radius: 8px;
                font-size: 14px; font-weight: bold;
            }
            QPushButton:hover  { background-color: #74c7ec; }
            QPushButton:pressed { background-color: #89dceb; }
            QPushButton:disabled { background-color: #585b70; color: #6c7086; }
        """)
        input_row.addWidget(self.send_btn)

        self.stop_btn = QPushButton("⏹")
        self.stop_btn.setFixedSize(44, 40)
        self.stop_btn.setToolTip("停止生成")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8; color: #1e1e2e;
                border: none; border-radius: 8px;
                font-size: 16px; font-weight: bold;
            }
            QPushButton:hover  { background-color: #eba0ac; }
            QPushButton:disabled { background-color: #585b70; color: #6c7086; }
        """)
        input_row.addWidget(self.stop_btn)

        cl.addLayout(input_row)

        # ── 底部工具栏 ──
        toolbar_row = QHBoxLayout()
        toolbar_row.setSpacing(6)

        btn_style = """
            QPushButton {
                background-color: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                padding: 6px 14px; font-size: 12px;
            }
            QPushButton:hover { background-color: #45475a; }
        """

        self.clear_btn = QPushButton("💬 清空")
        self.clear_btn.setStyleSheet(btn_style)
        toolbar_row.addWidget(self.clear_btn)

        self.save_btn = QPushButton("💾 保存")
        self.save_btn.setStyleSheet(btn_style)
        toolbar_row.addWidget(self.save_btn)

        self.load_btn = QPushButton("📂 加载")
        self.load_btn.setStyleSheet(btn_style)
        toolbar_row.addWidget(self.load_btn)

        self.history_btn = QPushButton("📋 历史")
        self.history_btn.setStyleSheet(btn_style)
        toolbar_row.addWidget(self.history_btn)

        toolbar_row.addStretch()

        self.settings_btn = QPushButton("⚙️ 设置")
        self.settings_btn.setStyleSheet(btn_style)
        toolbar_row.addWidget(self.settings_btn)

        cl.addLayout(toolbar_row)
        parent_layout.addWidget(container)

        # ── 信号 ──
        self.send_btn.clicked.connect(self._on_send)
        self.stop_btn.clicked.connect(self._on_stop)
        self.clear_btn.clicked.connect(self._on_clear)
        self.save_btn.clicked.connect(self._on_save)
        self.load_btn.clicked.connect(self._on_load)
        self.history_btn.clicked.connect(self._on_history)
        self.settings_btn.clicked.connect(self._on_settings)
        self.input_box.installEventFilter(self)

    # ── 消息渲染 ───────────────────────────────────────

    def _append_message(self, role: str, content: str):
        """在聊天区追加一条格式化消息并记录日志"""
        if role in ("user", "assistant"):
            self._insert_bubble(role, content)
        else:
            # system 等特殊角色用居中文字
            cursor = self.chat_display.textCursor()
            cursor.movePosition(QTextCursor.End)
            cursor.insertHtml(
                '<div style="text-align:center; margin:6px 0;">'
                f'  <span style="color:#6c7086; font-size:11px;">{content}</span>'
                '</div>'
            )
            cursor.insertBlock()
            self.chat_display.setTextCursor(cursor)
            self._scroll_to_bottom()

        display_text = content.strip()
        if role in ("user", "assistant") and display_text:
            self.conversation_log.append({
                "role": role,
                "content": display_text,
                "timestamp": datetime.now().isoformat(),
            })

    def _display_image_inline(self, img_path: str):
        """在聊天区嵌入图片"""
        if not os.path.isfile(img_path):
            return
        try:
            with open(img_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
        except Exception:
            return

        html = (
            '<div style="text-align:center; margin:12px 0;">'
            f'  <img src="data:image/png;base64,{b64}" '
            '       style="max-width:85%; max-height:400px; '
            '              border-radius:10px; border:1px solid #45475a; '
            '              box-shadow:0 4px 12px rgba(0,0,0,0.3);" />'
            '  <br><span style="color:#6c7086; font-size:10px;">📸 截图</span>'
            '</div>'
        )

        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertHtml(html)
        cursor.insertBlock()
        self.chat_display.setTextCursor(cursor)
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        QApplication.processEvents()
        sb = self.chat_display.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ── Worker 线程 ────────────────────────────────────

    def _on_send(self):
        text = self.input_box.toPlainText().strip()
        if not text:
            return
        if not self.agent:
            QMessageBox.warning(self, "提示", "请先在设置中配置 API Key。")
            return

        self.input_box.clear()
        self.send_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_icon.setStyleSheet("color:#f9e2af; font-size:14px;")
        self.status_text.setText("处理中…")
        self.statusBar().showMessage("AI 正在回复…")

        # 显示用户消息
        self._append_message("user", text)

        # 插入流式输出的占位气泡
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertHtml(
            '<div style="text-align:left; margin:10px 0;" class="stream-bubble">'
            '  <div style="display:inline-block; background:#313244; color:#a6e3a1; '
            '              padding:10px 16px; border-radius:16px 16px 16px 4px; '
            '              max-width:80%; text-align:left; font-size:13px; line-height:1.6;">'
            '    <b style="color:#a6e3a1; font-size:11px;">🤖 Plaw</b><br>'
            '    <span style="color:#6c7086;"><i>正在思考…</i></span>'
            '  </div>'
            '</div>'
        )
        self._scroll_to_bottom()

        self._streaming_assistant_text = ""

        # 启动工作线程
        self.worker = WorkerThread(self.agent, text)
        self.worker.output.connect(self._on_worker_output)
        self.worker.finished_signal.connect(self._on_worker_finished)
        self.worker.start()

    def _on_worker_output(self, text: str):
        """收到工作线程输出的文本"""
        if text.startswith("__IMG__:"):
            path = text[8:].strip()
            self._display_image_inline(path)
            return

        self._streaming_assistant_text += text

        # 将流式文本写到末尾（后续 finished 时会重建）
        escaped = html_escape(text)
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertHtml(
            f'<span style="color:#cdd6f4; font-size:12px;">{escaped}</span>'
        )
        self.chat_display.setTextCursor(cursor)
        self._scroll_to_bottom()

    def _on_worker_finished(self):
        self.send_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_icon.setStyleSheet("color:#a6e3a1; font-size:14px;")
        self.status_text.setText("就绪")
        self.statusBar().showMessage("就绪")

        final_text = self._streaming_assistant_text.strip()
        if final_text and not final_text.endswith("⏹️ 已停止"):
            # 从 agent 中提取最终的 assistant 回复
            final_response = self._extract_last_assistant_content()
            if final_response:
                # 重建完整对话（移除占位 + 流式文本）
                self._rebuild_display(final_response)
                # 记录到日志
                self.conversation_log.append({
                    "role": "assistant",
                    "content": final_response,
                    "timestamp": datetime.now().isoformat(),
                })

        self._streaming_assistant_text = ""

    def _extract_last_assistant_content(self) -> str:
        """从 agent 消息历史中提取最后一条有内容的 assistant 回复"""
        if not self.agent:
            return ""
        for msg in reversed(self.agent.messages):
            if msg.get("role") == "assistant":
                content = msg.get("content", "")
                # 跳过只有 tool_calls 没有文本内容的 assistant 消息
                if content and content.strip():
                    return content.strip()
        return ""

    def _rebuild_display(self, final_response: str):
        """清除聊天区并用结构化气泡重建"""
        sb = self.chat_display.verticalScrollBar()
        was_at_bottom = sb.value() == sb.maximum()

        self.chat_display.clear()

        for entry in self.conversation_log:
            self._insert_bubble(entry["role"], entry["content"])

        if final_response:
            self._insert_bubble("assistant", final_response)

        QApplication.processEvents()
        if was_at_bottom:
            sb.setValue(sb.maximum())

    def _insert_bubble(self, role: str, content: str):
        """向聊天区插入一条消息气泡（不记录日志）"""
        rendered = render_markdown(content)
        if role == "user":
            html = (
                '<div style="text-align:right; margin:10px 0;">'
                '  <div style="display:inline-block; background:#45475a; color:#cdd6f4; '
                '              padding:10px 16px; border-radius:16px 16px 4px 16px; '
                '              max-width:75%; text-align:left; font-size:13px; line-height:1.6;">'
                '    <b style="color:#89b4fa; font-size:11px;">🧑 你</b><br>'
                f'    {rendered}'
                '  </div>'
                '</div>'
            )
        else:
            html = (
                '<div style="text-align:left; margin:10px 0;">'
                '  <div style="display:inline-block; background:#313244; color:#cdd6f4; '
                '              padding:10px 16px; border-radius:16px 16px 16px 4px; '
                '              max-width:80%; text-align:left; font-size:13px; line-height:1.6;">'
                '    <b style="color:#a6e3a1; font-size:11px;">🤖 Plaw</b><br>'
                f'    {rendered}'
                '  </div>'
                '</div>'
            )
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertHtml(html)
        cursor.insertBlock()
        self.chat_display.setTextCursor(cursor)

    # ── 按钮事件 ───────────────────────────────────────

    def _on_stop(self):
        if self.agent:
            self.agent.stop()
        self.stop_btn.setEnabled(False)
        self.status_text.setText("已停止")
        self.statusBar().showMessage("已停止")

    def _on_clear(self):
        self.chat_display.clear()
        if self.agent:
            self.agent.clear_history()
        self.conversation_log.clear()
        self._append_message("assistant", "你好！我是你的 AI 个人助手 Plaw。我可以帮你操作电脑、执行命令、管理文件等。请告诉我你需要什么帮助？")

    def _on_save(self):
        os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"对话_{ts}.json"
        path, _ = QFileDialog.getSaveFileName(
            self, "保存对话", os.path.join(CONVERSATIONS_DIR, default_name),
            "JSON 文件 (*.json)",
        )
        if not path:
            return
        data = {
            "app": "Plaw",
            "version": "1.0",
            "saved_at": datetime.now().isoformat(),
            "conversation": self.conversation_log,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.statusBar().showMessage(f"✅ 对话已保存: {os.path.basename(path)}")

    def _on_load(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "加载对话", CONVERSATIONS_DIR,
            "JSON 文件 (*.json)",
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.warning(self, "加载失败", f"无法读取文件: {e}")
            return

        # 解析不同格式
        if isinstance(data, list):
            conv = data
        elif isinstance(data, dict) and "conversation" in data:
            conv = data["conversation"]
        else:
            QMessageBox.warning(self, "格式错误", "无法识别的对话格式。")
            return

        self.chat_display.clear()
        if self.agent:
            self.agent.clear_history()
        self.conversation_log.clear()

        for entry in conv:
            role = entry.get("role", "user")
            content = entry.get("content", "")
            self.conversation_log.append(entry)
            self._append_message(role, content)

        self.statusBar().showMessage(f"📂 已加载: {os.path.basename(path)} ({len(conv)} 条消息)")

    def _on_settings(self):
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() == QDialog.Accepted:
            self.cfg = dlg.get_config()
            self._init_agent()
            if self.agent:
                self._append_message("system", "✅ 配置已更新，AI 模型已重新连接。")

    def _on_history(self):
        dlg = CommandHistoryDialog(self)
        dlg.exec()

    # ── 初始化 ─────────────────────────────────────────

    def _check_config(self):
        llm_cfg = get_llm_config(self.cfg)
        if not llm_cfg["api_key"]:
            reply = QMessageBox.question(
                self,
                "需要配置",
                "还没有配置 API Key，是否现在设置？",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self._on_settings()
            else:
                QMessageBox.warning(self, "提示", "请在设置中配置 API Key 后使用。")

        self._init_agent()

    def _init_agent(self):
        llm_cfg = get_llm_config(self.cfg)
        if not llm_cfg["api_key"]:
            self.agent = None
            return
        client = LLMClient(llm_cfg["api_key"], llm_cfg["base_url"], llm_cfg["model"])
        self.agent = Agent(
            client,
            system_prompt=self.cfg.get("system_prompt", ""),
            max_tool_rounds=self.cfg.get("max_tool_rounds", 10),
        )

    def _check_auto_save(self):
        """启动时检查是否有未保存的会话"""
        if not os.path.isfile(AUTO_SAVE_FILE):
            self._show_welcome()
            return

        reply = QMessageBox.question(
            self,
            "恢复会话",
            "检测到上次未保存的对话记录，是否恢复？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                with open(AUTO_SAVE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                conv = data if isinstance(data, list) else data.get("conversation", [])
                for entry in conv:
                    role = entry.get("role", "user")
                    content = entry.get("content", "")
                    self.conversation_log.append(entry)
                    self._append_message(role, content)
                # 恢复成功后删除临时文件，下次启动不再提示
                self._safe_remove(AUTO_SAVE_FILE)
                self.statusBar().showMessage("📂 已恢复上次会话")
            except Exception:
                self._safe_remove(AUTO_SAVE_FILE)
                self._show_welcome()
        else:
            self._safe_remove(AUTO_SAVE_FILE)
            self._show_welcome()

    def _show_welcome(self):
        self._append_message(
            "assistant",
            "你好！我是 **Plaw**，你的 AI 个人助手。\n\n"
            "我可以帮助你：\n"
            "- 💻 执行命令行操作\n"
            "- 📂 读写文件、管理目录\n"
            "- 🖱️ 模拟鼠标键盘操作\n"
            "- 📸 截取屏幕截图\n"
            "- 🐍 运行 Python 代码\n\n"
            "请告诉我你需要什么帮助？",
        )

    @staticmethod
    def _safe_remove(path):
        try:
            if os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass

    # ── 键盘事件 ───────────────────────────────────────

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent

        if (
            obj is self.input_box
            and event.type() == QEvent.KeyPress
        ):
            ke = QKeyEvent(event)
            if (
                ke.key() in (Qt.Key_Return, Qt.Key_Enter)
                and not (ke.modifiers() & Qt.ShiftModifier)
            ):
                self._on_send()
                return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        """关闭前自动保存对话"""
        if self.conversation_log:
            try:
                os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
                data = {
                    "app": "Plaw",
                    "saved_at": datetime.now().isoformat(),
                    "conversation": self.conversation_log,
                }
                with open(AUTO_SAVE_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
        super().closeEvent(event)


# ===================================================================
#  启动入口
# ===================================================================

def run():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    app.setStyleSheet("""
        QMainWindow, QDialog {
            background-color: #11111b;
        }
        QToolTip {
            background-color: #313244;
            color: #cdd6f4;
            border: 1px solid #45475a;
            padding: 4px 8px;
            border-radius: 4px;
        }
    """)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())
