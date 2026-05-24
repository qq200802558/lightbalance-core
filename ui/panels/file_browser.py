"""Plaw - 文件浏览器面板（左侧文件树）"""

import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTreeView, QLabel, QPushButton,
    QHBoxLayout, QLineEdit, QMenu, QFileSystemModel, QHeaderView,
)
from PySide6.QtCore import Qt, Signal, QModelIndex, QDir
from PySide6.QtGui import QFont, QAction


class FileBrowserPanel(QWidget):
    """左侧文件浏览器面板"""

    file_selected = Signal(str)  # 双击文件 → 打开编辑
    file_previewed = Signal(str)  # 单击文件 → 快速预览

    def __init__(self, root_path: str = None, parent=None):
        super().__init__(parent)
        self._root_path = root_path or os.path.expanduser(".")
        self._setup_ui()
        self.set_root_path(self._root_path)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 标题栏
        header = QWidget()
        header.setFixedHeight(36)
        header.setStyleSheet("background:#1e1e2e; border-bottom:1px solid #313244;")
        hlayout = QHBoxLayout(header)
        hlayout.setContentsMargins(10, 0, 10, 0)

        title = QLabel("📁 文件")
        title.setStyleSheet("color:#cdd6f4; font-size:12px; font-weight:bold;")
        hlayout.addWidget(title)
        hlayout.addStretch()

        self.refresh_btn = QPushButton("🔄")
        self.refresh_btn.setFixedSize(24, 24)
        self.refresh_btn.setToolTip("刷新")
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background:transparent; color:#6c7086;
                border:none; font-size:14px;
            }
            QPushButton:hover { color:#cdd6f4; }
        """)
        self.refresh_btn.clicked.connect(self._refresh)
        hlayout.addWidget(self.refresh_btn)

        layout.addWidget(header)

        # 搜索框
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("🔍 搜索文件…")
        self.search_box.setStyleSheet("""
            QLineEdit {
                background:#313244; color:#cdd6f4;
                border:none; border-bottom:1px solid #313244;
                padding:6px 10px; font-size:11px;
            }
            QLineEdit:focus { border-bottom:1px solid #89b4fa; }
        """)
        self.search_box.textChanged.connect(self._filter_changed)
        layout.addWidget(self.search_box)

        # 文件树
        self.tree = QTreeView()
        self.tree.setHeaderHidden(True)
        self.tree.setAnimated(True)
        self.tree.setIndentation(16)
        self.tree.setEditTriggers(QTreeView.NoEditTriggers)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        self.tree.clicked.connect(self._on_click)
        self.tree.doubleClicked.connect(self._on_double_click)
        self.tree.setStyleSheet("""
            QTreeView {
                background-color: #181825;
                color: #cdd6f4;
                border: none;
                font-size: 12px;
                padding: 4px;
            }
            QTreeView::item {
                padding: 4px 6px;
                border-radius: 4px;
            }
            QTreeView::item:hover {
                background: #313244;
            }
            QTreeView::item:selected {
                background: #45475a;
                color: #cdd6f4;
            }
            QTreeView::branch:has-children:!has-siblings:closed,
            QTreeView::branch:closed:has-children:has-siblings {
                border-image: none;
            }
            QTreeView::branch:open:has-children:!has-siblings,
            QTreeView::branch:open:has-children:has-siblings {
                border-image: none;
            }
            QScrollBar:vertical {
                background: #181825;
                width: 6px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #45475a;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover { background: #585b70; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
        layout.addWidget(self.tree, 1)

        # 底部路径栏
        self.path_label = QLabel()
        self.path_label.setStyleSheet("""
            color:#6c7086; font-size:10px;
            padding:4px 10px; background:#1e1e2e;
            border-top:1px solid #313244;
        """)
        self.path_label.setText(self._root_path)
        layout.addWidget(self.path_label)

        # 文件系统模型
        self.model = QFileSystemModel()
        self.model.setRootPath(self._root_path)
        self.model.setFilter(
            QDir.Filter.Dirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot
        )
        self.tree.setModel(self.model)
        # 只显示文件名，隐藏大小/类型/日期列
        for col in range(1, 4):
            self.tree.setColumnHidden(col, True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)

    def set_root_path(self, path: str):
        """设置文件树的根目录"""
        self._root_path = path
        if os.path.isdir(path):
            self.model.setRootPath(path)
            self.tree.setRootIndex(self.model.index(path))
            self.path_label.setText(path)

    def get_root_path(self) -> str:
        return self._root_path

    def _on_click(self, index: QModelIndex):
        """单击：目录展开/收起，文件预览"""
        path = self.model.filePath(index)
        if os.path.isdir(path):
            # 展开/收起目录
            if self.tree.isExpanded(index):
                self.tree.collapse(index)
            else:
                self.tree.expand(index)
        elif os.path.isfile(path):
            self.file_previewed.emit(path)

    def _on_double_click(self, index: QModelIndex):
        """双击文件：在编辑器中打开新 Tab"""
        path = self.model.filePath(index)
        if os.path.isfile(path):
            self.file_selected.emit(path)

    def _show_context_menu(self, pos):
        """右键菜单"""
        index = self.tree.indexAt(pos)
        if not index.isValid():
            return
        path = self.model.filePath(index)
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background:#1e1e2e; color:#cdd6f4;
                border:1px solid #313244; border-radius:6px;
                padding:4px;
            }
            QMenu::item {
                padding:6px 20px; border-radius:4px;
            }
            QMenu::item:hover { background:#313244; }
            QMenu::separator {
                height:1px; background:#313244;
                margin:4px 8px;
            }
        """)

        if os.path.isfile(path):
            open_action = QAction("📄 打开", self)
            open_action.triggered.connect(lambda: self.file_selected.emit(path))
            menu.addAction(open_action)

            copy_path = QAction("📋 复制路径", self)
            copy_path.triggered.connect(lambda: self._copy_path(path))
            menu.addAction(copy_path)

        elif os.path.isdir(path):
            set_root = QAction("📂 设为根目录", self)
            set_root.triggered.connect(lambda: self.set_root_path(path))
            menu.addAction(set_root)

        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _copy_path(self, path: str):
        from PySide6.QtGui import QClipboard
        QApplication.clipboard().setText(path)

    def _refresh(self):
        self.model.setRootPath(self._root_path)
        self.tree.setRootIndex(self.model.index(self._root_path))

    def _filter_changed(self, text: str):
        """搜索过滤（仅隐藏不匹配项）"""
        # 简单实现：遍历并隐藏不匹配项
        # QFileSystemModel 不支持过滤，这里用 nameFilters
        if not text.strip():
            self.model.setNameFilters([])
            self.model.setNameFilterDisables(False)
        else:
            self.model.setNameFilters([f"*{text}*"])
            self.model.setNameFilterDisables(False)
