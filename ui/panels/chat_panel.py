"""Plaw - 对话面板（从主窗口拆出的独立组件）"""

import re
import base64
import os
from datetime import datetime

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QFrame, QLabel, QApplication, QCheckBox,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QTextCursor

from core.pinyin.engine import PinyinEngine
from ui.widgets.pinyin_bar import PinyinCandidateBar
from ui.widgets.no_ime_edit import NoIMETextEdit


def html_escape(text: str) -> str:
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#39;")
    return text


def render_markdown(text: str) -> str:
    """简易 markdown → HTML（限制文本长度防崩溃）"""
    # 截断超大输入
    if len(text) > 20000:
        text = text[:20000] + "\n\n… (内容过长已截断)"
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
    text = re.sub(
        r'`([^`]+)`',
        lambda m: (
            '<code style="background:#45475a; color:#f5c2e7; padding:2px 7px; '
            'border-radius:4px; font-family:Consolas,\'Courier New\',monospace; '
            f'font-size:11px;">{html_escape(m.group(1))}</code>'
        ),
        text,
    )
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<i>\1</i>', text)
    text = re.sub(r'^- (.+)', r'• \1', text, flags=re.MULTILINE)
    text = text.replace('\n', '<br>')
    return text


class ChatPanel(QWidget):
    """对话面板：消息气泡展示 + 输入框 + 发送/停止按钮"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.conversation_log = []
        self._streaming_text = ""
        self._agent = None
        self._on_send_callback = None
        self._on_stop_callback = None
        self.user_display_name = "掌门真人"
        self.assistant_display_name = "衡天"
        self._pinyin_engine = PinyinEngine()
        self._setup_ui()

    def set_display_names(self, user_name: str, assistant_name: str):
        self.user_display_name = user_name
        self.assistant_display_name = assistant_name

    def set_agent(self, agent):
        self._agent = agent

    def set_callbacks(self, on_send=None, on_stop=None):
        self._on_send_callback = on_send
        self._on_stop_callback = on_stop

    # ── UI 构建 ────────────────────────────────────────

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 聊天显示区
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
        layout.addWidget(self.chat_display, 1)

        # 底部输入区
        self._setup_input_area(layout)

    def _setup_input_area(self, parent_layout):
        container = QFrame()
        container.setStyleSheet(
            "QFrame { background:#1e1e2e; border-top:1px solid #313244; }"
        )
        cl = QVBoxLayout(container)
        cl.setContentsMargins(16, 8, 16, 10)
        cl.setSpacing(8)

        # 输入行
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_box = NoIMETextEdit()
        self.input_box.setMaximumHeight(72)
        self.input_box.setFont(QFont("Microsoft YaHei", 10))
        self.input_box.setPlaceholderText("输入需求… (Enter 发送 · Shift+Enter 换行 · 直接打拼音选字)")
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

        # 按钮列：纵向居中，与输入框对齐
        btn_col = QVBoxLayout()
        btn_col.setContentsMargins(0, 0, 0, 0)
        btn_col.setSpacing(4)

        self.send_btn = QPushButton("发送")
        self.send_btn.setFixedSize(76, 36)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa; color: #1e1e2e;
                border: none; border-radius: 8px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover  { background-color: #74c7ec; }
            QPushButton:pressed { background-color: #89dceb; }
            QPushButton:disabled { background-color: #585b70; color: #6c7086; }
        """)
        btn_col.addWidget(self.send_btn)

        self.stop_btn = QPushButton("停止")
        self.stop_btn.setFixedSize(76, 36)
        self.stop_btn.setToolTip("停止生成")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8; color: #1e1e2e;
                border: none; border-radius: 8px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover  { background-color: #eba0ac; }
            QPushButton:disabled { background-color: #585b70; color: #6c7086; }
        """)
        btn_col.addWidget(self.stop_btn)

        btn_col.addStretch()
        input_row.addLayout(btn_col)

        cl.addLayout(input_row)

        # 拼音候选栏（直接显示在输入框下方，不弹出）
        self._pinyin_bar = PinyinCandidateBar()
        self._pinyin_bar.candidate_selected.connect(self._on_pinyin_candidate)
        cl.addWidget(self._pinyin_bar)

        # 底部工具栏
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

        toolbar_row.addStretch()

        # 拼音输入状态指示
        self._pinyin_checkbox = QCheckBox("内置拼音")
        self._pinyin_checkbox.setChecked(False)
        self._pinyin_checkbox.setToolTip("启用内置拼音输入法\n打字母直接出候选字，不用系统输入法")
        self._pinyin_checkbox.setStyleSheet("""
            QCheckBox {
                color: #585b70; font-size: 11px; spacing: 2px; padding: 4px 4px;
            }
            QCheckBox::indicator { width: 14px; height: 14px; }
            QCheckBox:checked { color: #89b4fa; font-weight: bold; }
        """)
        self._pinyin_checkbox.setFont(QFont("Microsoft YaHei", 9))
        self._pinyin_checkbox.toggled.connect(self._on_pinyin_toggled)
        toolbar_row.addWidget(self._pinyin_checkbox)

        cl.addLayout(toolbar_row)
        parent_layout.addWidget(container)

        # 信号
        self.send_btn.clicked.connect(self._on_send)
        self.stop_btn.clicked.connect(self._on_stop)
        self.clear_btn.clicked.connect(self._on_clear)
        self.input_box.installEventFilter(self)

    # ── 消息渲染 ───────────────────────────────────────

    def append_message(self, role: str, content: str):
        """追加一条格式化消息并记录日志"""
        if role in ("user", "assistant"):
            self._insert_bubble(role, content)
        else:
            cursor = self.chat_display.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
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

    def display_image(self, img_path: str):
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
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        cursor.insertBlock()
        self.chat_display.setTextCursor(cursor)
        self._scroll_to_bottom()

    def start_streaming(self):
        """开始流式输出"""
        self._streaming_text = ""
        self._had_tool_calls = False

    def append_stream_chunk(self, text: str):
        """追加流式文本块"""
        if text.startswith("__IMG__:"):
            path = text[8:].strip()
            self.display_image(path)
            return
        if text.startswith("__REASONING__:"):
            content = text[14:].strip()
            if content:
                self._insert_reasoning_block(content)
            return

        # 工具执行消息：立即显示（不参与气泡渲染）
        is_tool_msg = text.startswith("\n\n🔧") or text.startswith("\n📋") or text.startswith("\n✅")
        if is_tool_msg:
            self._had_tool_calls = True
            escaped = html_escape(text)
            cursor = self.chat_display.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertHtml(
                f'<span style="color:#cdd6f4; font-size:12px;">{escaped}</span>'
            )
            self.chat_display.setTextCursor(cursor)
            self._scroll_to_bottom()
            return

        # 回复文字：仅累加，结束时统一渲染为气泡
        self._streaming_text += text

    def _insert_reasoning_block(self, content: str):
        """插入折叠的思考过程块"""
        preview = content[:100].replace('\n', ' ')
        html = (
            '<div style="margin:6px 0;">'
            '<details style="background:#1e1e2e; border:1px solid #313244; '
            'border-radius:8px; padding:6px 10px; cursor:pointer;">'
            '<summary style="color:#f5c2e7; font-size:11px; font-weight:bold; '
            'outline:none;">🧠 思考过程 ({len_content} 字符)</summary>'
            '<div style="margin-top:6px; padding:8px; background:#11111b; '
            'border-radius:6px; color:#a6e3a1; font-size:11px; '
            'font-family:Consolas,\'Courier New\',monospace; line-height:1.6; '
            'white-space:pre-wrap;">{escaped}</div>'
            '</details>'
            '</div>'
        ).format(len_content=len(content), escaped=html_escape(content))
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        cursor.insertBlock()
        self.chat_display.setTextCursor(cursor)
        self._scroll_to_bottom()

    def finish_streaming(self, final_response: str = ""):
        """结束流式输出：将累加的流式文本渲染为格式化气泡"""
        has_streamed = bool(self._streaming_text.strip())
        text_to_render = final_response if final_response else self._streaming_text

        # 纯工具执行（已显示实时结果），不需要再插入气泡
        if not has_streamed and self._had_tool_calls and final_response in ("(操作完成)", ""):
            self._streaming_text = ""
            self._had_tool_calls = False
            return

        if text_to_render:
            try:
                self._insert_bubble("assistant", text_to_render)
                QApplication.processEvents()
            except Exception as e:
                print(f"[chat_panel] finish_streaming 失败: {e}")
                cursor = self.chat_display.textCursor()
                cursor.movePosition(QTextCursor.MoveOperation.End)
                cursor.insertHtml(
                    f'<p style="color:#cdd6f4;">{html_escape(text_to_render[:1000])}</p>'
                )

        # 限制日志长度，避免下次重建（load/auto-save 恢复）时过慢
        safe = final_response[:2000] if len(final_response) > 2000 else final_response
        self.conversation_log.append({
            "role": "assistant",
            "content": safe,
            "timestamp": datetime.now().isoformat(),
        })
        self._streaming_text = ""

    def _rebuild_display(self, final_response: str):
        """⚠️ 不再使用 —— 保留空方法防止调用报错"""
        pass

    def _insert_bubble(self, role: str, content: str):
        rendered = render_markdown(content)
        if role == "user":
            html = (
                '<div style="text-align:right; margin:10px 0;">'
                '  <div style="display:inline-block; background:#45475a; color:#cdd6f4; '
                '              padding:10px 16px; border-radius:16px 16px 4px 16px; '
                '              max-width:75%; text-align:left; font-size:13px; line-height:1.6;">'
                '    <div style="margin-bottom:6px;">'
                f'      <b style="color:#89b4fa; font-size:11px;">🧑 {html_escape(self.user_display_name)}</b>'
                '    </div>'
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
                '    <div style="margin-bottom:6px;">'
                f'      <b style="color:#a6e3a1; font-size:11px;">🤖 {html_escape(self.assistant_display_name)}</b>'
                '    </div>'
                f'    {rendered}'
                '  </div>'
                '</div>'
            )
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        cursor.insertBlock()
        self.chat_display.setTextCursor(cursor)

    def _scroll_to_bottom(self):
        QApplication.processEvents()
        sb = self.chat_display.verticalScrollBar()
        sb.setValue(sb.maximum())

    def clear_all(self):
        """清空对话"""
        self.chat_display.clear()
        self.conversation_log.clear()

    def set_input_enabled(self, enabled: bool):
        self.send_btn.setEnabled(enabled)
        self.stop_btn.setEnabled(not enabled)

    def get_input_text(self) -> str:
        return self.input_box.toPlainText().strip()

    def clear_input(self):
        self.input_box.clear()

    # ── 事件 ───────────────────────────────────────────

    def _on_send(self):
        if self._on_send_callback:
            self._on_send_callback()

    def _on_stop(self):
        if self._on_stop_callback:
            self._on_stop_callback()

    def _on_clear(self):
        self.clear_all()
        if self._agent:
            self._agent.clear_history()
        self.append_message("assistant", f"你好！我是你的 AI 个人助手 {self.assistant_display_name}。我可以帮你操作电脑、执行命令、管理文件等。请告诉我你需要什么帮助？")

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent
        if (
            obj is self.input_box
            and event.type() == QEvent.KeyPress
        ):
            ke = QKeyEvent(event)
            key = ke.key()
            text = ke.text()
            modifiers = ke.modifiers()

            # 拼音候选激活时的快捷键处理
            if self._pinyin_checkbox.isChecked() and self._pinyin_bar.isVisible():
                if Qt.Key_1 <= key <= Qt.Key_6:
                    idx = key - Qt.Key_1
                    self._select_pinyin_candidate(idx)
                    return True
                if key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
                    if self._pinyin_bar.isVisible():
                        self._select_pinyin_candidate(0)
                        return True
                if key == Qt.Key_Escape:
                    self._pinyin_bar.clear()
                    self._pinyin_engine.state.reset()
                    return True

            # Enter 发送（无 Shift）
            if (
                key in (Qt.Key_Return, Qt.Key_Enter)
                and not (modifiers & Qt.ShiftModifier)
            ):
                self._on_send()
                return True

            # 拼音输入：仅 ASCII 字母键触发更新（排除中文等非拼音字符）
            if self._pinyin_checkbox.isChecked() and text and len(text) == 1 and ('a' <= text <= 'z' or 'A' <= text <= 'Z'):
                QTimer.singleShot(0, self._update_pinyin_state)
                return super().eventFilter(obj, event)

            # Backspace 也要更新拼音状态
            if key == Qt.Key_Backspace:
                QTimer.singleShot(0, self._update_pinyin_state)
                return super().eventFilter(obj, event)

        return super().eventFilter(obj, event)

    def _on_pinyin_toggled(self, checked: bool):
        if checked:
            self.input_box.set_ime_blocked(True)
            self._pinyin_checkbox.setStyleSheet("""
                QCheckBox { color: #585b70; font-size: 11px; spacing: 2px; padding: 4px 4px; }
                QCheckBox::indicator { width: 14px; height: 14px; }
                QCheckBox:checked { color: #89b4fa; font-weight: bold; }
            """)
        else:
            self.input_box.set_ime_blocked(False)
            self._pinyin_bar.clear()
            self._pinyin_engine.state.reset()
            self._pinyin_checkbox.setStyleSheet("""
                QCheckBox { color: #6c7086; font-size: 11px; spacing: 2px; padding: 4px 4px; }
                QCheckBox::indicator { width: 14px; height: 14px; }
            """)

    def _update_pinyin_state(self):
        if not self._pinyin_checkbox.isChecked():
            return
        text = self.input_box.toPlainText()
        cursor = self.input_box.textCursor()
        cursor_pos = cursor.position()
        self._pinyin_engine.process_text_change(text, cursor_pos)
        if self._pinyin_engine.has_candidates():
            candidates = self._pinyin_engine.get_display_candidates()
            self._pinyin_bar.set_candidates(candidates)
            self._pinyin_bar.set_pinyin_text(self._pinyin_engine.state.pinyin_buffer)
            self._pinyin_checkbox.setStyleSheet("""
                QCheckBox { color: #89b4fa; font-size: 11px; spacing: 2px; padding: 4px 4px; font-weight: bold; }
                QCheckBox::indicator { width: 14px; height: 14px; }
                QCheckBox:checked { color: #89b4fa; font-weight: bold; }
            """)
        else:
            self._pinyin_bar.clear()
            self._pinyin_checkbox.setStyleSheet("""
                QCheckBox { color: #585b70; font-size: 11px; spacing: 2px; padding: 4px 4px; }
                QCheckBox::indicator { width: 14px; height: 14px; }
                QCheckBox:checked { color: #89b4fa; font-weight: bold; }
            """)

    def _select_pinyin_candidate(self, index: int):
        char, pinyin, start, end = self._pinyin_engine.select_candidate(index)
        if not char:
            return
        if start < 0 or end <= start:
            self._pinyin_engine.state.reset()
            self._pinyin_bar.clear()
            return
        cursor = self.input_box.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        cursor.insertText(char)
        self._pinyin_engine.state.reset()
        self._pinyin_bar.clear()

    def _on_pinyin_candidate(self, char: str):
        cursor = self.input_box.textCursor()
        state = self._pinyin_engine.state
        if state.pinyin_start < 0 or state.pinyin_end <= state.pinyin_start:
            self._pinyin_engine.state.reset()
            self._pinyin_bar.clear()
            return
        cursor.setPosition(state.pinyin_start)
        cursor.setPosition(state.pinyin_end, QTextCursor.KeepAnchor)
        cursor.insertText(char)
        self._pinyin_engine.state.reset()
        self._pinyin_bar.clear()
