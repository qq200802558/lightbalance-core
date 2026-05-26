"""圆形图标生成 — 供守护程序托盘使用"""

COLORS = {
    "running":   "#a6e3a1",
    "switching": "#f9e2af",
    "warning":   "#fab387",
    "error":     "#f38ba8",
    "stopped":   "#6c7086",
}


def create_circle_pixmap(color: str, size: int = 64):
    """创建圆形 QPixmap

    需要 PySide6。如果不可用，返回 None。
    """
    try:
        from PySide6.QtGui import QPixmap, QPainter, QColor
        from PySide6.QtCore import Qt

        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(4, 4, size - 8, size - 8)
        painter.end()
        return pixmap
    except ImportError:
        return None
