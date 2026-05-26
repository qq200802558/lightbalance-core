"""拼音候选字栏 - 直接在输入框下方展示候选字，不弹出窗口"""

from PySide6.QtWidgets import (
    QHBoxLayout, QPushButton, QLabel, QFrame,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont


class PinyinCandidateBar(QFrame):
    candidate_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._candidates: list[tuple[str, str]] = []
        self._buttons: list[QPushButton] = []
        self._setup_ui()
        self.hide()

    def _setup_ui(self):
        self.setStyleSheet("""
            QFrame#pinyinBar {
                background-color: #1e1e2e;
                border: 1px solid #45475a;
                border-radius: 6px;
                padding: 4px 6px;
            }
        """)
        self.setObjectName("pinyinBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)

        self._label = QLabel("🔤 拼音: ")
        self._label.setStyleSheet("color: #89b4fa; font-size: 12px; font-weight: bold;")
        self._label.setFont(QFont("Microsoft YaHei", 10))
        layout.addWidget(self._label)

        self._candidates_layout = QHBoxLayout()
        self._candidates_layout.setSpacing(4)
        layout.addLayout(self._candidates_layout, 1)

        layout.addStretch()

        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(20, 20)
        self._close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #6c7086;
                border: none;
                font-size: 12px;
            }
            QPushButton:hover {
                color: #f38ba8;
            }
        """)
        self._close_btn.clicked.connect(self.hide)
        layout.addWidget(self._close_btn)

    def set_candidates(self, candidates: list[tuple[str, str]]):
        self._candidates = candidates
        self._rebuild_buttons()

    def set_pinyin_text(self, pinyin: str):
        if pinyin:
            self._label.setText(f"🔤 {pinyin}:")
            self._label.setStyleSheet("color: #a6e3a1; font-size: 12px; font-weight: bold;")

    def _rebuild_buttons(self):
        for btn in self._buttons:
            self._candidates_layout.removeWidget(btn)
            btn.deleteLater()
        self._buttons.clear()

        for i, (char, pinyin) in enumerate(self._candidates):
            btn = QPushButton(f"{i+1}.{char}")
            btn.setFixedHeight(28)
            btn.setMinimumWidth(44)
            btn.setFont(QFont("Microsoft YaHei", 11))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #313244;
                    color: #cdd6f4;
                    border: 1px solid #45475a;
                    border-radius: 4px;
                    padding: 2px 8px;
                    font-size: 13px;
                }
                QPushButton:hover {
                    background-color: #45475a;
                    border-color: #89b4fa;
                }
                QPushButton:pressed {
                    background-color: #89b4fa;
                    color: #1e1e2e;
                }
            """)
            idx = i
            btn.clicked.connect(lambda checked, index=idx: self._on_candidate_clicked(index))
            self._candidates_layout.addWidget(btn)
            self._buttons.append(btn)

        if self._candidates:
            self.show()
        else:
            self.hide()

    def _on_candidate_clicked(self, index: int):
        if 0 <= index < len(self._candidates):
            char, pinyin = self._candidates[index]
            self.candidate_selected.emit(char)

    def clear(self):
        self._candidates = []
        self._rebuild_buttons()
        self._label.setText("🔤 拼音: ")
        self._label.setStyleSheet("color: #89b4fa; font-size: 12px; font-weight: bold;")
        self.hide()
