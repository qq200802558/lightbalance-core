"""无系统输入法的 QTextEdit - 彻底阻止 Windows IME 弹出"""

from PySide6.QtWidgets import QTextEdit


class NoIMETextEdit(QTextEdit):
    """彻底禁用系统输入法（IME）的文本编辑框

    在 Windows 上，WA_InputMethodEnabled=False 不足以阻止系统输入法弹出。
    必须重写 inputMethodEvent 和 inputMethodQuery 才能从 Qt 层面彻底屏蔽 IME。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ime_blocked = False

    def set_ime_blocked(self, blocked: bool):
        self._ime_blocked = blocked

    def inputMethodEvent(self, event):
        if self._ime_blocked:
            event.ignore()
        else:
            super().inputMethodEvent(event)

    def inputMethodQuery(self, query):
        if self._ime_blocked:
            return None
        return super().inputMethodQuery(query)
