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
    QFileDialog, QDialog,
)
from PySide6.QtCore import Qt, QThread, Signal, QEvent, QTimer
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtGui import QGuiApplication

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
import webbrowser

CONVERSATIONS_DIR = os.path.join(ROOT, "conversations")
AUTO_SAVE_FILE = os.path.join(CONVERSATIONS_DIR, "auto_save.json")

# ── 文本文件扩展名（白名单） ──
TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css", ".scss",
    ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".md", ".txt", ".log", ".csv", ".tsv", ".env",
    ".gitignore", ".dockerfile", ".editorconfig", ".prettierrc",
    ".sh", ".bat", ".ps1", ".cmd", ".bash",
    ".sql", ".java", ".cpp", ".h", ".c", ".hpp", ".cc", ".cxx",
    ".go", ".rs", ".rb", ".php", ".vue", ".svelte", ".astro",
    ".lua", ".pl", ".pm", ".r", ".m", ".swift", ".kt", ".kts",
    ".gradle", ".properties", ".cfg", ".jsonc",
    ".svg",  # SVG 是文本
}  # fmt: skip


def is_text_file(path: str) -> bool:
    """快速判断文件是否为可文本编辑的文件"""
    if not os.path.isfile(path):
        return False
    _, ext = os.path.splitext(path)
    if ext.lower() in TEXT_EXTENSIONS:
        return True
    # 无扩展名或未知扩展名→尝试读前 8KB 检测是否含 null 字节
    try:
        with open(path, "rb") as f:
            head = f.read(8192)
        return b"\x00" not in head
    except Exception:
        return False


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
        assistant_name = self.cfg.get("assistant_name", "衡天")
        self.setWindowTitle(f"{assistant_name} - AI 个人助手")
        self.setMinimumSize(1100, 720)
        
        # 获取屏幕尺寸并设置窗口
        screen_geometry = QGuiApplication.primaryScreen().geometry()
        screen_width = screen_geometry.width()
        screen_height = screen_geometry.height()
        
        # 设置窗口宽度为1300，高度为屏幕高度
        window_width = min(1300, screen_width - 40)
        window_height = screen_height - 40  # 减去任务栏高度
        self.resize(window_width, window_height)
        
        # 居中显示
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        self.move(x, y)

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
        user_name = self.cfg.get("user_name", "掌门真人")
        assistant_name = self.cfg.get("assistant_name", "衡天")
        self.chat.set_display_names(user_name, assistant_name)
        self.center_tabs.addTab(self.chat, "💬 对话")

        self.editor = CodeEditorPanel()
        self.center_tabs.addTab(self.editor, "📝 编辑器")

        # 文件浏览器：单击预览，双击编辑
        self.file_browser.file_previewed.connect(self._on_file_preview)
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

        # 自动加载当前工作计划到工作流面板
        try:
            from core.plan_manager import load_current_plan
            plan = load_current_plan()
            if plan:
                self.output_panel.update_workflow(plan)
        except Exception:
            pass

    def _setup_header(self, parent_layout):
        hdr = QFrame()
        hdr.setFixedHeight(44)
        hdr.setStyleSheet(
            "QFrame { background:#1e1e2e; border-bottom:1px solid #313244; }"
        )
        row = QHBoxLayout(hdr)
        row.setContentsMargins(14, 0, 14, 0)

        assistant_name = self.cfg.get("assistant_name", "衡天")
        title = QLabel(f"🤖 {assistant_name}")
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

        # 面板按钮
        self.panel_btn = QPushButton("🌐 面板")
        self.panel_btn.setStyleSheet(btn_style)
        self.panel_btn.clicked.connect(lambda: webbrowser.open("http://127.0.0.1:5173"))
        row.addWidget(self.panel_btn)

        # 模型标签
        self.model_label = QLabel("⚪ 等待")
        self.model_label.setStyleSheet("color:#6c7086; font-size:10px; padding:2px 6px;")
        row.addWidget(self.model_label)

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

    # ── Toast 提示（自动消失，非对话框） ─────────────

    def _show_toast(self, message: str, duration_ms: int = 2500):
        """在窗口中央显示一个自动消失的提示标签"""
        from PySide6.QtWidgets import QLabel

        toast = QLabel(message, self.centralWidget())
        toast.setAlignment(Qt.AlignCenter)
        toast.setWordWrap(True)
        toast.setStyleSheet(f"""
            QLabel {{
                background: #313244; color: #f38ba8;
                border: 1px solid #f38ba8; border-radius: 8px;
                padding: 10px 20px; font-size: 12px;
            }}
        """)
        toast.adjustSize()
        pw = self.centralWidget().width()
        ph = self.centralWidget().height()
        tw = min(toast.width() + 40, pw - 40)
        th = min(toast.height() + 20, ph - 40)
        toast.setFixedSize(tw, th)
        toast.move((pw - tw) // 2, (ph - th) // 2 - 60)
        toast.show()
        toast.raise_()
        QTimer.singleShot(duration_ms, toast.deleteLater)

    def _on_file_preview(self, path: str):
        """文件浏览器单击 → 在编辑器 Tab 中预览（替换上次预览）"""
        if not is_text_file(path):
            self._show_toast(f"⚠️ {os.path.basename(path)}\n不支持的文件类型，无法预览")
            return
        self.center_tabs.setCurrentIndex(1)  # 切换到编辑器 Tab
        self.editor.preview_file(path)

    def _on_file_selected(self, path: str):
        """文件浏览器双击 → 在编辑器中打开新 Tab"""
        if not is_text_file(path):
            self._show_toast(f"⚠️ {os.path.basename(path)}\n不支持的文件类型，无法打开")
            return
        self.center_tabs.setCurrentIndex(1)  # 切换到编辑器 Tab
        self.editor.open_file(path)

    # ── Agent 回调 → UI 更新 ──────────────────────────

    def _on_tool_start(self, tool_name: str, arguments: dict):
        """工具调用开始时更新 UI"""
        self.output_panel.add_tool_call(tool_name, arguments, status="running")
        self.output_panel.switch_to_tab(2)  # 切换到工具调用 Tab
        self.statusBar().showMessage(f"🔧 正在执行: {tool_name}")

    def _on_tool_end(self, tool_name: str, result: str, success: bool):
        """工具调用结束时更新 UI"""
        status = "success" if success else "error"
        self.output_panel.add_tool_call(tool_name, {"result": result[:80]}, status=status)
        self.output_panel.append_command(f"$ {tool_name}")
        self.output_panel.append_result(result, success)
        self.statusBar().showMessage(f"{'✅' if success else '❌'} {tool_name} 完成")

    def _on_plan_update(self, plan_data: dict):
        """工作计划更新时刷新工作流面板"""
        self.output_panel.update_workflow(plan_data)

    def _on_worker_output(self, text: str):
        """处理工作线程的流式输出块"""
        # 模型标记
        if text.startswith("__MODEL__:"):
            model = text[9:].strip()
            color = "#89b4fa" if model == "remote" else "#a6e3a1"
            name = "云端" if model == "remote" else "本地"
            self.model_label.setText(f"🧠 {name}")
            self.model_label.setStyleSheet(f"color:{color}; font-size:10px; padding:2px 6px; border:1px solid {color}; border-radius:3px;")
            return

        # HTML 预览标记
        if text.startswith("__HTML__:"):
            filename = text[9:].strip()
            if filename:
                self.output_panel.load_html_page(filename)
            return

        try:
            self.chat.append_stream_chunk(text)
        except Exception as e:
            print(f"[main_window] append_stream_chunk 失败: {e}")
        # 检测工具调用并记录到输出面板
        try:
            import re as _re
            m = _re.search(r'正在执行: (\w+)\(', text)
            if m:
                tool_name = m.group(1)
                # 尝试提取参数
                args_text = text[text.find("(")+1:text.rfind(")")]
                try:
                    import json as _json
                    args = _json.loads("{" + args_text + "}") if args_text.strip() and "{" not in args_text else {"raw": args_text[:100]}
                except Exception:
                    args = {"raw": args_text[:100]}
                self.output_panel.add_tool_call(tool_name, args, "running")
            elif "执行完成" in text or "❌ 错误" in text:
                is_ok = "✅" in text
                self.output_panel.tool_calls.update_call_status(
                    "" if "错误" in text else "",
                    "success" if is_ok else "error",
                )
        except Exception:
            pass

    def _on_worker_finished(self):
        """工作线程完成后的清理和显示更新"""
        self.chat.set_input_enabled(True)
        self.status_icon.setStyleSheet("color:#a6e3a1; font-size:12px;")
        self.status_text.setText("就绪")
        self.statusBar().showMessage("就绪")

        full_text = self.chat._streaming_text.strip()
        if full_text.endswith("⏹️ 已停止"):
            return

        try:
            if full_text:
                clean_text = self._clean_streaming_text(full_text)
                if not clean_text:
                    clean_text = self._safe_last_assistant_content() or full_text[:1500]
                self.chat.finish_streaming(clean_text)
            elif not self.chat._had_tool_calls:
                # 既无流式文字也无工具调用，回退到历史
                fallback = self._safe_last_assistant_content()
                if fallback:
                    self.chat.finish_streaming(fallback)
        except Exception as e:
            import traceback
            with open("debug_err.log", "a", encoding="utf-8") as f:
                f.write(f"[main_window] finish_streaming 失败: {e}\n")
                traceback.print_exc(file=f)
            fallback = self._safe_last_assistant_content()
            self.chat.finish_streaming(fallback or "(操作完成)")

    def _clean_streaming_text(self, raw: str) -> str:
        """清理流式文本：去除工具调用标记，保留工具返回结果"""
        import re
        cleaned = re.sub(r'\n*🔧 正在执行: \w+\(.*?\)\n*', '\n', raw)
        # 移除 ✅ xxx 执行完成 行
        cleaned = re.sub(r'\n*✅ .+?执行完成\n*', '\n', cleaned)
        # 限制最大长度
        if len(cleaned) > 5000:
            cleaned = cleaned[:5000] + "\n\n… (内容过长已截断)"
        return cleaned.strip()

    def _safe_last_assistant_content(self) -> str:
        """安全获取最后一条 assistant 内容"""
        if not self.agent:
            return ""
        for msg in reversed(self.agent.messages):
            if msg.get("role") == "assistant":
                content = msg.get("content", "")
                if content and content.strip():
                    return content.strip()[:3000]
        return ""

    # ── 工具栏按钮 ─────────────────────────────────────

    def _on_save(self):
        os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"对话_{ts}.json"
        path, fmt = QFileDialog.getSaveFileName(
            self, "保存对话", os.path.join(CONVERSATIONS_DIR, default_name),
            "JSON 文件 (*.json);;Markdown 文件 (*.md)",
        )
        if not path:
            return
        
        if path.endswith('.md'):
            # 导出为 Markdown 格式
            md_content = self._conversation_to_markdown()
            with open(path, "w", encoding="utf-8") as f:
                f.write(md_content)
        else:
            # 导出为 JSON 格式
            data = {
                "app": "Plaw",
                "version": "1.0",
                "saved_at": datetime.now().isoformat(),
                "conversation": self.chat.conversation_log,
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        
        self.statusBar().showMessage(f"✅ 对话已保存: {os.path.basename(path)}")

    def _conversation_to_markdown(self) -> str:
        """将对话转换为 Markdown 格式"""
        lines = []
        lines.append(f"# 对话记录")
        lines.append(f"")
        lines.append(f"**创建时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"**消息数量**: {len(self.chat.conversation_log)}")
        lines.append(f"")
        lines.append("---")
        lines.append("")
        
        for idx, entry in enumerate(self.chat.conversation_log, 1):
            role = entry.get("role", "user")
            sender = entry.get("sender", role)
            content = entry.get("content", "")
            timestamp = entry.get("timestamp", "")
            
            # 确定角色标签
            if role == "assistant":
                lines.append(f"## {idx}. 🤖 {sender}")
            elif role == "user":
                lines.append(f"## {idx}. 👤 {sender}")
            elif role == "system":
                lines.append(f"## {idx}. 📢 系统")
            else:
                lines.append(f"## {idx}. {sender}")
            
            if timestamp:
                lines.append(f"**时间**: {timestamp}")
            
            lines.append("")
            lines.append(content)
            lines.append("")
            lines.append("---")
            lines.append("")
        
        return "\n".join(lines)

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
        # 加载工作计划到输出面板
        self._refresh_workflow()

        # 连接 Agent LLM 调试回调 -> 输出面板
        self.agent._on_llm_request = self._on_llm_request
        self.agent._on_tool_debug = self._on_tool_debug
        self.agent._on_llm_response = self._on_llm_response
        self.agent._on_llm_error = self._on_llm_error

    def _on_llm_response(self, summary: str, duration_ms: float):
        self.output_panel.log_llm_response(summary, duration_ms)

    def _on_llm_error(self, error: str):
        self.output_panel.log_llm_error(error)

    def _on_llm_request(self, messages: list, tool_names: list):
        self.output_panel.log_llm_request(messages, tool_names)

    def _on_tool_debug(self, name: str, args: dict, result: str):
        self.output_panel.log_tool_debug(name, args, result)

    def _refresh_workflow(self):
        """刷新输出面板的工作流进度"""
        try:
            from core.plan_manager import load_current_plan
            plan = load_current_plan()
            self.output_panel.update_workflow(plan)
        except Exception:
            pass

        # ── 连接 Agent 回调 → UI 更新 ──
        self.agent._on_tool_start = self._on_tool_start
        self.agent._on_tool_end = self._on_tool_end
        self.agent._on_plan_update = self._on_plan_update

    def _check_auto_save(self):
        """默认加载最后一次对话记录"""
        if not os.path.isfile(AUTO_SAVE_FILE):
            self._show_welcome()
            return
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

    def _show_welcome(self):
        assistant_name = self.cfg.get("assistant_name", "衡天")
        user_name = self.cfg.get("user_name", "掌门真人")
        self.chat.append_message(
            "assistant",
            f"你好！我是 **{assistant_name}**，你的 AI 个人助手。\n\n"
            "我可以帮助你：\n"
            "- 💻 执行命令行操作\n"
            "- 📂 读写文件、管理目录\n"
            "- 🖱️ 模拟鼠标键盘操作\n"
            "- 📸 截取屏幕截图\n"
            "- 🐍 运行 Python 代码\n\n"
            f"请问 {user_name} 需要什么帮助？",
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
