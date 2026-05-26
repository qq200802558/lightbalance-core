"""Toast 提示工具 — 自动消失的非模态通知"""

from PySide6.QtWidgets import QLabel
from PySide6.QtCore import Qt, QTimer


def show_toast(parent_widget, message: str, duration_ms: int = 2500):
    """在父组件居中显示一段自动消失的提示文本"""
    toast = QLabel(message, parent_widget)
    toast.setAlignment(Qt.AlignCenter)
    toast.setWordWrap(True)
    toast.setStyleSheet("""
        QLabel {
            background: rgba(30, 30, 30, 200);
            color: #e4e4e4;
            border-radius: 8px;
            padding: 12px 20px;
            font-size: 13px;
            border: 1px solid rgba(255, 255, 255, 0.08);
        }
    """)
    toast.adjustSize()
    pw, ph = parent_widget.width(), parent_widget.height()
    tw = min(toast.width() + 40, pw - 40)
    th = min(toast.height() + 20, ph - 40)
    toast.setFixedSize(tw, th)
    toast.move((pw - tw) // 2, (ph - th) // 2 - 60)
    toast.show()
    toast.raise_()
    QTimer.singleShot(duration_ms, toast.deleteLater)
