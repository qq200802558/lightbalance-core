"""Plaw - AI 个人助手 桌面主界面（骨架版）

职责：
  1. 布局编排（QSplitter 三栏）
  2. 配置管理 & Agent 初始化
  3. WorkerThread 管理（发送/停止）
  4. 对话保存/加载/自动恢复
  5. 键盘事件转发

所有功能面板独立在 panels/ 和 widgets/ 中。
"""

import sys
import os
import json
from datetime import datetime

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTabWidget, QPushButton, QLabel, QFrame, QMessageBox,
    QFileDialog,
)
from PySide6.QtCore import Qt, QThread, Signal, QEvent
from PySide6.QtGui import QFont, QKeyEvent

# ── 项目路径 ──
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import load_config, get_llm_config
from core.llm import LLMClient
from core.agent import Agent

from ui.panels.chat_panel import ChatPanel
from ui.panels.file_browser import FileBrowserPanel
from ui.panels.code_editor import CodeEditorPanel
from ui.panels.output_panel import OutputPanel
from ui.widgets.settings_dialog import SettingsDialog
from ui.widgets.command_history_dialog import CommandHistoryDialog

CONVERSATIONS_DIR = os.path.join(ROOT, "conversations")
AUTO_SAVE_FILE = os.path.join(CONVERSATIONS_DIR, "auto_save.json")


# ===================================================================
#  后台工作线程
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
        except Exception as e:
            self.output.emit(f"\n\n❌ 错误: {e}")
        finally:
            self.finished_signal.emit()


# ===================================================================
#  主窗口
# ===================================================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.agent = None
        self.worker = None
        self._setup_ui()
        self._check_config()
        self._check_auto_save()

    # ── UI 构建 ────────────────────────────────────────

    def _setup_ui(self):
        self.setWindowTitle("Plaw - AI 个人助手")
        self.setMinimumSize(1100, 720)
        self.resize(1300, 800)

        # 全局样式
        self.setStyleSheet("""
            QMainWindow { background-color: #11111b; }
            QSplitter::handle {
                background: #313244;
                width: 1px;
            }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self._setup_header(main_layout)

        # ── 三栏布局 ──
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)
        self.splitter.setChildrenCollapsible(False)

        # 左：文件浏览器
        self.file_browser = FileBrowserPanel(root_path=ROOT)
        self.file_browser.setMinimumWidth(200)
        self.file_browser.setMaximumWidth(400)
        self.splitter.addWidget(self.file_browser)

        # 中：聊天 + 编辑器 Tab 切换
        self.center_tabs = QTabWidget()
        self.center_tabs.setDocumentMode(True)
        self.center_tabs.setStyleSheet("""
            QTabWidget::pane { border: none; background: transparent; }
            QTabBar::tab {
                background: #181825; color: #6c7086;
                border: none; padding: 6px 16px;
                font-size: 11px; min-width: 60px;
            }
            QTabBar::tab:selected {
                background: #1e1e2e; color: #cdd6f4;
                border-bottom: 2px solid #89b4fa;
            }
            QTabBar::tab:hover { color: #cdd6f4; }
        """)

        self.chat = ChatPanel()
        self.chat.set_callbacks(on_send=self._on_send, on_stop=self._on_stop)
        self.center_tabs.addTab(self.chat, "💬 对话")

        self.editor = CodeEditorPanel()
        self.center_tabs.addTab(self.editor, "📝 编辑器")

        # 文件浏览器双击 → 编辑器打开
        self.file_browser.file_selected.connect(self._on_file_selected)

        self.splitter.addWidget(self.center_tabs)

        # 右：输出面板
        self.output_panel = OutputPanel()
        self.output_panel.setMinimumWidth(280)
        self.output_panel.setMaximumWidth(500)
        self.splitter.addWidget(self.output_panel)

        # 比例：1:3:1.2
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 3)
        self.splitter.setStretchFactor(2, 1)
        self.splitter.setSizes([240, 600, 320])

        main_layout.addWidget(self.splitter, 1)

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
        hdr.setFixedHeight(44)
        hdr.setStyleSheet(
            "QFrame { background:#1e1e2e; border-bottom:1px solid #313244; }"
        )
        row = QHBoxLayout(hdr)
        row.setContentsMargins(14, 0, 14, 0)

        title = QLabel("🤖 Plaw")
        title.setStyleSheet("color:#cdd6f4; font-size:15px; font-weight:bold;")
        row.addWidget(title)

        subtitle = QLabel("AI 个人助手")
        subtitle.setStyleSheet("color:#6c7086; font-size:11px; margin-left:4px;")
        row.addWidget(subtitle)

        row.addStretch()

        # 工具栏按钮
        btn_style = """
            QPushButton {
                background: transparent; color: #6c7086;
                border: 1px solid transparent; border-radius: 4px;
                padding: 4px 10px; font-size: 11px;
            }
            QPushButton:hover {
                background: #313244; color: #cdd6f4;
                border: 1px solid #45475a;
            }
        """

        self.save_btn = QPushButton("💾 保存")
        self.save_btn.setStyleSheet(btn_style)
        self.save_btn.clicked.connect(self._on_save)
        row.addWidget(self.save_btn)

        self.load_btn = QPushButton("📂 加载")
        self.load_btn.setStyleSheet(btn_style)
        self.load_btn.clicked.connect(self._on_load)
        row.addWidget(self.load_btn)

        self.history_btn = QPushButton("📋 历史")
        self.history_btn.setStyleSheet(btn_style)
        self.history_btn.clicked.connect(self._on_history)
        row.addWidget(self.history_btn)

        self.settings_btn = QPushButton("⚙️")
        self.settings_btn.setStyleSheet(btn_style)
        self.settings_btn.setFixedWidth(36)
        self.settings_btn.clicked.connect(self._on_settings)
        row.addWidget(self.settings_btn)

        # 状态指示
        self.status_icon = QLabel("●")
        self.status_icon.setStyleSheet("color:#a6e3a1; font-size:12px; margin-left:8px;")
        row.addWidget(self.status_icon)

        self.status_text = QLabel("就绪")
        self.status_text.setStyleSheet("color:#6c7086; font-size:10px; margin-left:2px;")
        row.addWidget(self.status_text)

        parent_layout.addWidget(hdr)

    # ── 发送 / 停止 ────────────────────────────────────

    def _on_send(self):
        text = self.chat.get_input_text()
        if not text:
            return
        if not self.agent:
            QMessageBox.warning(self, "提示", "请先在设置中配置 API Key。")
            return

        # 显示用户消息
        self.chat.append_message("user", text)
        self.chat.clear_input()

        # 更新 UI 状态
        self.chat.set_input_enabled(False)
        self.status_icon.setStyleSheet("color:#f9e2af; font-size:12px;")
        self.status_text.setText("处理中…")
        self.statusBar().showMessage("AI 正在回复…")

        # 插入流式占位
        self.chat.start_streaming()

        # 启动工作线程
        self.worker = WorkerThread(self.agent, text)
        self.worker.output.connect(self._on_worker_output)
        self.worker.finished_signal.connect(self._on_worker_finished)
        self.worker.start()

    def _on_stop(self):
        if self.agent:
            self.agent.stop()
        self.chat.set_input_enabled(True)
        self.status_text.setText("已停止")
        self.statusBar().showMessage("已停止")

    def _on_file_selected(self, path: str):
        """文件浏览器双击 → 在编辑器中打开"""
        self.center_tabs.setCurrentIndex(1)  # 切换到编辑器 Tab
        self.editor.open_file(path)

    def _on_worker_output(self, text: str):
        self.chat.append_stream_chunk(text)

    def _on_worker_finished(self):
        self.chat.set_input_enabled(True)
        self.status_icon.setStyleSheet("color:#a6e3a1; font-size:12px;")
        self.status_text.setText("就绪")
        self.statusBar().showMessage("就绪")

        final_text = self.chat._streaming_text.strip()
        if final_text and not final_text.endswith("⏹️ 已停止"):
            final_response = self._extract_last_assistant_content()
            if final_response:
                self.chat.finish_streaming(final_response)

    def _extract_last_assistant_content(self) -> str:
        if not self.agent:
            return ""
        for msg in reversed(self.agent.messages):
            if msg.get("role") == "assistant":
                content = msg.get("content", "")
                if content and content.strip():
                    return content.strip()
        return ""

    # ── 工具栏按钮 ─────────────────────────────────────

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
            "conversation": self.chat.conversation_log,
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

        if isinstance(data, list):
            conv = data
        elif isinstance(data, dict) and "conversation" in data:
            conv = data["conversation"]
        else:
            QMessageBox.warning(self, "格式错误", "无法识别的对话格式。")
            return

        self.chat.clear_all()
        if self.agent:
            self.agent.clear_history()

        for entry in conv:
            role = entry.get("role", "user")
            content = entry.get("content", "")
            self.chat.conversation_log.append(entry)
            self.chat.append_message(role, content)

        self.statusBar().showMessage(f"📂 已加载: {os.path.basename(path)} ({len(conv)} 条消息)")

    def _on_settings(self):
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() == QDialog.Accepted:
            self.cfg = dlg.get_config()
            self._init_agent()
            if self.agent:
                self.chat.append_message("system", "✅ 配置已更新，AI 模型已重新连接。")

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
        self.chat.set_agent(self.agent)

    def _check_auto_save(self):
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
                    self.chat.conversation_log.append(entry)
                    self.chat.append_message(role, content)
                self._safe_remove(AUTO_SAVE_FILE)
                self.statusBar().showMessage("📂 已恢复上次会话")
            except Exception:
                self._safe_remove(AUTO_SAVE_FILE)
                self._show_welcome()
        else:
            self._safe_remove(AUTO_SAVE_FILE)
            self._show_welcome()

    def _show_welcome(self):
        self.chat.append_message(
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
        if (
            obj is self.chat.input_box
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
        if self.chat.conversation_log:
            try:
                os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
                data = {
                    "app": "Plaw",
                    "saved_at": datetime.now().isoformat(),
                    "conversation": self.chat.conversation_log,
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
