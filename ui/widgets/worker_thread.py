"""后台工作线程 — 分离 LLM 流式响应处理"""

from PySide6.QtCore import QThread, Signal


class WorkerThread(QThread):
    """后台工作线程：在独立线程中调用 agent.chat_stream，发射流式文本"""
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
