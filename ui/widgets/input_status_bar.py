"""输入框下方常驻状态栏

三种模式自动切换：
1. 空闲模式 — 显示"就绪" + 拼音开关
2. 拼音模式 — 显示拼音候选字按钮
3. 流水线模式 — 显示输入层→归档层运行状态
"""

from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
    QCheckBox, QWidget,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QPainter, QColor, QPen, QBrush


class InputStatusBar(QFrame):
    """常驻状态栏"""

    MODE_IDLE = 0
    MODE_PINYIN = 1
    MODE_FLOW = 2

    candidate_selected = Signal(str)
    pinyin_toggled = Signal(bool)
    fuzzy_toggled = Signal(bool)
    prev_page_requested = Signal()
    next_page_requested = Signal()

    LAYER_NAMES = ["输入层", "中枢层", "执行层", "输出层", "归档层"]
    LAYER_COLORS = ["#42a5f5", "#ab47bc", "#ff7043", "#66bb6a", "#ef5350"]
    LAYER_ICONS = ["📥", "🧠", "⚡", "💬", "📦"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = self.MODE_IDLE
        self._candidates: list[str] = []
        self._pinyin_buffer = ""
        self._buttons: list[QPushButton] = []
        self._nav_prev: QPushButton = None
        self._nav_label: QLabel = None
        self._nav_next: QPushButton = None
        self._flow_step = -1
        self._flow_status = ""
        self._setup_ui()
        self.setFixedHeight(40)

    def _setup_ui(self):
        self.setObjectName("inputStatusBar")
        self.setStyleSheet("""
            QFrame#inputStatusBar {
                background-color: #f8f9fa;
                border: 1px solid #e0e0e0;
                border-radius: 6px;
            }
        """)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 4, 10, 4)
        self._layout.setSpacing(6)

        self._label = QLabel("⏳ 就绪")
        self._label.setStyleSheet("color: #888; font-size: 14px;")
        self._label.setFont(QFont("Microsoft YaHei", 9))
        self._layout.addWidget(self._label)

        self._candidates_container = QHBoxLayout()
        self._candidates_container.setSpacing(4)
        self._layout.addLayout(self._candidates_container, 1)

        self._flow_container = QWidget()
        self._flow_layout = QHBoxLayout(self._flow_container)
        self._flow_layout.setContentsMargins(0, 0, 0, 0)
        self._flow_layout.setSpacing(2)
        self._flow_container.hide()
        self._layout.addWidget(self._flow_container, 1)

        self._layout.addStretch()

        self._pinyin_checkbox = QCheckBox("内置拼音")
        self._pinyin_checkbox.setChecked(False)
        self._pinyin_checkbox.setToolTip("启用内置拼音输入法")
        self._pinyin_checkbox.setStyleSheet("""
            QCheckBox { color: #888; font-size: 14px; spacing: 4px; }
            QCheckBox::indicator { width: 16px; height: 16px; }
            QCheckBox:checked { color: #03a9f4; font-weight: bold; }
        """)
        self._pinyin_checkbox.toggled.connect(self.pinyin_toggled.emit)
        self._layout.addWidget(self._pinyin_checkbox)

        self._fuzzy_checkbox = QCheckBox("🌊 模糊音")
        self._fuzzy_checkbox.setChecked(True)
        self._fuzzy_checkbox.setToolTip("模糊音：zh=z, ch=c, sh=s, ang=an, eng=en, ing=in")
        self._fuzzy_checkbox.setStyleSheet("""
            QCheckBox { color: #888; font-size: 14px; spacing: 4px; }
            QCheckBox::indicator { width: 16px; height: 16px; }
            QCheckBox:checked { color: #03a9f4; font-weight: bold; }
        """)
        self._fuzzy_checkbox.toggled.connect(self.fuzzy_toggled.emit)
        self._layout.addWidget(self._fuzzy_checkbox)

    # ── 公共接口 ──

    def set_idle(self):
        self._mode = self.MODE_IDLE
        self._clear_candidates()
        self._flow_container.hide()
        self._label.setText("⏳ 就绪")
        self._label.setStyleSheet("color: #888; font-size: 12px;")
        self._show_pinyin_checkbox(True)

    def show_pinyin_candidates(self, candidates: list[tuple[str, str]], pinyin_buffer: str):
        self._mode = self.MODE_PINYIN
        self._pinyin_buffer = pinyin_buffer
        self._flow_container.hide()
        self._label.setText(f"🔤 {pinyin_buffer}:")
        self._label.setStyleSheet("color: #03a9f4; font-size: 12px; font-weight: bold;")
        self._rebuild_candidate_buttons(candidates)
        self._show_pinyin_checkbox(False)

    def start_flow(self, status: str):
        self._mode = self.MODE_FLOW
        self._flow_step = 0
        self._flow_status = status
        self._clear_candidates()
        self._label.setText("🔄 处理中...")
        self._label.setStyleSheet("color: #ff7043; font-size: 12px; font-weight: bold;")
        self._flow_container.show()
        self._show_pinyin_checkbox(False)
        self._update_flow_display()

    def set_flow_step(self, step: int, status: str = ""):
        if step > self._flow_step:
            self._flow_step = step
        if status:
            self._flow_status = status
        self._label.setText(f"{self.LAYER_ICONS[self._flow_step]} {self.LAYER_NAMES[self._flow_step]} · {self._flow_status}")
        self._update_flow_display()

    def complete_flow(self):
        self._flow_step = 4
        self._label.setText("✅ 闭环完成")
        self._label.setStyleSheet("color: #66bb6a; font-size: 12px; font-weight: bold;")
        self._update_flow_display()
        from PySide6.QtCore import QTimer
        QTimer.singleShot(3000, self.set_idle)

    def clear(self):
        self.set_idle()

    def get_pinyin_checkbox(self) -> QCheckBox:
        return self._pinyin_checkbox

    def get_fuzzy_checkbox(self) -> QCheckBox:
        return self._fuzzy_checkbox

    # ── 内部方法 ──

    def _show_pinyin_checkbox(self, visible: bool):
        self._pinyin_checkbox.setVisible(visible)
        self._fuzzy_checkbox.setVisible(visible)

    def _rebuild_candidate_buttons(self, candidates: list[tuple[str, str]]):
        for btn in self._buttons:
            self._candidates_container.removeWidget(btn)
            btn.deleteLater()
        self._buttons.clear()

        for i, (char, pinyin) in enumerate(candidates):
            btn = QPushButton(f"{i+1}.{char}")
            btn.setFixedHeight(30)
            btn.setFont(QFont("Microsoft YaHei", 10))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #e8f0fe;
                    color: #1565c0;
                    border: 1px solid #bbdefb;
                    border-radius: 4px;
                    padding: 2px 8px;
                    font-size: 14px;
                }
                QPushButton:hover {
                    background-color: #bbdefb;
                    border-color: #42a5f5;
                }
                QPushButton:pressed {
                    background-color: #42a5f5;
                    color: white;
                }
            """)
            idx = i
            btn.clicked.connect(lambda checked, index=idx: self._on_candidate_clicked(index))
            self._candidates_container.addWidget(btn)
            self._buttons.append(btn)
        # 翻页按钮始终在候选按钮之后重建
        self._rebuild_nav_in_layout()

    def _rebuild_nav_in_layout(self):
        """把翻页按钮放到候选按钮后面"""
        self._create_nav_widgets()
        for w in (self._nav_prev, self._nav_label, self._nav_next):
            if self._candidates_container.indexOf(w) >= 0:
                self._candidates_container.removeWidget(w)
        self._candidates_container.addWidget(self._nav_prev)
        self._candidates_container.addWidget(self._nav_label)
        self._candidates_container.addWidget(self._nav_next)
        self._nav_prev.show()
        self._nav_label.show()
        self._nav_next.show()

    def _create_nav_widgets(self):
        if self._nav_prev is not None:
            return

        self._nav_prev = QPushButton("◀")
        self._nav_prev.setFixedSize(28, 28)
        self._nav_prev.setFont(QFont("Microsoft YaHei", 10))
        self._nav_prev.setCursor(Qt.PointingHandCursor)
        self._nav_prev.setStyleSheet("""
            QPushButton {
                background-color: #e8f0fe;
                color: #1565c0;
                border: 1px solid #bbdefb;
                border-radius: 4px;
                padding: 0px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #bbdefb;
                border-color: #42a5f5;
            }
            QPushButton:disabled {
                background-color: #f0f0f0;
                color: #ccc;
                border-color: #e0e0e0;
            }
        """)
        self._nav_prev.clicked.connect(self.prev_page_requested.emit)

        self._nav_label = QLabel("1/1")
        self._nav_label.setStyleSheet("color: #888; font-size: 12px;")
        self._nav_label.setFont(QFont("Microsoft YaHei", 9))
        self._nav_label.setAlignment(Qt.AlignCenter)
        self._nav_label.setFixedWidth(32)

        self._nav_next = QPushButton("▶")
        self._nav_next.setFixedSize(28, 28)
        self._nav_next.setFont(QFont("Microsoft YaHei", 10))
        self._nav_next.setCursor(Qt.PointingHandCursor)
        self._nav_next.setStyleSheet("""
            QPushButton {
                background-color: #e8f0fe;
                color: #1565c0;
                border: 1px solid #bbdefb;
                border-radius: 4px;
                padding: 0px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #bbdefb;
                border-color: #42a5f5;
            }
            QPushButton:disabled {
                background-color: #f0f0f0;
                color: #ccc;
                border-color: #e0e0e0;
            }
        """)
        self._nav_next.clicked.connect(self.next_page_requested.emit)

    def set_page_info(self, current: int, total: int):
        self._create_nav_widgets()
        self._nav_label.setText(f"{current}/{total}")
        self._nav_prev.setEnabled(current > 1)
        self._nav_next.setEnabled(current < total)
        if total <= 1:
            self._nav_prev.hide()
            self._nav_label.hide()
            self._nav_next.hide()
        else:
            self._nav_prev.show()
            self._nav_label.show()
            self._nav_next.show()

    def _clear_candidates(self):
        for btn in self._buttons:
            self._candidates_container.removeWidget(btn)
            btn.deleteLater()
        self._buttons.clear()
        # 翻页按钮也一并隐藏（_rebuild_nav_in_layout 会重新放回）
        for w in (self._nav_prev, self._nav_label, self._nav_next):
            if w is not None and self._candidates_container.indexOf(w) >= 0:
                self._candidates_container.removeWidget(w)
                w.hide()

    def _on_candidate_clicked(self, index: int):
        if 0 <= index < len(self._buttons):
            self.candidate_selected.emit(str(index))

    def _update_flow_display(self):
        from PySide6.QtWidgets import QLabel
        for i in reversed(range(self._flow_layout.count())):
            w = self._flow_layout.itemAt(i).widget()
            if w:
                self._flow_layout.removeWidget(w)
                w.deleteLater()

        for i in range(5):
            dot = QLabel()
            dot.setFixedSize(16, 16)
            dot.setAlignment(Qt.AlignCenter)
            if i <= self._flow_step:
                dot.setStyleSheet(f"""
                    background-color: {self.LAYER_COLORS[i]};
                    border-radius: 8px;
                    font-size: 8px;
                    color: white;
                """)
                dot.setText(self.LAYER_ICONS[i])
            else:
                dot.setStyleSheet("""
                    background-color: #e0e0e0;
                    border-radius: 8px;
                    font-size: 8px;
                    color: #999;
                """)
                dot.setText("○")
            self._flow_layout.addWidget(dot)

            if i < 4:
                arrow = QLabel("→")
                arrow.setStyleSheet("color: #ccc; font-size: 10px;")
                self._flow_layout.addWidget(arrow)
