"""Plaw - 代码编辑器面板

功能：
- 行号显示
- 关键词语法高亮
- 只读/编辑模式切换
- 当前文件路径显示
- 多文件 Tab 支持
"""

import os
import re

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit, QPushButton,
    QLabel, QFrame, QTabWidget, QFileDialog, QMessageBox,
    QApplication,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QFont, QTextCursor, QTextCharFormat, QSyntaxHighlighter,
    QColor, QPainter,
)

# ── Python 关键词列表 ──
PY_KEYWORDS = [
    "False", "None", "True", "and", "as", "assert", "async", "await",
    "break", "class", "continue", "def", "del", "elif", "else", "except",
    "finally", "for", "from", "global", "if", "import", "in", "is",
    "lambda", "nonlocal", "not", "or", "pass", "raise", "return",
    "try", "while", "with", "yield",
]


class PythonHighlighter(QSyntaxHighlighter):
    """简易 Python 语法高亮"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rules = []

        # 关键词
        kw_fmt = QTextCharFormat()
        kw_fmt.setForeground(QColor("#cba6f7"))
        kw_fmt.setFontWeight(QFont.Weight.Bold)
        for kw in PY_KEYWORDS:
            self._rules.append((rf"\b{kw}\b", kw_fmt))

        # 字符串
        str_fmt = QTextCharFormat()
        str_fmt.setForeground(QColor("#a6e3a1"))
        self._rules.append((r'"[^"]*"', str_fmt))
        self._rules.append((r"'[^']*'", str_fmt))

        # 注释
        cmt_fmt = QTextCharFormat()
        cmt_fmt.setForeground(QColor("#6c7086"))
        self._rules.append((r"#.*$", cmt_fmt))

        # 装饰器 @xxx
        dec_fmt = QTextCharFormat()
        dec_fmt.setForeground(QColor("#f5c2e7"))
        self._rules.append((r"@\w+", dec_fmt))

        # 数字
        num_fmt = QTextCharFormat()
        num_fmt.setForeground(QColor("#fab387"))
        self._rules.append((r"\b\d+\.?\d*\b", num_fmt))

        # 内置函数
        builtin_fmt = QTextCharFormat()
        builtin_fmt.setForeground(QColor("#89b4fa"))
        builtins = ["print", "len", "range", "int", "str", "list", "dict",
                    "open", "import", "isinstance", "type", "super", "hasattr",
                    "getattr", "setattr", "enumerate", "zip", "map", "filter",
                    "sorted", "reversed", "any", "all", "sum", "min", "max",
                    "abs", "round", "format", "repr", "eval", "exec",
                    "__import__"]
        for b in builtins:
            self._rules.append((rf"\b{b}(?=\s*\()", builtin_fmt))

    def highlightBlock(self, text: str):
        for pattern, fmt in self._rules:
            for match in re.finditer(pattern, text):
                start = match.start()
                length = match.end() - start
                self.setFormat(start, length, fmt)


class LineNumberArea(QWidget):
    """行号区域"""

    def __init__(self, editor):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self):
        return self._editor._line_number_width()

    def paintEvent(self, event):
        self._editor._paint_line_numbers(event)


class CodeEditor(QPlainTextEdit):
    """带行号和语法高亮的代码编辑器"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(QFont("Consolas", 11))
        self.setStyleSheet("""
            QPlainTextEdit {
                background-color: #1e1e2e;
                color: #cdd6f4;
                border: none;
                padding: 4px 0;
                selection-background-color: #45475a;
            }
        """)
        self.setTabStopDistance(28)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)

        # 行号
        self._line_number_area = LineNumberArea(self)
        self.blockCountChanged.connect(self._update_line_number_width)
        self.updateRequest.connect(self._update_line_number_area)
        self._update_line_number_width()

        # 语法高亮
        self._highlighter = PythonHighlighter(self.document())

        # 当前文件路径
        self._file_path = None
        self._is_modified = False
        self.textChanged.connect(self._on_text_changed)

    def _line_number_width(self):
        digits = len(str(max(1, self.blockCount())))
        return 30 + 10 * digits

    def _update_line_number_width(self, _new_block_count=None):
        self.setViewportMargins(self._line_number_width(), 0, 0, 0)

    def _update_line_number_area(self, rect, dy):
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(0, rect.y(),
                                          self._line_number_area.width(),
                                          rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_width()

    def _paint_line_numbers(self, event):
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), QColor("#181825"))
        painter.setPen(QColor("#585b70"))
        painter.setFont(QFont("Consolas", 9))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        bottom = top + self.blockBoundingRect(block).height()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(
                    0, int(top), self._line_number_area.width() - 6,
                    int(bottom - top),
                    Qt.AlignRight, str(block_number + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + self.blockBoundingRect(block).height()
            block_number += 1

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        width = self._line_number_width()
        self._line_number_area.setGeometry(cr.left(), cr.top(), width, cr.height())

    def _on_text_changed(self):
        self._is_modified = True

    def load_file(self, path: str):
        """加载文件到编辑器（失败也记录路径，防止重复打开）"""
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.setPlainText(content)
            self._file_path = path
            self._is_modified = False
            return True
        except Exception as e:
            # 即使读取失败也记录路径，保证去重逻辑不失效
            if self._file_path is None:
                self._file_path = path
            return False

    def save_file(self, path: str = None) -> bool:
        """保存文件"""
        save_path = path or self._file_path
        if not save_path:
            return False
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(self.toPlainText())
            self._file_path = save_path
            self._is_modified = False
            return True
        except Exception as e:
            return False

    def current_file(self) -> str:
        return self._file_path

    def is_modified(self) -> bool:
        return self._is_modified


class EditorTab(QWidget):
    """单个编辑器 Tab：文件路径 + 编辑器"""

    def __init__(self, file_path: str = None, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 文件路径栏
        self.path_bar = QFrame()
        self.path_bar.setFixedHeight(30)
        self.path_bar.setStyleSheet("background:#181825; border-bottom:1px solid #313244;")
        bar_layout = QHBoxLayout(self.path_bar)
        bar_layout.setContentsMargins(10, 0, 10, 0)

        self.path_label = QLabel()
        self.path_label.setStyleSheet("color:#6c7086; font-size:10px;")
        bar_layout.addWidget(self.path_label, 1)

        self.status_label = QLabel()
        self.status_label.setStyleSheet("color:#a6e3a1; font-size:10px;")
        bar_layout.addWidget(self.status_label)

        layout.addWidget(self.path_bar)

        # 编辑器
        self.editor = CodeEditor()
        layout.addWidget(self.editor, 1)

        if file_path:
            self.load(file_path)

    def load(self, path: str):
        self.editor.load_file(path)
        self.path_label.setText(path)
        self.status_label.setText("只读" if not os.access(path, os.W_OK) else "")

    def save(self):
        if self.editor.save_file():
            self.status_label.setText("已保存")
            return True
        return False

    def current_file(self) -> str:
        return self.editor.current_file()

    def is_modified(self) -> bool:
        return self.editor.is_modified()


class CodeEditorPanel(QWidget):
    """代码编辑器面板（带 Tab 支持）"""

    file_saved = Signal(str)  # 文件保存时发出

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 标题栏
        header = QFrame()
        header.setFixedHeight(34)
        header.setStyleSheet("background:#1e1e2e; border-bottom:1px solid #313244;")
        hlayout = QHBoxLayout(header)
        hlayout.setContentsMargins(10, 0, 10, 0)

        title = QLabel("📝 编辑器")
        title.setStyleSheet("color:#cdd6f4; font-size:12px; font-weight:bold;")
        hlayout.addWidget(title)
        hlayout.addStretch()

        self.save_btn = QPushButton("💾 保存")
        self.save_btn.setFixedHeight(26)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background:#313244; color:#cdd6f4;
                border:1px solid #45475a; border-radius:4px;
                padding:2px 12px; font-size:11px;
            }
            QPushButton:hover { background:#45475a; }
        """)
        self.save_btn.clicked.connect(self._save_current)
        hlayout.addWidget(self.save_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setStyleSheet("""
            QPushButton {
                background:transparent; color:#6c7086;
                border:none; font-size:14px;
            }
            QPushButton:hover { color:#f38ba8; }
        """)
        self.close_btn.clicked.connect(self._close_current)
        hlayout.addWidget(self.close_btn)

        layout.addWidget(header)

        # Tab 容器
        self.tab_widget = QTabWidget()
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.tabCloseRequested.connect(self._close_tab)
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane { border: none; background: transparent; }
            QTabBar::tab {
                background: #181825; color: #6c7086;
                border: none; padding: 4px 12px;
                font-size: 11px; min-width: 80px;
            }
            QTabBar::tab:selected {
                background: #1e1e2e; color: #cdd6f4;
                border-bottom: 2px solid #89b4fa;
            }
            QTabBar::tab:hover { color: #cdd6f4; }
        """)
        layout.addWidget(self.tab_widget, 1)

        # 空状态
        self.empty_label = QLabel("双击左侧文件浏览器中的文件\n或通过菜单打开")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet("color:#585b70; font-size:13px; padding:40px;")
        layout.addWidget(self.empty_label)

        # 信号
        self.tab_widget.currentChanged.connect(self._on_tab_changed)

    def _find_tab_by_path(self, path: str):
        """在所有 Tab 中查找已打开的同路径文件（归一化后比较），返回索引，找不到返回 -1"""
        norm = os.path.normpath(path)
        for i in range(self.tab_widget.count()):
            tab = self.tab_widget.widget(i)
            cur = tab.current_file()
            if cur and os.path.normpath(cur) == norm:
                return i
        return -1

    def preview_file(self, path: str):
        """预览文件：如果已打开则直接切换，否则创建/替换预览 Tab"""
        idx = self._find_tab_by_path(path)
        if idx >= 0:
            self.tab_widget.setCurrentIndex(idx)
            self.empty_label.setVisible(False)
            return
        # 没有打开 → 复用已有的 * 预览 Tab
        for i in range(self.tab_widget.count()):
            if self.tab_widget.tabText(i) == "* 预览":
                self.tab_widget.widget(i).load(path)
                self.tab_widget.setCurrentIndex(i)
                self.empty_label.setVisible(False)
                return
        # 也没有预览 Tab → 新建
        tab = EditorTab(path)
        idx = self.tab_widget.addTab(tab, "* 预览")
        self.tab_widget.setCurrentIndex(idx)
        self.empty_label.setVisible(False)

    def open_file(self, path: str):
        """打开文件到编辑器：
        - 已在普通 Tab → 切换过去
        - 只在 * 预览 Tab → 预览转正（改名）
        - 未打开 → 新建 Tab
        """
        norm = os.path.normpath(path)
        # 先找是否已在普通 Tab 中
        for i in range(self.tab_widget.count()):
            tab = self.tab_widget.widget(i)
            cur = tab.current_file()
            if cur and os.path.normpath(cur) == norm and self.tab_widget.tabText(i) != "* 预览":
                self.tab_widget.setCurrentIndex(i)
                self.empty_label.setVisible(False)
                return
        # 只在预览中？→ 转正（保留内容，改标题）
        for i in range(self.tab_widget.count()):
            tab = self.tab_widget.widget(i)
            cur = tab.current_file()
            if cur and os.path.normpath(cur) == norm and self.tab_widget.tabText(i) == "* 预览":
                self.tab_widget.setTabText(i, os.path.basename(path))
                self.tab_widget.setCurrentIndex(i)
                self.empty_label.setVisible(False)
                return
        # 全新打开
        tab = EditorTab(path)
        idx = self.tab_widget.addTab(tab, os.path.basename(path))
        self.tab_widget.setCurrentIndex(idx)
        self.empty_label.setVisible(False)

    def _save_current(self):
        tab = self.tab_widget.currentWidget()
        if tab and tab.save():
            self.file_saved.emit(tab.current_file())

    def _close_current(self):
        idx = self.tab_widget.currentIndex()
        if idx >= 0:
            self._close_tab(idx)

    def _close_tab(self, idx: int):
        tab = self.tab_widget.widget(idx)
        if tab and tab.is_modified():
            reply = QMessageBox.question(
                self, "未保存", f"{tab.current_file()} 已修改，是否保存？",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if reply == QMessageBox.Save:
                tab.save()
            elif reply == QMessageBox.Cancel:
                return
        self.tab_widget.removeTab(idx)
        if self.tab_widget.count() == 0:
            self.empty_label.setVisible(True)

    def _on_tab_changed(self, idx: int):
        pass
