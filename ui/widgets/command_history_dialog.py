"""Plaw - 命令历史对话框"""

import json
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QMessageBox,
)
from PySide6.QtCore import Qt
from core.tools import execute_tool, load_history, save_history


def html_escape(text: str) -> str:
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#39;")
    return text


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

        self.detail_label = QLabel("选择一个命令查看详情")
        self.detail_label.setWordWrap(True)
        self.detail_label.setStyleSheet(
            "color:#6c7086; font-size:11px; padding:8px 12px; "
            "background:#1e1e2e; border:1px solid #313244; border-radius:6px;"
        )
        layout.addWidget(self.detail_label)

        # 按钮行
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        btn_style = """
            QPushButton {
                background:#313244; color:#cdd6f4;
                border:1px solid #45475a; border-radius:6px;
                padding:6px 16px; font-size:12px;
            }
            QPushButton:hover { background:#45475a; }
            QPushButton:disabled { color:#6c7086; }
        """

        self.run_btn = QPushButton("▶ 重新执行")
        self.run_btn.setStyleSheet(btn_style)
        self.run_btn.setEnabled(False)
        self.run_btn.clicked.connect(self._on_run)
        btn_row.addWidget(self.run_btn)

        self.delete_btn = QPushButton("🗑 删除")
        self.delete_btn.setStyleSheet(btn_style)
        self.delete_btn.setEnabled(False)
        self.delete_btn.clicked.connect(self._on_delete)
        btn_row.addWidget(self.delete_btn)

        self.clear_btn = QPushButton("清空全部")
        self.clear_btn.setStyleSheet(btn_style)
        self.clear_btn.clicked.connect(self._on_clear)
        btn_row.addWidget(self.clear_btn)

        btn_row.addStretch()

        self.close_btn = QPushButton("关闭")
        self.close_btn.setStyleSheet(btn_style)
        self.close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.close_btn)

        layout.addLayout(btn_row)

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
