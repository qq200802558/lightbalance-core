"""轻衡系统 - 桌面聊天界面（增强版）
包含实时数据流转可视化、配置面板和优化的对话排版
支持灵活的面板布局：可横向/纵向切换的停靠区域
"""

import sys
import os

# 修复 Qt DPI 问题 - 必须在导入 PySide6 之前设置
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
os.environ['QT_SCALE_FACTOR'] = '1'
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'

import json
import re
from datetime import datetime
import mistune
import traceback as tb_mod

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QTextEdit, QLineEdit, QPushButton, QLabel, QMessageBox,
    QSplitter, QFrame, QComboBox, QSpinBox,
    QCheckBox, QDialog, QGroupBox, QSlider,
    QProgressBar, QStatusBar, QToolButton, QToolBar, 
    QTabWidget, QTreeWidget, QTreeWidgetItem, QColorDialog,
    QSizePolicy, QListWidget, QListWidgetItem, QScrollArea,
    QDockWidget, QGridLayout
)
from PySide6.QtCore import Qt, QThread, Signal, Slot, QSettings, QTimer, QPointF, QRectF, QEvent
from PySide6.QtGui import (QIcon, QTextCursor, QColor, QAction, QTextBlockFormat,
                           QPainter, QPen, QBrush, QLinearGradient, QRadialGradient,
                           QFont, QGuiApplication, QTextDocument, QClipboard)

# 添加路径
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

# 安装全局异常钩子
try:
    from guardian.error_channel import EC
    from guardian.error_dialog import setup_excepthook
    setup_excepthook("chat_window")
    
    # 重定向标准输出到错误通道
    class _StdoutRedirector:
        def write(self, text):
            if text.strip():
                EC.emit_info("chat_window", text.strip())
        def flush(self):
            pass
    
    class _StderrRedirector:
        def write(self, text):
            if text.strip():
                EC.emit_warning("chat_window", text.strip())
        def flush(self):
            pass
    
    sys.stdout = _StdoutRedirector()
    sys.stderr = _StderrRedirector()
    _USE_GUARDIAN_EC = True
except ImportError:
    # 如果 guardian 模块不可用，使用本地日志
    from ui.local_logger import get_logger, log_error, log_info, log_warning
    _logger = get_logger("chat_window")
    _USE_GUARDIAN_EC = False
    
    # 重定向标准输出到本地日志
    class _StdoutRedirector:
        def write(self, text):
            if text.strip():
                log_info(text.strip())
        def flush(self):
            pass
    
    class _StderrRedirector:
        def write(self, text):
            if text.strip():
                log_warning(text.strip())
        def flush(self):
            pass
    
    sys.stdout = _StdoutRedirector()
    sys.stderr = _StderrRedirector()

from core.five_elements import FiveElementsAgent
from config import load_config
from ui.panels.system_status_panel import SystemStatusPanel as LocalSystemStatusPanel
from core.base_tools.time_sync import TimeSyncManager
from core.pinyin.engine import PinyinEngine
from ui.widgets.input_status_bar import InputStatusBar
from ui.widgets.no_ime_edit import NoIMETextEdit
from ui.panels.file_browser import FileBrowserPanel
from ui.panels.code_editor import CodeEditorPanel
from ui.panels.output_panel import OutputPanel

from ui.widgets.toast import show_toast
from ui.utils import is_text_file

CONVERSATIONS_DIR = os.path.join(ROOT_DIR, "conversations")
AUTO_SAVE_FILE = os.path.join(CONVERSATIONS_DIR, "auto_save.json")

KATEX_DIR = os.path.join(ROOT_DIR, "assets", "katex")
KATEX_CSS = f"file:///{KATEX_DIR.replace(chr(92), '/')}/katex.min.css"
KATEX_JS = f"file:///{KATEX_DIR.replace(chr(92), '/')}/katex.min.js"

LATEX_TO_UNICODE = {
    r"\sum": "∑", r"\int": "∫", r"\infty": "∞",
    r"\to": "→", r"\rightarrow": "→", r"\leftarrow": "←",
    r"\Rightarrow": "⇒", r"\Leftarrow": "⇐",
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\pi": "π", r"\theta": "θ", r"\lambda": "λ", r"\mu": "μ",
    r"\sigma": "σ", r"\phi": "φ", r"\omega": "ω",
    r"\leq": "≤", r"\geq": "≥", r"\neq": "≠", r"\approx": "≈",
    r"\times": "×", r"\div": "÷", r"\pm": "±", r"\mp": "∓",
    r"\cdot": "·", r"\sqrt": "√", r"\partial": "∂",
    r"\nabla": "∇", r"\forall": "∀", r"\exists": "∃",
    r"\in": "∈", r"\notin": "∉", r"\subset": "⊂", r"\supset": "⊃",
    r"\cup": "∪", r"\cap": "∩", r"\emptyset": "∅",
}

BLOCK_MATH_PATTERN = re.compile(r'\$\$(.+?)\$\$', re.DOTALL)
INLINE_MATH_PATTERN = re.compile(r'\$(.+?)\$', re.DOTALL)


def latex_to_unicode(formula: str) -> str:
    """将 LaTeX 公式转换为 Unicode 符号"""
    result = formula
    for latex, unicode_char in LATEX_TO_UNICODE.items():
        result = result.replace(latex, unicode_char)
    result = result.replace("{", "").replace("}", "")
    result = result.replace("\\", "")
    return result


def render_content(content: str) -> str:
    """渲染 Markdown + LaTeX 内容"""
    if not content:
        return ""

    def replace_block_math(match):
        formula = match.group(1)
        return f'<div class="math-block" style="text-align:center; margin:8px 0;">{latex_to_unicode(formula)}</div>'

    def replace_inline_math(match):
        formula = match.group(1)
        return f'<span class="math-inline">{latex_to_unicode(formula)}</span>'

    processed = BLOCK_MATH_PATTERN.sub(replace_block_math, content)
    processed = INLINE_MATH_PATTERN.sub(replace_inline_math, processed)

    from mistune import Markdown, HTMLRenderer
    from mistune.plugins.table import table
    md = Markdown(renderer=HTMLRenderer(escape=False))
    md.use(table)
    html = md(processed)

    html = html.replace('<code>', '<code style="background:#f5f5f5; padding:2px 6px; border-radius:4px; font-family:Consolas, monospace;">')
    html = html.replace('<pre>', '<pre style="background:#f5f5f5; padding:12px; border-radius:8px; overflow-x:auto;">')
    html = html.replace('<blockquote>', '<blockquote style="border-left:4px solid #9c27b0; margin:8px 0; padding-left:16px; color:#666;">')
    html = html.replace('<table>', '<table style="border-collapse:collapse; margin:8px 0; border:1px solid #ddd; width:100%;">')
    html = html.replace('<th>', '<th style="border:1px solid #ddd; padding:8px; text-align:left; background:#f5f5f5;">')
    html = html.replace('<td>', '<td style="border:1px solid #ddd; padding:8px;">')

    return html


class MainChatPanel(QWidget):
    """主聊天面板 - 包含聊天历史和输入区域，作为可停靠面板"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._chat_history = None
        self._input_edit = None
        self.send_btn = None
        self.stop_btn = None
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        chat_splitter = QSplitter(Qt.Vertical)
        chat_splitter.setStyleSheet("QSplitter::handle { background-color: #e0e0e0; }")
        
        self._chat_history = ChatTextEdit()
        self._chat_history.setReadOnly(True)
        chat_splitter.addWidget(self._chat_history)

        # 输入区域容器（外层：输入框 + 拼音候选栏）
        input_container = QFrame()
        input_container.setStyleSheet("QFrame#inputContainer { border: none; background: transparent; }")
        input_container.setObjectName("inputContainer")
        input_outer_layout = QVBoxLayout(input_container)
        input_outer_layout.setContentsMargins(0, 0, 0, 0)
        input_outer_layout.setSpacing(4)

        input_frame = QFrame()
        input_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        input_layout = QHBoxLayout(input_frame)
        input_layout.setContentsMargins(8, 8, 8, 8)

        self._input_edit = NoIMETextEdit()
        self._input_edit.setPlaceholderText("输入消息...（Ctrl+Enter 发送 · 直接打拼音选字）")
        self._input_edit.setMinimumHeight(36)
        self._input_edit.setMaximumHeight(200)
        self._input_edit.setMinimumWidth(200)
        self._input_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._input_edit.setLineWrapMode(QTextEdit.WidgetWidth)
        self._input_edit.setAcceptRichText(False)
        self._input_edit.setStyleSheet("""
            QTextEdit {
                border: 1px solid #e0e0e0;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 14px;
                background-color: #fafafa;
            }
            QTextEdit:focus {
                border-color: #03a9f4;
                background-color: white;
            }
        """)
        input_layout.addWidget(self._input_edit)

        # 右侧：发送按钮 + 停止按钮
        right_layout = QVBoxLayout()
        right_layout.setSpacing(4)

        self.send_btn = QPushButton("发送")
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #03a9f4;
                color: white;
                border: none;
                padding: 10px 24px;
                border-radius: 6px;
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #0288d1;
            }
            QPushButton:pressed {
                background-color: #0277bd;
            }
        """)
        right_layout.addWidget(self.send_btn)

        self.stop_btn = QPushButton("停止")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #ef5350;
                color: white;
                border: none;
                padding: 10px 24px;
                border-radius: 6px;
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #e53935;
            }
            QPushButton:pressed {
                background-color: #c62828;
            }
            QPushButton:disabled {
                background-color: #e0e0e0;
                color: #9e9e9e;
            }
        """)
        right_layout.addWidget(self.stop_btn)

        right_layout.addStretch()
        input_layout.addLayout(right_layout)

        input_outer_layout.addWidget(input_frame)

        chat_splitter.addWidget(input_container)
        chat_splitter.setStretchFactor(0, 1)
        chat_splitter.setStretchFactor(1, 0)

        layout.addWidget(chat_splitter)

    def get_chat_history(self):
        return self._chat_history
    
    def get_input_edit(self):
        return self._input_edit


class ChatWorker(QThread):
    """聊天工作线程"""
    message_received = Signal(dict)
    content_ready = Signal(str)
    prompt_built = Signal(list)
    status_update = Signal(dict)
    error_occurred = Signal(str)

    def __init__(self, agent):
        super().__init__()
        self._agent = agent
        self._running = False
        self._current_input = ""

    def set_input(self, text):
        self._current_input = text

    def run(self):
        self._running = True
        while self._running:
            if self._current_input:
                try:
                    status = self._agent.get_status()
                    self.status_update.emit(status)
                    
                    # 内容就绪时立即发射信号，不等归档完成
                    result = self._agent.chat(
                        self._current_input,
                        on_content_ready=lambda text: self.content_ready.emit(text),
                        on_prompt_built=lambda msgs: self.prompt_built.emit(msgs)
                    )
                    self.message_received.emit(result)
                    
                    status = self._agent.get_status()
                    self.status_update.emit(status)
                    
                except Exception as e:
                    self.error_occurred.emit(str(e))
                finally:
                    self._current_input = ""
            
            self.msleep(100)

    def stop(self):
        self._running = False


class LLMHealthCheckWorker(QThread):
    """LLM 连通性检测工作线程"""
    result_ready = Signal(bool, str)

    def __init__(self, agent):
        super().__init__()
        self._agent = agent

    def run(self):
        try:
            if not self._agent:
                self.result_ready.emit(False, "Agent 未初始化")
                return
            coordinator = getattr(self._agent, '_coordinator', None)
            if not coordinator:
                self.result_ready.emit(False, "协调器未初始化")
                return
            router = getattr(coordinator, '_llm_router', None)
            if not router:
                self.result_ready.emit(False, "LLM 路由器未初始化")
                return

            # 用极少 token 做一次真实连通测试
            test_msg = [{"role": "user", "content": "回复一个数字：1"}]
            result = router.chat(test_msg)

            if isinstance(result, dict):
                if "error" in result:
                    self.result_ready.emit(False, result.get("message", "连接失败"))
                    return
                choices = result.get("choices", [])
                if choices:
                    self.result_ready.emit(True, "LLM 连接正常")
                    return

            self.result_ready.emit(True, "LLM 连接正常")
        except ImportError as e:
            self.result_ready.emit(False, f"依赖缺失: {e}")
        except Exception as e:
            msg = str(e)
            if "401" in msg or "Unauthorized" in msg:
                self.result_ready.emit(False, "API Key 无效或未授权")
            elif "timeout" in msg.lower() or "timed out" in msg.lower():
                self.result_ready.emit(False, "连接超时，请检查网络")
            elif "connection" in msg.lower() or "Connection" in msg:
                self.result_ready.emit(False, "地址不可达，请检查网络或 API 地址")
            else:
                self.result_ready.emit(False, msg[:120])


class FlowPipelineWidget(QWidget):
    """实时数据流管道可视化——动画粒子在五层间流动"""

    LAYER_NAMES = ["输入层", "中枢层", "执行层", "输出层", "归档层"]
    LAYER_COLORS = ["#42a5f5", "#ab47bc", "#ff7043", "#66bb6a", "#ef5350"]
    LAYER_ICONS = ["📥", "🧠", "⚡", "💬", "📦"]

    STATE_IDLE = 0
    STATE_FLOWING = 1
    STATE_COMPLETE = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(130)

        self._state = self.STATE_IDLE
        self._active_step = -1
        self._completed_steps = set()
        self._anim_progress = 0.0
        self._descriptions = [""] * 5
        self._data_previews = [""] * 5
        self._overall_status = "⏳ 等待输入..."
        self._progress_pct = 0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.setInterval(30)

        self._stage_timer = QTimer(self)
        self._stage_timer.timeout.connect(self._advance_stage)
        self._stage_timer.setInterval(600)

        self._flow_start_time = 0

    def start_flow(self, user_text: str):
        """开始数据流——输入层立即亮起，后续逐层推进"""
        self._state = self.STATE_FLOWING
        self._active_step = 0
        self._completed_steps = set()
        self._anim_progress = 0.0
        self._descriptions = ["接收用户输入", "", "", "", ""]
        preview = user_text[:45] + "..." if len(user_text) > 45 else user_text
        self._data_previews = [preview, "", "", "", ""]
        self._overall_status = "📥 输入层 · 感知用户输入"
        self._progress_pct = 5
        self._flow_start_time = 0
        self._timer.start()
        self._stage_timer.start()
        self.update()

    def set_stage(self, index: int, description: str, data_preview: str = ""):
        """手动设置某一层的状态（从外部接收真实数据）"""
        if 0 <= index < 5:
            self._descriptions[index] = description
            self._data_previews[index] = data_preview[:50] if data_preview else ""
            if index > self._active_step:
                self._active_step = index
            self._completed_steps.add(index)
            self._progress_pct = min(100, (len(self._completed_steps) / 5) * 100)
            self._overall_status = f"{self.LAYER_ICONS[index]} {self.LAYER_NAMES[index]} · {description}"
            if self._state == self.STATE_FLOWING and len(self._completed_steps) >= 5:
                self._state = self.STATE_COMPLETE
                self._overall_status = "✅ 闭环完成 · 记忆回流就绪"
                self._progress_pct = 100
                self._stage_timer.stop()
            self.update()

    def complete_flow(self, output_text: str = ""):
        """完成闭环——归档层亮起，切换为完成状态"""
        self._completed_steps.add(4)
        self._active_step = 4
        self._progress_pct = 100
        preview = output_text[:45] + "..." if len(output_text) > 45 else output_text
        self._descriptions[4] = "归档闭环记录"
        self._data_previews[4] = preview if output_text else "状态已归档"

        self._state = self.STATE_COMPLETE
        self._overall_status = "✅ 闭环完成 · 记忆回流就绪"
        self._stage_timer.stop()
        self.update()

        QTimer.singleShot(3000, self._to_idle)

    def reset(self):
        """重置为闲置状态"""
        self._state = self.STATE_IDLE
        self._active_step = -1
        self._completed_steps = set()
        self._anim_progress = 0.0
        self._descriptions = [""] * 5
        self._data_previews = [""] * 5
        self._overall_status = "⏳ 等待输入..."
        self._progress_pct = 0
        self._timer.stop()
        self._stage_timer.stop()
        self.update()

    def _to_idle(self):
        self.reset()

    def _tick(self):
        """每帧更新——驱动粒子动画"""
        if self._state == self.STATE_FLOWING:
            self._anim_progress += 0.04
            if self._anim_progress >= 1.0:
                self._anim_progress = 0.0
        self.update()

    def _advance_stage(self):
        """定时推进到下一阶段（当外部信号未及时到达时作为后备）"""
        if self._state != self.STATE_FLOWING:
            self._stage_timer.stop()
            return

        next_step = self._active_step + 1
        if next_step < 5 and next_step not in self._completed_steps:
            self._active_step = next_step
            self._completed_steps.add(next_step)
            self._descriptions[next_step] = self._descriptions[next_step] or "处理中..."
            self._progress_pct = min(100, (len(self._completed_steps) / 5) * 100)
            stage_labels = [
                "解析语义特征",
                "因果决策分析",
                "调用推理引擎",
                "生成回复文本",
                "持久化存储"
            ]
            if not self._data_previews[next_step]:
                self._descriptions[next_step] = stage_labels[next_step]
            self._overall_status = f"{self.LAYER_ICONS[next_step]} {self.LAYER_NAMES[next_step]} · {self._descriptions[next_step]}"
            self.update()

        if len(self._completed_steps) >= 5:
            self._state = self.STATE_COMPLETE
            self._overall_status = "✅ 闭环完成 · 记忆回流就绪"
            self._progress_pct = 100
            self._stage_timer.stop()
            QTimer.singleShot(3000, self._to_idle)
            self.update()

    def paintEvent(self, event):
        """用 QPainter 绘制管道可视化"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        margin_x = 20
        node_w = 58
        node_h = 28
        gap = (w - 2 * margin_x - 5 * node_w) / 4
        gap = max(gap, 6)
        y_center = 32

        node_positions = []
        for i in range(5):
            x = margin_x + i * (node_w + gap)
            node_positions.append((x, y_center))

        # ── 1. 绘制连接线 ──
        for i in range(4):
            x1 = node_positions[i][0] + node_w
            y1 = y_center + node_h // 2
            x2 = node_positions[i + 1][0]
            y2 = y_center + node_h // 2

            if i in self._completed_steps:
                p.setPen(QPen(QColor("#66bb6a"), 2.5))
            elif i == self._active_step and i < 5:
                glow = int(180 + 75 * abs(self._anim_progress - 0.5) * 2)
                p.setPen(QPen(QColor(100, 180, 255, glow), 2.5))
            else:
                p.setPen(QPen(QColor("#e0e0e0"), 1.5))
            p.drawLine(x1, y1, x2, y2)

        # ── 2. 绘制节点 ──
        for i, (nx, ny) in enumerate(node_positions):
            rect = QRectF(nx, ny, node_w, node_h)
            base_color = QColor(self.LAYER_COLORS[i])

            if i in self._completed_steps:
                color = base_color
                border_color = base_color.darker(120)
            elif i == self._active_step:
                glow = int(200 + 55 * (0.5 + 0.5 * self._anim_progress))
                color = QColor(66, 165, 245, glow)
                border_color = QColor(66, 165, 245)
            else:
                color = QColor("#f5f5f5")
                border_color = QColor("#e0e0e0")

            p.setPen(QPen(border_color, 1.5))
            p.setBrush(QBrush(color))
            p.drawRoundedRect(rect, 8, 8)

            # 节点文字
            p.setPen(Qt.white if i in self._completed_steps or i == self._active_step else QColor("#666"))
            font = p.font()
            font.setPointSize(8)
            font.setBold(True)
            p.setFont(font)
            p.drawText(QRectF(nx, ny, node_w, node_h), Qt.AlignCenter, self.LAYER_NAMES[i])

            # 已完成节点的勾
            if i in self._completed_steps:
                p.setPen(QPen(QColor("#fff"), 1.5))
                cx = nx + node_w - 10
                cy = ny + 5
                p.drawLine(QPointF(cx - 3, cy), QPointF(cx, cy + 3))
                p.drawLine(QPointF(cx, cy + 3), QPointF(cx + 5, cy - 2))

        # ── 3. 绘制流动粒子 ──
        if self._state == self.STATE_FLOWING and 0 <= self._active_step < 4:
            src = node_positions[self._active_step]
            dst = node_positions[self._active_step + 1]
            sx = src[0] + node_w
            sy = src[1] + node_h // 2
            dx = dst[0]
            dy = dst[1] + node_h // 2

            t = self._anim_progress
            px = sx + (dx - sx) * t
            py = sy + (dy - sy) * t

            # 粒子发光
            grad = QRadialGradient(px, py, 10)
            grad.setColorAt(0, QColor(100, 200, 255, 220))
            grad.setColorAt(0.5, QColor(66, 165, 245, 140))
            grad.setColorAt(1, QColor(66, 165, 245, 0))
            p.setBrush(QBrush(grad))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(px, py), 10, 10)

            # 粒子核心
            p.setBrush(QBrush(QColor("#ffffff")))
            p.drawEllipse(QPointF(px, py), 3.5, 3.5)

        # ── 4. 绘制状态文字 ──
        p.setPen(QColor("#555"))
        font = p.font()
        font.setPointSize(9)
        font.setBold(False)
        p.setFont(font)
        p.drawText(QRectF(margin_x - 10, y_center + node_h + 8, w - 2 * margin_x, 20),
                   Qt.AlignLeft, self._overall_status)

        # ── 5. 绘制进度条 ──
        bar_y = y_center + node_h + 32
        bar_h = 6
        bar_w = w - 2 * margin_x
        bar_x = margin_x

        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor("#e8e8e8")))
        p.drawRoundedRect(bar_x, bar_y, bar_w, bar_h, 3, 3)

        if self._progress_pct > 0:
            fill_w = bar_w * (self._progress_pct / 100)
            grad_fill = QLinearGradient(bar_x, 0, bar_x + fill_w, 0)
            grad_fill.setColorAt(0, QColor("#42a5f5"))
            grad_fill.setColorAt(0.5, QColor("#ab47bc"))
            grad_fill.setColorAt(1, QColor("#66bb6a"))
            p.setBrush(QBrush(grad_fill))
            p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 3, 3)

        # 进度文字
        p.setPen(QColor("#999"))
        font = p.font()
        font.setPointSize(8)
        p.setFont(font)
        p.drawText(QRectF(bar_x + bar_w - 50, bar_y - 16, 50, 14),
                   Qt.AlignRight, f"{self._progress_pct}%")

        # ── 6. 回流箭头（完成后显示） ──
        if self._state == self.STATE_COMPLETE:
            p.setPen(QPen(QColor("#0288d1"), 1.5))
            font.setPointSize(8)
            font.setBold(False)
            p.setFont(font)
            rx = node_positions[4][0] + node_w // 2
            ry = y_center - 18
            p.drawText(QRectF(rx - 60, ry - 12, 120, 20), Qt.AlignCenter, "↻ 记忆回流")
            # 回流小箭头
            arrow_x = node_positions[4][0] + node_w + 6
            arrow_y = y_center + node_h // 2
            p.setPen(QPen(QColor("#0288d1"), 1.5))
            p.drawLine(QPointF(arrow_x, arrow_y), QPointF(arrow_x + 10, arrow_y - 6))
            p.drawLine(QPointF(arrow_x, arrow_y), QPointF(arrow_x + 10, arrow_y + 6))

        p.end()


class ConfigPanel(QDialog):
    """配置面板"""
    
    settings_changed = Signal(dict)
    model_config_changed = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setFixedSize(450, 600)
        
        self._settings = QSettings("LightBalance", "Chat")
        self._api_keys = {}
        self._load_api_keys()
        self._setup_ui()
        
    def _load_api_keys(self):
        """加载API密钥"""
        import os
        from config import SECRET_KEYS_FILE
        
        if os.path.exists(SECRET_KEYS_FILE):
            try:
                with open(SECRET_KEYS_FILE, 'r', encoding='utf-8') as f:
                    self._api_keys = json.load(f)
            except:
                self._api_keys = {}
        else:
            self._api_keys = {}
    
    def _save_api_keys(self):
        """保存API密钥"""
        import os
        from config import SECRET_KEYS_FILE
        
        os.makedirs(os.path.dirname(SECRET_KEYS_FILE), exist_ok=True)
        with open(SECRET_KEYS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self._api_keys, f, ensure_ascii=False, indent=2)
        
        # 重新加载配置
        from config import load_config
        load_config()
        
    def _setup_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)
        
        # 模型配置
        model_group = QGroupBox("模型配置")
        model_layout = QVBoxLayout(model_group)
        
        # 模型提供商选择
        provider_row = QHBoxLayout()
        provider_row.addWidget(QLabel("模型提供商:"))
        self._provider_combo = QComboBox()
        self._provider_combo.addItems(["DeepSeek", "Qwen", "GLM"])
        self._provider_combo.setCurrentText(self._api_keys.get("default_provider", "DeepSeek"))
        self._provider_combo.currentTextChanged.connect(self._on_provider_changed)
        provider_row.addWidget(self._provider_combo)
        model_layout.addLayout(provider_row)
        
        # 模型地址
        base_url_row = QHBoxLayout()
        base_url_row.addWidget(QLabel("模型地址:"))
        self._base_url_edit = QLineEdit()
        self._base_url_edit.setPlaceholderText("输入模型API地址")
        self._base_url_edit.setStyleSheet("QLineEdit { min-width: 250px; }")
        base_url_row.addWidget(self._base_url_edit)
        model_layout.addLayout(base_url_row)
        
        # 模型型号选择
        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("模型型号:"))
        self._model_combo = QComboBox()
        self._model_combo.setStyleSheet("QComboBox { min-width: 200px; }")
        model_row.addWidget(self._model_combo)
        model_layout.addLayout(model_row)
        
        # API密钥
        api_key_row = QHBoxLayout()
        api_key_row.addWidget(QLabel("API Key:"))
        self._api_key_edit = QLineEdit()
        self._api_key_edit.setPlaceholderText("输入API密钥")
        self._api_key_edit.setEchoMode(QLineEdit.Password)
        self._api_key_edit.setStyleSheet("QLineEdit { min-width: 250px; }")
        api_key_row.addWidget(self._api_key_edit)
        model_layout.addLayout(api_key_row)
        
        # 提示信息
        hint_label = QLabel("""<font size="1" color="#666">
            <p><b>获取 API Key：</b></p>
            <p>DeepSeek: https://platform.deepseek.com/</p>
            <p>Qwen: https://dashscope.aliyun.com/</p>
            <p>GLM: https://open.bigmodel.cn/</p>
        </font>""")
        model_layout.addWidget(hint_label)
        
        layout.addWidget(model_group)
        
        # 字体设置
        self._setup_font_settings(layout)
        
        # 主题设置
        self._setup_theme_settings(layout)
        
        # 行为设置
        self._setup_behavior_settings(layout)
        
        # 按钮
        self._setup_buttons(layout)
        
        # 初始化模型配置
        self._init_model_config()
        
    def _init_model_config(self):
        """初始化模型配置"""
        provider = self._provider_combo.currentText()
        
        # 设置默认地址和模型列表
        model_info = {
            "DeepSeek": {
                "url": "https://api.deepseek.com",
                "models": ["deepseek-v4-flash", "deepseek-v4-pro", "deepseek-chat (将于2026/07/24弃用)", "deepseek-reasoner (将于2026/07/24弃用)"]
            },
            "Qwen": {
                "url": "https://dashscope.aliyuncs.com/api/text",
                "models": ["qwen-turbo", "qwen-plus", "qwen-max", "qwen2-7b-instruct"]
            },
            "GLM": {
                "url": "https://open.bigmodel.cn/api/paas/v4",
                "models": ["glm-4", "glm-4v", "glm-3-turbo", "glm-3-5-turbo"]
            }
        }
        
        info = model_info.get(provider, model_info["DeepSeek"])
        
        # 设置地址
        saved_url = self._api_keys.get(f"{provider.lower()}_base_url", info["url"])
        self._base_url_edit.setText(saved_url)
        
        # 设置模型列表
        self._model_combo.clear()
        self._model_combo.addItems(info["models"])
        
        # 设置选中的模型
        saved_model = self._api_keys.get(f"{provider.lower()}_model", info["models"][0])
        if saved_model in info["models"]:
            self._model_combo.setCurrentText(saved_model)
        
        # 设置API密钥
        saved_key = self._api_keys.get(f"{provider.lower()}_api_key", "")
        self._api_key_edit.setText(saved_key)
    
    def _on_provider_changed(self, provider):
        """切换模型提供商时更新配置"""
        self._init_model_config()
        
    # 字体设置
    def _setup_font_settings(self, layout):
        font_group = QGroupBox("字体设置")
        font_layout = QVBoxLayout(font_group)
        
        font_row = QHBoxLayout()
        font_row.addWidget(QLabel("消息字体大小:"))
        self._font_size_spin = QSpinBox()
        self._font_size_spin.setRange(10, 20)
        self._font_size_spin.setValue(self._settings.value("font_size", 14, int))
        font_row.addWidget(self._font_size_spin)
        font_layout.addLayout(font_row)
        
        layout.addWidget(font_group)
    
    # 主题设置
    def _setup_theme_settings(self, layout):
        theme_group = QGroupBox("主题设置")
        theme_layout = QVBoxLayout(theme_group)
        
        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("主题:"))
        self._theme_combo = QComboBox()
        self._theme_combo.addItems(["浅色", "深色"])
        self._theme_combo.setCurrentText(self._settings.value("theme", "浅色"))
        theme_row.addWidget(self._theme_combo)
        theme_layout.addLayout(theme_row)
        
        # 用户气泡背景色
        user_color_row = QHBoxLayout()
        user_color_row.addWidget(QLabel("用户气泡:"))
        self._user_color = self._settings.value("user_color", "#03a9f4")
        self._user_color_label = QLabel()
        self._user_color_label.setFixedSize(40, 24)
        self._user_color_label.setStyleSheet(f"background-color: {self._user_color}; border: 1px solid #ccc; border-radius: 4px;")
        user_color_row.addWidget(self._user_color_label)
        self._user_color_btn = QPushButton("背景")
        self._user_color_btn.clicked.connect(self._choose_user_color)
        user_color_row.addWidget(self._user_color_btn)
        # 用户字体颜色
        self._user_text_color = self._settings.value("user_text_color", "#ffffff")
        self._user_text_color_label = QLabel()
        self._user_text_color_label.setFixedSize(40, 24)
        self._user_text_color_label.setStyleSheet(f"background-color: {self._user_text_color}; border: 1px solid #ccc; border-radius: 4px;")
        user_color_row.addWidget(self._user_text_color_label)
        self._user_text_color_btn = QPushButton("字体")
        self._user_text_color_btn.clicked.connect(self._choose_user_text_color)
        user_color_row.addWidget(self._user_text_color_btn)
        user_color_row.addStretch()
        theme_layout.addLayout(user_color_row)
        
        # 助手气泡颜色
        assistant_color_row = QHBoxLayout()
        assistant_color_row.addWidget(QLabel("助手气泡:"))
        self._assistant_color = self._settings.value("assistant_color", "#9c27b0")
        self._assistant_color_label = QLabel()
        self._assistant_color_label.setFixedSize(40, 24)
        self._assistant_color_label.setStyleSheet(f"background-color: {self._assistant_color}; border: 1px solid #ccc; border-radius: 4px;")
        assistant_color_row.addWidget(self._assistant_color_label)
        self._assistant_color_btn = QPushButton("背景")
        self._assistant_color_btn.clicked.connect(self._choose_assistant_color)
        assistant_color_row.addWidget(self._assistant_color_btn)
        # 助手字体颜色
        self._assistant_text_color = self._settings.value("assistant_text_color", "#333333")
        self._assistant_text_color_label = QLabel()
        self._assistant_text_color_label.setFixedSize(40, 24)
        self._assistant_text_color_label.setStyleSheet(f"background-color: {self._assistant_text_color}; border: 1px solid #ccc; border-radius: 4px;")
        assistant_color_row.addWidget(self._assistant_text_color_label)
        self._assistant_text_color_btn = QPushButton("字体")
        self._assistant_text_color_btn.clicked.connect(self._choose_assistant_text_color)
        assistant_color_row.addWidget(self._assistant_text_color_btn)
        assistant_color_row.addStretch()
        theme_layout.addLayout(assistant_color_row)
        
        layout.addWidget(theme_group)
    
    # 行为设置
    def _setup_behavior_settings(self, layout):
        behavior_group = QGroupBox("行为设置")
        behavior_layout = QVBoxLayout(behavior_group)
        
        self._auto_scroll = QCheckBox("自动滚动到最新消息")
        self._auto_scroll.setChecked(self._settings.value("auto_scroll", True, bool))
        behavior_layout.addWidget(self._auto_scroll)
        
        self._show_timestamp = QCheckBox("显示消息时间戳")
        self._show_timestamp.setChecked(self._settings.value("show_timestamp", True, bool))
        behavior_layout.addWidget(self._show_timestamp)
        
        self._show_avatars = QCheckBox("显示头像")
        self._show_avatars.setChecked(self._settings.value("show_avatars", True, bool))
        behavior_layout.addWidget(self._show_avatars)
        
        layout.addWidget(behavior_group)
    
    # 按钮
    def _setup_buttons(self, layout):
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self._save_settings)
        btn_layout.addWidget(save_btn)
        
        reset_btn = QPushButton("重置")
        reset_btn.clicked.connect(self._reset_settings)
        btn_layout.addWidget(reset_btn)
        
        layout.addLayout(btn_layout)
        
    def _choose_user_color(self):
        color = QColorDialog.getColor(QColor(self._user_color), self)
        if color.isValid():
            self._user_color = color.name()
            self._user_color_label.setStyleSheet(f"background-color: {self._user_color}; border: 1px solid #ccc; border-radius: 4px;")
    
    def _choose_user_text_color(self):
        color = QColorDialog.getColor(QColor(self._user_text_color), self)
        if color.isValid():
            self._user_text_color = color.name()
            self._user_text_color_label.setStyleSheet(f"background-color: {self._user_text_color}; border: 1px solid #ccc; border-radius: 4px;")
    
    def _choose_assistant_color(self):
        color = QColorDialog.getColor(QColor(self._assistant_color), self)
        if color.isValid():
            self._assistant_color = color.name()
            self._assistant_color_label.setStyleSheet(f"background-color: {self._assistant_color}; border: 1px solid #ccc; border-radius: 4px;")
    
    def _choose_assistant_text_color(self):
        color = QColorDialog.getColor(QColor(self._assistant_text_color), self)
        if color.isValid():
            self._assistant_text_color = color.name()
            self._assistant_text_color_label.setStyleSheet(f"background-color: {self._assistant_text_color}; border: 1px solid #ccc; border-radius: 4px;")
    
    def _save_settings(self):
        # 保存界面设置
        self._settings.setValue("font_size", self._font_size_spin.value())
        self._settings.setValue("theme", self._theme_combo.currentText())
        self._settings.setValue("user_color", self._user_color)
        self._settings.setValue("user_text_color", self._user_text_color)
        self._settings.setValue("assistant_color", self._assistant_color)
        self._settings.setValue("assistant_text_color", self._assistant_text_color)
        self._settings.setValue("auto_scroll", self._auto_scroll.isChecked())
        self._settings.setValue("show_timestamp", self._show_timestamp.isChecked())
        self._settings.setValue("show_avatars", self._show_avatars.isChecked())
        
        # 保存模型配置
        provider = self._provider_combo.currentText().lower()
        self._api_keys["default_provider"] = self._provider_combo.currentText()
        self._api_keys[f"{provider}_base_url"] = self._base_url_edit.text()
        self._api_keys[f"{provider}_model"] = self._model_combo.currentText()
        self._api_keys[f"{provider}_api_key"] = self._api_key_edit.text()
        self._save_api_keys()
        
        settings = {
            "font_size": self._font_size_spin.value(),
            "theme": self._theme_combo.currentText(),
            "user_color": self._user_color,
            "user_text_color": self._user_text_color,
            "assistant_color": self._assistant_color,
            "assistant_text_color": self._assistant_text_color,
            "auto_scroll": self._auto_scroll.isChecked(),
            "show_timestamp": self._show_timestamp.isChecked(),
            "show_avatars": self._show_avatars.isChecked()
        }
        self.settings_changed.emit(settings)
        self.model_config_changed.emit()
        
        # 显示保存成功提示
        QMessageBox.information(self, "保存成功", "设置已保存并立即生效！", QMessageBox.Ok)
        self.close()  # 关闭对话框
        
        # 触发 LLM 健康检查以验证新设置的密钥是否有效
        from ui.chat_window import ChatWindow
        main_window = self.parent()
        while main_window and not isinstance(main_window, ChatWindow):
            main_window = main_window.parent()
        if main_window and hasattr(main_window, '_run_llm_health_check') and hasattr(main_window, '_init_agent'):
            # 先重新初始化 Agent 以使用新的配置
            print(f"[DEBUG] 重新初始化 Agent...")
            main_window._init_agent()
            print(f"[DEBUG] Agent 初始化完成，_llm_available = {main_window._llm_available}")
            # 然后触发健康检查
            print(f"[DEBUG] 触发健康检查...")
            main_window._run_llm_health_check()
        else:
            print(f"[DEBUG] 无法找到主窗口或方法，main_window = {main_window}")
    
    def _reset_settings(self):
        self._font_size_spin.setValue(14)
        self._theme_combo.setCurrentText("浅色")
        self._user_color = "#03a9f4"
        self._user_color_label.setStyleSheet("background-color: #03a9f4; border: 1px solid #ccc; border-radius: 4px;")
        self._user_text_color = "#ffffff"
        self._user_text_color_label.setStyleSheet("background-color: #ffffff; border: 1px solid #ccc; border-radius: 4px;")
        self._assistant_color = "#9c27b0"
        self._assistant_color_label.setStyleSheet("background-color: #9c27b0; border: 1px solid #ccc; border-radius: 4px;")
        self._assistant_text_color = "#333333"
        self._assistant_text_color_label.setStyleSheet("background-color: #333333; border: 1px solid #ccc; border-radius: 4px;")
        self._auto_scroll.setChecked(True)
        self._show_timestamp.setChecked(True)
        self._show_avatars.setChecked(True)


class TimeSyncWorker(QThread):
    """网络时间同步工作线程"""
    
    sync_finished = Signal(bool, str)  # (是否成功, 消息)
    
    def __init__(self):
        super().__init__()
        self._manager = TimeSyncManager()
    
    def run(self):
        """执行时间同步"""
        try:
            success, msg, _ = self._manager.sync_time()
            self.sync_finished.emit(success, msg)
        except Exception as e:
            self.sync_finished.emit(False, f"同步异常: {str(e)}")


class ChatTextEdit(QTextEdit):
    """支持右键复制菜单的聊天历史组件"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_messages = []
        self._message_bounds = []

    def setReadOnly(self, ro: bool):
        super().setReadOnly(ro)

    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu()

        menu.addSeparator()

        copy_selected = menu.addAction("复制选中内容")
        copy_selected.triggered.connect(self._copy_selected)

        copy_all = menu.addAction("复制全部对话")
        copy_all.triggered.connect(self._copy_all)

        menu.exec_(event.globalPos())

    def _copy_selected(self):
        cursor = self.textCursor()
        if cursor.hasSelection():
            QApplication.clipboard().setText(cursor.selectedText())

    def _copy_all(self):
        QApplication.clipboard().setText(self.toPlainText())


class ChatWindow(QMainWindow):
    """主聊天窗口"""
    
    def __init__(self):
        super().__init__()
        self._agent = None
        self._chat_worker = None
        self._llm_available = False
        self._conversation_log = []
        self._settings = QSettings("LightBalance", "Chat")
        self._config = {
            "font_size": self._settings.value("font_size", 14, int),
            "theme": self._settings.value("theme", "浅色"),
            "user_color": self._settings.value("user_color", "#03a9f4"),
            "user_text_color": self._settings.value("user_text_color", "#ffffff"),
            "assistant_color": self._settings.value("assistant_color", "#9c27b0"),
            "assistant_text_color": self._settings.value("assistant_text_color", "#333333"),
            "auto_scroll": self._settings.value("auto_scroll", True, bool),
            "show_timestamp": self._settings.value("show_timestamp", True, bool),
            "show_avatars": self._settings.value("show_avatars", True, bool)
        }

        self._user_message_positions = []
        self._user_message_index = 0
        
        self._llm_sent_count = 0
        self._llm_sent_bytes = 0
        self._llm_last_sent_preview = ""
        self._llm_received_count = 0
        self._llm_received_bytes = 0
        self._llm_last_received_preview = ""
        self._llm_current_provider = ""
        self._llm_current_model = ""
        self._llm_current_address = ""

        self._dock_buttons = {}
        self._drag_data = None

        self._pinyin_engine = PinyinEngine()

        self._dock_layout_timer = QTimer(self)
        self._dock_layout_timer.setSingleShot(True)
        self._dock_layout_timer.setInterval(800)
        self._dock_layout_timer.timeout.connect(self._save_dock_layout)

        self._init_agent()
        self._setup_ui()
        self._start_worker()
        self._load_conversation()
        self._push_initial_status()

        # 启动延迟后执行 LLM 连通性检测
        QTimer.singleShot(5000, self._run_llm_health_check)
        
    def _init_agent(self):
        if _USE_GUARDIAN_EC:
            try:
                from guardian.error_channel import EC
                EC.emit_info("chat_window", "初始化五元素Agent...")
            except ImportError:
                pass
        else:
            log_info("初始化五元素Agent...")
        
        self._llm_available = False
        try:
            config = load_config()
            self._agent = FiveElementsAgent(config)
            status = self._agent.get_status()
            self._llm_available = status.get("llm_available", False)
            
            if _USE_GUARDIAN_EC:
                try:
                    from guardian.error_channel import EC
                    EC.emit_info("chat_window", f"Agent初始化成功，LLM可用: {self._llm_available}")
                except ImportError:
                    pass
            else:
                log_info(f"Agent初始化成功，LLM可用: {self._llm_available}")
                
        except Exception as e:
            error_msg = f"初始化失败: {e}"
            error_detail = tb_mod.format_exc()
            
            if _USE_GUARDIAN_EC:
                try:
                    from guardian.error_channel import EC
                    EC.emit_error("chat_window", error_msg, error_detail)
                except ImportError:
                    pass
            else:
                log_error(error_msg, error_detail)
            
            self._agent = None
            self._llm_available = False
    
    def _setup_ui(self):
        self.setWindowTitle("轻衡系统 · 五元素闭环神经系统")
        self.setMinimumSize(1440, 600)
        
        # 获取屏幕可用区域（扣除任务栏）
        available_geometry = QGuiApplication.primaryScreen().availableGeometry()
        screen_width = available_geometry.width()
        screen_height = available_geometry.height()
        
        # 设置窗口宽度和高度
        window_width = min(1440, screen_width)
        window_height = screen_height-80
        self.resize(window_width, window_height)
        
        # 居中显示（基于可用区域）
        x = available_geometry.x() + (screen_width - window_width) // 2
        y = available_geometry.y() + (screen_height - window_height) // 2
        self.move(x, y)
        
        # 工具栏
        toolbar = QToolBar()
        toolbar.setObjectName("toolbar_main")
        toolbar.setMovable(False)
        toolbar.setStyleSheet("""
            QToolBar {
                spacing: 2px;
                padding: 1px 2px;
            }
            QToolButton {
                padding: 3px 6px;
                border: none;
                border-radius: 3px;
                font-size: 11px;
            }
            QToolButton:hover {
                background-color: #e0e0e0;
            }
            QToolButton:checked {
                background-color: #d0e8ff;
                color: #1565c0;
                font-weight: 600;
            }
        """)
        self.addToolBar(toolbar)
        
        self._config_btn = QToolButton()
        self._config_btn.setIcon(QIcon.fromTheme("preferences-system"))
        self._config_btn.setText("⚙ 设置")
        self._config_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._config_btn.setToolTip("设置 (F6)")
        self._config_btn.clicked.connect(self._show_config)
        toolbar.addWidget(self._config_btn)

        self._layout_btn = QToolButton()
        self._layout_btn.setText("📐 布局")
        self._layout_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._layout_btn.setToolTip("打开布局控制面板")
        self._layout_btn.setCheckable(True)
        self._layout_btn.clicked.connect(self._toggle_layout_panel)
        toolbar.addWidget(self._layout_btn)
        
        self._time_sync_btn = QToolButton()
        self._time_sync_btn.setText("🔄 同步时间")
        self._time_sync_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._time_sync_btn.setToolTip("同步网络时间")
        self._time_sync_btn.clicked.connect(self._on_time_sync_requested)
        toolbar.addWidget(self._time_sync_btn)
        
        toolbar.addSeparator()
        
        self._clear_btn = QToolButton()
        self._clear_btn.setText("🗑 清空")
        self._clear_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._clear_btn.setToolTip("清空聊天")
        self._clear_btn.clicked.connect(self._clear_chat)
        toolbar.addWidget(self._clear_btn)
        
        toolbar.addSeparator()
        
        # 面板切换区（复选框风格）
        panel_label = QLabel("面板:")
        panel_label.setStyleSheet("font-size: 11px; color: #555; padding: 0 2px;")
        toolbar.addWidget(panel_label)
        
        self._dock_actions = {}
        self._dock_buttons = {}
        dock_configs = [
            ("history",    "📋 输入历史"),
            ("system",     "📊 系统状态"),
            ("llm",        "🔗 LLM通信"),
            ("prompt",     "📝 Prompt审查"),
            ("local",      "🖥️ 本地系统"),
            ("pinyin",     "⌨️ 拼音输入"),
            ("file_editor","📂 文件 & 编辑"),
            ("output",     "📊 输出面板"),
        ]
        for key, label in dock_configs:
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(True)
            action.toggled.connect(lambda checked, k=key: self._sync_dock_from_menu(k, checked))
            self._dock_actions[key] = action

            btn = QToolButton()
            btn.setText(label)
            btn.setCheckable(True)
            btn.setChecked(True)
            btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
            btn.setContextMenuPolicy(Qt.NoContextMenu)
            if key == "file_editor":
                btn.clicked.connect(lambda checked=False, k="file_editor": self._on_panel_clicked(k))
            else:
                btn.clicked.connect(lambda checked=False, k=key: self._on_panel_clicked(k))
            btn.installEventFilter(self)
            toolbar.addWidget(btn)
            self._dock_buttons[key] = btn
        
        # 添加菜单栏
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("文件")
        config_action = file_menu.addAction("设置...")
        config_action.setShortcut("F6")
        config_action.triggered.connect(self._show_config)
        
        file_menu.addSeparator()
        
        exit_action = file_menu.addAction("退出")
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        
        # ── 主聊天面板（作为可停靠面板）──
        self._main_chat_panel = MainChatPanel()
        self._chat_history = self._main_chat_panel.get_chat_history()
        self._input_edit = self._main_chat_panel.get_input_edit()
        self.send_btn = self._main_chat_panel.send_btn
        self.stop_btn = self._main_chat_panel.stop_btn
        
        # 设置信号连接
        self.send_btn.clicked.connect(self._send_message)
        self.send_btn.setShortcut("Ctrl+Return")
        self.stop_btn.clicked.connect(self._stop_message)
        self._input_edit.textChanged.connect(self._adjust_input_height)
        self._adjust_input_height()
        self._input_edit.installEventFilter(self)
        self._update_chat_style()

        # ── 独立 Dock 面板 ──
        self._dock_colors = {
            "history": {"accent": "#2196F3", "bg": "#e3f2fd", "border": "rgba(33,150,243,0.25)", "border_bottom": "rgba(33,150,243,0.38)", "label": "📋 输入历史"},
            "system":  {"accent": "#9C27B0", "bg": "#f3e5f5", "border": "rgba(156,39,176,0.25)", "border_bottom": "rgba(156,39,176,0.38)", "label": "📊 系统状态"},
            "llm":     {"accent": "#009688", "bg": "#e0f2f1", "border": "rgba(0,150,136,0.25)", "border_bottom": "rgba(0,150,136,0.38)", "label": "🔗 LLM通信"},
            "prompt":  {"accent": "#FF9800", "bg": "#fff3e0", "border": "rgba(255,152,0,0.25)", "border_bottom": "rgba(255,152,0,0.38)", "label": "📝 Prompt审查"},
            "local":   {"accent": "#4CAF50", "bg": "#e8f5e9", "border": "rgba(76,175,80,0.25)", "border_bottom": "rgba(76,175,80,0.38)", "label": "🖥️ 本地系统"},
            "pinyin":  {"accent": "#03a9f4", "bg": "#e1f5fe", "border": "rgba(3,169,244,0.25)", "border_bottom": "rgba(3,169,244,0.38)", "label": "⌨️ 拼音输入"},
            "file_editor": {"accent": "#FF5722", "bg": "#fbe9e7", "border": "rgba(255,87,34,0.25)", "border_bottom": "rgba(255,87,34,0.38)", "label": "📂 文件 & 编辑"},
            "output":     {"accent": "#795548", "bg": "#efebe9", "border": "rgba(121,85,72,0.25)", "border_bottom": "rgba(121,85,72,0.38)", "label": "📊 输出面板"},
            "chat":       {"accent": "#E91E63", "bg": "#fce4ec", "border": "rgba(233,30,99,0.25)", "border_bottom": "rgba(233,30,99,0.38)", "label": "💬 聊天面板"},
        }

        def make_dock(key, widget, area, is_main=False):
            colors = self._dock_colors[key]
            dock = QDockWidget(colors["label"], self)
            dock.setObjectName(f"dock_{key}")
            # 主聊天面板默认不能关闭
            features = QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable
            if not is_main:
                features |= QDockWidget.DockWidgetClosable
            dock.setFeatures(features)
            dock.setStyleSheet(f"""
                 QDockWidget {{
                     font-size: 12px;
                     color: #333;
                     border: 1px solid {colors["border"]};
                     border-top: none;
                 }}
                 QDockWidget::title {{
                     background-color: {colors["bg"]};
                     padding: 6px 12px;
                     border-bottom: 1px solid {colors["border_bottom"]};
                     border-left: 4px solid {colors["accent"]};
                     font-weight: 600;
                 }}
             """)
            dock.setWidget(widget)
            dock.setMinimumWidth(400)
            dock.visibilityChanged.connect(lambda visible, k=key: self._sync_dock_action(k, visible))
            dock.dockLocationChanged.connect(lambda area, k=key: self._schedule_save_layout())
            self.addDockWidget(area, dock)
            return dock

        # ═══════════════════════════════════════════════════════════════
        # 中央区域：使用 QSplitter 实现横向多列布局
        # ═══════════════════════════════════════════════════════════════
        self._center_splitter = QSplitter(Qt.Horizontal)
        self._center_splitter.setHandleWidth(6)
        self._center_splitter.setStyleSheet("""
            QSplitter::handle {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #d0d0d0, stop:0.5 #a0a0a0, stop:1 #d0d0d0);
                border: none;
            }
            QSplitter::handle:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #a0a0a0, stop:0.5 #808080, stop:1 #a0a0a0);
            }
            QSplitter::handle:pressed {
                background: #808080;
            }
        """)
        
        # 中央区域默认一列：主聊天面板
        self._chat_column = QSplitter(Qt.Vertical)
        self._chat_column.setHandleWidth(4)
        self._chat_column.setStyleSheet("""
            QSplitter::handle {
                background-color: #d0d0d0;
            }
        """)
        self._chat_column.addWidget(self._main_chat_panel)
        self._center_splitter.addWidget(self._chat_column)
        
        # 中央区域列管理
        self._center_columns = [self._chat_column]  # 所有列的splitter列表
        self._column_panels = {}  # 面板ID -> 所在列索引
        
        # 设置中央widget
        self.setCentralWidget(self._center_splitter)
        
        # 主聊天面板（保持引用，用于布局控制）
        self._chat_dock = None  # 不再作为dock，而是直接作为widget
        
        # 系统状态（内含数据流管道）
        self._pipeline = FlowPipelineWidget()
        self._system_status = SystemStatusPanel(self._pipeline)
        self._sys_dock = make_dock("system", self._system_status, Qt.RightDockWidgetArea)

        # LLM 通信
        self._llm_comm = LLMCommunicationWidget()
        self._llm_dock = make_dock("llm", self._llm_comm, Qt.RightDockWidgetArea)

        # Prompt 审查
        self._prompt_inspector = PromptInspectorWidget()
        self._prompt_dock = make_dock("prompt", self._prompt_inspector, Qt.RightDockWidgetArea)

        # 输入历史（右侧）
        self._input_history = InputHistoryWidget()
        self._input_history.message_clicked.connect(self._locate_message)
        self._history_dock = make_dock("history", self._input_history, Qt.RightDockWidgetArea)
        
        # ── 文件浏览 + 代码编辑器 组合面板（水平分割） ──
        self._file_editor_splitter = QSplitter(Qt.Horizontal)
        self._file_editor_splitter.setHandleWidth(6)
        self._file_editor_splitter.setStyleSheet("""
            QSplitter::handle {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #d0d0d0, stop:0.5 #a0a0a0, stop:1 #d0d0d0);
            }
            QSplitter::handle:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #a0a0a0, stop:0.5 #808080, stop:1 #a0a0a0);
            }
        """)
        
        self._file_browser = FileBrowserPanel(root_path=ROOT_DIR)
        self._file_browser.setMinimumWidth(200)
        self._file_browser.file_previewed.connect(self._on_file_preview)
        self._file_browser.file_selected.connect(self._on_file_selected)
        
        self._code_editor = CodeEditorPanel()
        
        self._file_editor_splitter.addWidget(self._file_browser)
        self._file_editor_splitter.addWidget(self._code_editor)
        self._file_editor_splitter.setStretchFactor(0, 1)
        self._file_editor_splitter.setStretchFactor(1, 2)
        
        self._file_editor_dock = make_dock("file_editor", self._file_editor_splitter, Qt.LeftDockWidgetArea)
        self._file_editor_dock.setWindowTitle("📁 文件 & 编辑")
        
        # 本地系统状态（新增）
        self._local_system_panel = LocalSystemStatusPanel()
        self._local_system_panel.time_sync_requested.connect(self._on_time_sync_requested)
        self._local_dock = make_dock("local", self._local_system_panel, Qt.RightDockWidgetArea)

        # ── 拼音输入面板（默认停靠底部） ──
        self._input_status = InputStatusBar()
        self._input_status.candidate_selected.connect(self._on_pinyin_candidate)
        self._input_status.pinyin_toggled.connect(self._on_pinyin_toggled)
        self._input_status.fuzzy_toggled.connect(self._on_fuzzy_toggled)
        self._input_status.prev_page_requested.connect(self._pinyin_prev_page)
        self._input_status.next_page_requested.connect(self._pinyin_next_page)
        self._pinyin_dock = make_dock("pinyin", self._input_status, Qt.BottomDockWidgetArea)

        # ── 输出面板（控制台 + 工作流 + 工具调用 + LLM调试 + HTML预览） ──
        self._output_panel = OutputPanel()
        self._output_dock = make_dock("output", self._output_panel, Qt.RightDockWidgetArea)



        # ── 状态栏 ──
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("系统就绪")
        self._status_bar.setStyleSheet("QStatusBar { background-color: #f5f5f5; }")

        # ── 视图菜单：所有面板控制 + 布局管理 ──
        view_menu = menubar.addMenu("视图")

        self._all_docks = {
            "history":    self._history_dock,
            "system":     self._sys_dock,
            "llm":        self._llm_dock,
            "prompt":     self._prompt_dock,
            "local":      self._local_dock,
            "pinyin":     self._pinyin_dock,
            "file_editor": self._file_editor_dock,
            "output":      self._output_dock,
        }

        for key, label in dock_configs:
            view_menu.addAction(self._dock_actions[key])

        view_menu.addSeparator()
        


        self._restore_layout_action = QAction("🔄 恢复默认布局", self)
        self._restore_layout_action.triggered.connect(self._restore_dock_layout)
        view_menu.addAction(self._restore_layout_action)

        # 恢复保存的布局
        self._restore_dock_layout()

        self._append_welcome_message()
        
        # 启动后自动同步网络时间（延迟2秒执行）
        QTimer.singleShot(2000, self._on_time_sync_requested)

    def _on_file_preview(self, path: str):
        """文件浏览器单击 → 在代码编辑器中预览"""
        if not is_text_file(path):
            show_toast(self.centralWidget(), f"⚠️ {os.path.basename(path)}\n不支持的文件类型，无法预览")
            return
        self._code_editor.preview_file(path)

    def _on_file_selected(self, path: str):
        """文件浏览器双击 → 在代码编辑器中打开新 Tab"""
        if not is_text_file(path):
            show_toast(self.centralWidget(), f"⚠️ {os.path.basename(path)}\n不支持的文件类型，无法打开")
            return
        self._code_editor.open_file(path)

    def _on_panel_clicked(self, key: str):
        """工具栏面板按钮左键点击——切换显示/隐藏"""
        dock = self._all_docks.get(key)
        btn = self._dock_buttons.get(key)
        if not dock or not btn:
            return

        if dock.isVisible():
            dock.hide()
            btn.setChecked(False)
        else:
            dock.show()
            dock.raise_()
            btn.setChecked(True)

    def _sync_dock_from_menu(self, key: str, checked: bool):
        """视图菜单触发的面板显示/隐藏"""
        dock = self._all_docks.get(key)
        btn = self._dock_buttons.get(key)
        if dock:
            dock.setVisible(checked)
        if btn:
            btn.setChecked(checked)

    def _sync_dock_action(self, key: str, visible: bool):
        """面板可见性变化时同步工具栏按钮和菜单状态"""
        # 布局面板特殊处理
        if key == "layout":
            if hasattr(self, '_layout_btn'):
                self._layout_btn.setChecked(visible)
            return
        
        dock = self._all_docks.get(key)
        if dock:
            action = self._dock_actions.get(key)
            if action:
                action.setChecked(visible)
            btn = self._dock_buttons.get(key)
            if btn:
                btn.setChecked(visible)

    def eventFilter(self, obj, event):
        """拦截事件：拼音输入 + 工具栏面板滑动"""
        # ── 输入框拼音事件 ──
        if hasattr(self, '_input_edit') and obj is self._input_edit and event.type() == QEvent.KeyPress:
            key = event.key()
            text = event.text()
            modifiers = event.modifiers()

            if self._input_status.get_pinyin_checkbox().isChecked():
                if self._pinyin_engine.has_candidates():
                    if Qt.Key_1 <= key <= Qt.Key_9:
                        idx = key - Qt.Key_1
                        self._select_pinyin_candidate(idx)
                        return True
                    if key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
                        if self._pinyin_engine.has_candidates():
                            self._select_pinyin_candidate(0)
                            return True
                    if key == Qt.Key_Escape:
                        self._pinyin_engine.state.reset()
                        self._input_status.set_idle()
                        return True
                    if key in (Qt.Key_Minus, Qt.Key_Comma):
                        self._pinyin_prev_page()
                        return True
                    if key in (Qt.Key_Equal, Qt.Key_Period):
                        self._pinyin_next_page()
                        return True

                if text and len(text) == 1 and ('a' <= text <= 'z' or 'A' <= text <= 'Z'):
                    QTimer.singleShot(0, self._update_pinyin_state)
                    return super().eventFilter(obj, event)

                if key == Qt.Key_Backspace:
                    QTimer.singleShot(0, self._update_pinyin_state)
                    return super().eventFilter(obj, event)

        # ── 工具栏面板按钮滑动放置 ──
        if event.type() == QEvent.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            for key, btn in self._dock_buttons.items():
                if obj is btn:
                    self._drag_data = {"key": key, "start": event.globalPosition().toPoint(), "dragged": False}
                    break

        elif event.type() == QEvent.MouseMove:
            if self._drag_data and not self._drag_data["dragged"]:
                pos = event.globalPosition().toPoint()
                dx = pos.x() - self._drag_data["start"].x()
                dy = pos.y() - self._drag_data["start"].y()
                if abs(dx) > 40 or abs(dy) > 40:
                    self._drag_data["dragged"] = True
                    btn = self._dock_buttons.get(self._drag_data["key"])
                    if btn:
                        btn.blockSignals(True)
                    if abs(dx) >= abs(dy):
                        self._place_dock_by_direction(self._drag_data["key"], "right" if dx > 0 else "left")
                    else:
                        self._place_dock_by_direction(self._drag_data["key"], "down" if dy > 0 else "up")
                    return True

        elif event.type() == QEvent.MouseButtonRelease:
            if self._drag_data:
                if self._drag_data["dragged"]:
                    btn = self._dock_buttons.get(self._drag_data["key"])
                    if btn:
                        btn.blockSignals(False)
                    self._drag_data = None
                    return True
                self._drag_data = None

        return super().eventFilter(obj, event)

    def _place_dock_by_direction(self, key: str, direction: str):
        """按住按钮滑动时放置面板到对应区域：left/right/up/down"""
        dock = self._all_docks.get(key)
        btn = self._dock_buttons.get(key)
        if not dock or not btn:
            return
        area_map = {
            "left": Qt.LeftDockWidgetArea,
            "right": Qt.RightDockWidgetArea,
            "up": Qt.TopDockWidgetArea,
            "down": Qt.BottomDockWidgetArea,
        }
        area = area_map.get(direction, Qt.RightDockWidgetArea)
        if dock.isFloating():
            dock.setFloating(False)
        self.addDockWidget(area, dock)
        dock.show()
        dock.raise_()
        btn.setChecked(True)

    def _schedule_save_layout(self):
        """延迟自动保存布局（防抖）"""
        self._dock_layout_timer.start()

    def _save_dock_layout(self):
        """保存 dock 布局状态（同时停止延迟计时器）"""
        self._dock_layout_timer.stop()
        state = self.saveState()
        self._settings.setValue("dock_layout", state)

    def _restore_dock_layout(self):
        """恢复 dock 布局状态"""
        state = self._settings.value("dock_layout")
        if state:
            self.restoreState(state)
        else:
            self.resizeDocks([self._sys_dock, self._llm_dock, self._prompt_dock, self._local_dock], [250, 200, 200, 300], Qt.Vertical)
            self.resizeDocks([self._history_dock], [250], Qt.Horizontal)
            self.resizeDocks([self._pinyin_dock], [60], Qt.Vertical)
        self._status_bar.showMessage("布局已恢复")
    
    def _set_dock_layout_mode(self, mode: str):
        """切换停靠面板的排列方式：纵向(vertical)或横向(horizontal)"""
        if mode == self._dock_layout_mode:
            return
        
        self._dock_layout_mode = mode
        self._settings.setValue("dock_layout_mode", mode)
        
        # 更新菜单状态
        self._vertical_layout_action.setChecked(mode == "vertical")
        self._horizontal_layout_action.setChecked(mode == "horizontal")
        
        # 获取所有右侧面板（不包含主聊天面板，因为已在中央splitter中）
        right_docks = [
            self._sys_dock,
            self._llm_dock, 
            self._prompt_dock,
            self._local_dock,
            self._history_dock,
            self._output_dock,
        ]
        
        # 处理左侧区域布局（文件浏览 + 代码编辑，强制横向）
        left_docks = [self._file_editor_dock]
        
        # 处理中央splitter的列布局
        if mode == "vertical":
            # 纵向排列：合并所有列为单列
            self._merge_center_columns()
        elif mode == "horizontal":
            # 横向排列：将中央区域拆分为多列
            self._split_center_columns(len(right_docks))
        elif mode == "mixed":
            # 混合排列：保持当前列结构，但调整大小
            pass
        
        # ── 左侧区域：强制横向排列 ──
        visible_left = [d for d in left_docks if d.isVisible()]
        if visible_left:
            self.addDockWidget(Qt.LeftDockWidgetArea, visible_left[0])
            visible_left[0].show()
            
            for i in range(1, len(visible_left)):
                self.splitDockWidget(visible_left[i-1], visible_left[i], Qt.Horizontal)
                visible_left[i].show()
        
        # 设置左侧区域初始大小
        visible_left_count = len(visible_left)
        if visible_left_count > 0:
            self.resizeDocks(left_docks, [300, 500], Qt.Horizontal)
        
        # ── 右侧区域：强制纵向排列 ──
        for dock in right_docks:
            if dock.isVisible():
                self.addDockWidget(Qt.RightDockWidgetArea, dock)
                dock.show()
        
        # 设置右侧区域初始大小
        visible_right_count = sum(1 for d in right_docks if d.isVisible())
        if visible_right_count > 0:
            self.resizeDocks(right_docks, [280] * visible_right_count, Qt.Vertical)
        
        self._status_bar.showMessage(f"布局已调整：左侧横向 | 右侧纵向")
    
    def _merge_center_columns(self):
        """合并中央区域的所有列为单列"""
        if len(self._center_columns) <= 1:
            return
        
        # 将所有列的面板移动到第一列
        first_column = self._center_columns[0]
        for i in range(1, len(self._center_columns)):
            column = self._center_columns[i]
            while column.count() > 0:
                widget = column.widget(0)
                column.removeWidget(widget)
                first_column.addWidget(widget)
            column.deleteLater()
        
        # 更新列列表
        self._center_columns = [first_column]
        self._update_center_splitter_sizes()
        
    def _split_center_columns(self, column_count: int):
        """将中央区域拆分为多列"""
        if len(self._center_columns) >= column_count:
            return
        
        # 当前只有一列，需要拆分
        current_column = self._center_columns[0] if self._center_columns else self._chat_column
        
        # 计算每列的宽度比例
        total_width = self._center_splitter.width()
        if total_width <= 0:
            total_width = 800
        
        for i in range(column_count):
            if i == 0:
                # 第一列保留现有内容
                continue
            
            # 创建新列
            new_column = QSplitter(Qt.Vertical)
            new_column.setHandleWidth(4)
            new_column.setStyleSheet("""
                QSplitter::handle {
                    background-color: #d0d0d0;
                }
            """)
            
            # 添加到splitter
            self._center_splitter.addWidget(new_column)
            self._center_columns.append(new_column)
        
        self._update_center_splitter_sizes()
        
    def _update_center_splitter_sizes(self):
        """更新中央splitter的大小比例"""
        if not self._center_columns:
            return
        
        # 平均分配宽度
        count = len(self._center_columns)
        sizes = [self._center_splitter.width() // count] * count
        self._center_splitter.setSizes(sizes)
        
    def _add_center_column(self):
        """添加一个新的中央列"""
        new_column = QSplitter(Qt.Vertical)
        new_column.setHandleWidth(4)
        new_column.setStyleSheet("""
            QSplitter::handle {
                background-color: #d0d0d0;
            }
        """)
        
        self._center_splitter.addWidget(new_column)
        self._center_columns.append(new_column)
        self._update_center_splitter_sizes()
        
        return new_column
        
    def _remove_center_column(self, column_index: int):
        """移除指定索引的中央列"""
        if len(self._center_columns) <= 1:
            return False  # 至少保留一列
        
        if 0 <= column_index < len(self._center_columns):
            column = self._center_columns[column_index]
            # 将该列的面板移动到第一列
            first_column = self._center_columns[0]
            while column.count() > 0:
                widget = column.widget(0)
                column.removeWidget(widget)
                first_column.addWidget(widget)
            
            # 删除该列
            column.deleteLater()
            del self._center_columns[column_index]
            self._update_center_splitter_sizes()
            return True
        return False
        
    def _move_panel_to_column(self, panel_key: str, column_index: int):
        """将面板移动到指定列"""
        if panel_key not in self._column_panels:
            return False
            
        current_col = self._column_panels[panel_key]
        if current_col == column_index:
            return True  # 已经在目标列
            
        # 从当前列移除
        dock = self._all_docks.get(panel_key)
        if dock:
            current_column = self._center_columns[current_col]
            current_column.removeWidget(dock)
            
            # 添加到新列
            if 0 <= column_index < len(self._center_columns):
                new_column = self._center_columns[column_index]
                new_column.addWidget(dock)
                self._column_panels[panel_key] = column_index
                
        return True
    

    def _toggle_dock_visibility(self, key: str, visible: bool):
        """切换面板可见性"""
        if key in self._all_docks:
            if visible:
                self._all_docks[key].show()
            else:
                self._all_docks[key].hide()
            # 更新菜单状态
            if key in self._dock_actions:
                self._dock_actions[key].setChecked(visible)
    
    def _reorder_docks(self, order: list):
        """重新排序面板"""
        # 获取右侧面板
        right_docks = []
        for key in order:
            if key in self._all_docks:
                dock = self._all_docks[key]
                # 检查是否在右侧区域
                areas = self.dockWidgetArea(dock)
                if areas == Qt.RightDockWidgetArea:
                    right_docks.append(dock)
        
        # 重新排列右侧面板
        if right_docks:
            # 隐藏所有
            for dock in right_docks:
                dock.hide()
            
            # 重新添加
            if self._dock_layout_mode == "vertical":
                for dock in right_docks:
                    self.addDockWidget(Qt.RightDockWidgetArea, dock)
                    dock.show()
            else:
                self.addDockWidget(Qt.RightDockWidgetArea, right_docks[0])
                right_docks[0].show()
                for i in range(1, len(right_docks)):
                    self.splitDockWidget(right_docks[i-1], right_docks[i], Qt.Horizontal)
                    right_docks[i].show()
        
        self._status_bar.showMessage("面板顺序已更新")
    
    def _resize_dock_width(self, key: str, width: int):
        """调整指定面板的宽度"""
        if key in self._all_docks:
            dock = self._all_docks[key]
            self.resizeDocks([dock], [width], Qt.Horizontal)
            self._status_bar.showMessage(f"{self._dock_colors.get(key, {}).get('label', key)} 宽度已设置为 {width}px")
    
    def _update_chat_style(self):
        """更新聊天样式"""
        font_size = self._config["font_size"]
        theme = self._config["theme"]
        
        if theme == "深色":
            bg_color = "#1a1a2e"
            text_color = "#e0e0e0"
        else:
            bg_color = "#fafafa"
            text_color = "#333"
        
        self._chat_history.setStyleSheet(f"""
            QTextEdit {{
                background-color: {bg_color};
                border: none;
                font-size: {font_size}px;
                color: {text_color};
                line-height: 1.6;
                padding: 12px;
            }}
        """)
    
    def _show_config(self):
        """显示配置面板"""
        self._config_dialog = ConfigPanel(self)
        self._config_dialog.settings_changed.connect(self._apply_settings)
        self._config_dialog.model_config_changed.connect(self._on_model_config_changed)
        self._config_dialog.show()

    def _toggle_layout_panel(self):
        """切换布局面板显示状态"""
        if self._layout_dock.isVisible():
            self._layout_dock.hide()
            self._layout_btn.setChecked(False)
        else:
            self._layout_dock.show()
            self._layout_dock.raise_()
            self._layout_btn.setChecked(True)

    def _toggle_dock_area(self, area_key: str, enabled: bool):
        """切换停靠区域的显示/隐藏"""
        area_map = {
            "top": Qt.TopDockWidgetArea,
            "left": Qt.LeftDockWidgetArea,
            "center": Qt.RightDockWidgetArea,  # 中央区域使用右侧停靠区
            "right": Qt.RightDockWidgetArea,
            "bottom": Qt.BottomDockWidgetArea,
        }
        
        area = area_map.get(area_key)
        if area is None:
            return
            
        # 隐藏或显示该区域的所有面板
        docks = self.findChildren(QDockWidget)
        for dock in docks:
            if dock.objectName() != f"dock_layout":
                current_area = self.dockWidgetArea(dock)
                if current_area == area:
                    dock.setVisible(enabled)
        
        self._status_bar.showMessage(f"{'显示' if enabled else '隐藏'} {area_key}区域")

    def _apply_preset_layout(self, preset_key: str):
        """应用预设布局"""
        presets = {
            "classic": {
                "areas": ["left", "center", "right"],
                "mode": "vertical",
                "widths": {"left": 250, "right": 300},
            },
            "minimal": {
                "areas": ["center"],
                "mode": "vertical",
                "widths": {"center": 400},
            },
            "developer": {
                "areas": ["left", "center", "right", "bottom"],
                "mode": "horizontal",
                "widths": {"left": 250, "right": 350, "bottom": 200},
            },
            "fullscreen": {
                "areas": ["top", "left", "center", "right", "bottom"],
                "mode": "horizontal",
                "widths": {"top": 100, "left": 200, "right": 300, "bottom": 150},
            },
            "wide": {
                "areas": ["left", "center", "right"],
                "mode": "horizontal",
                "widths": {"left": 300, "right": 400},
            },
            "custom": {
                "areas": ["left", "center", "right"],
                "mode": "vertical",
                "widths": {},
            },
        }
        
        preset = presets.get(preset_key)
        if not preset:
            return
            
        # 隐藏所有区域
        all_areas = ["top", "left", "center", "right", "bottom"]
        for area in all_areas:
            self._toggle_dock_area(area, area in preset["areas"])
        
        # 设置布局模式
        self._set_dock_layout_mode(preset["mode"])
        
        # 设置宽度
        for area, width in preset["widths"].items():
            if area == "left":
                self.resizeDocks([self._history_dock], [width], Qt.Horizontal)
            elif area == "bottom":
                self.resizeDocks([self._pinyin_dock], [width], Qt.Vertical)
        
        self._status_bar.showMessage(f"已应用 {preset_key} 布局")

    def _toggle_layout_guides(self, show: bool):
        """切换布局虚线显示"""
        self._show_layout_guides = show
        
        if show:
            # 创建虚线引导widget
            guide_stylesheet = """
                QWidget {
                    border: 2px dashed #42a5f5;
                    background-color: rgba(66, 165, 245, 0.08);
                    border-radius: 4px;
                }
                QWidget:hover {
                    background-color: rgba(66, 165, 245, 0.15);
                    border-color: #2196F3;
                }
            """
            
            label_stylesheet = """
                QLabel {
                    color: #42a5f5;
                    font-size: 11px;
                    font-weight: 500;
                    padding: 4px 8px;
                    background-color: rgba(255, 255, 255, 0.8);
                    border-radius: 3px;
                }
            """
            
            # 创建5个区域的虚线引导
            areas = [
                ("top", Qt.TopDockWidgetArea, "🔝 顶部区域", 60),
                ("left", Qt.LeftDockWidgetArea, "⬅️ 左侧区域", 200),
                ("bottom", Qt.BottomDockWidgetArea, "🔻 底部区域", 80),
            ]
            
            for key, area, label_text, size in areas:
                # 创建引导widget
                guide_widget = QWidget()
                guide_widget.setStyleSheet(guide_stylesheet)
                
                # 添加标签
                layout = QVBoxLayout(guide_widget)
                label = QLabel(label_text)
                label.setStyleSheet(label_stylesheet)
                label.setAlignment(Qt.AlignCenter)
                layout.addWidget(label)
                layout.addStretch()
                
                # 创建dock widget
                dock = QDockWidget()
                dock.setObjectName(f"guide_dock_{key}")
                dock.setWidget(guide_widget)
                dock.setFeatures(QDockWidget.DockWidgetFloatable)
                dock.setTitleBarWidget(QWidget())  # 隐藏标题栏
                
                # 设置大小
                if key in ["top", "bottom"]:
                    guide_widget.setMinimumHeight(size)
                    guide_widget.setMaximumHeight(size + 20)
                else:
                    guide_widget.setMinimumWidth(size)
                    guide_widget.setMaximumWidth(size + 50)
                
                self.addDockWidget(area, dock)
                dock.show()
                
                self._guide_widgets[key] = dock
            
            self._status_bar.showMessage("布局虚线已显示，可拖放面板到虚线区域")
        else:
            # 移除虚线引导
            for guide in self._guide_widgets.values():
                guide.hide()
                guide.deleteLater()
            self._guide_widgets.clear()
            self._status_bar.showMessage("布局虚线已隐藏")
    
    def _apply_settings(self, settings):
        """应用设置"""
        self._config.update(settings)
        self._update_chat_style()
        
        # 刷新聊天历史以显示新颜色
        self._refresh_chat_history()
        
        self._status_bar.showMessage("设置已更新并立即生效")
    
    def _refresh_chat_history(self):
        """刷新聊天历史以应用新样式"""
        # 保存当前滚动位置
        scrollbar = self._chat_history.verticalScrollBar()
        scroll_pos = scrollbar.value()
        max_scroll = scrollbar.maximum()
        is_at_bottom = scroll_pos >= max_scroll - 10
        
        # 重新设置聊天样式
        self._update_chat_style()
        
        # 如果之前在底部，滚动到底部
        if is_at_bottom:
            self._chat_history.ensureCursorVisible()
    
    def _on_model_config_changed(self):
        """模型配置变更后重新初始化LLM"""
        self._status_bar.showMessage("模型配置已更新，重启应用以生效")
    
    def _clear_chat(self):
        """清空聊天历史"""
        self._chat_history.clear()
        self._append_welcome_message()
    
    def _append_welcome_message(self):
        """添加欢迎消息"""
        welcome = """<div style="text-align: center; padding: 20px; color: #757575;">
            <h3 style="color: #9c27b0; margin-bottom: 10px;">轻衡系统 · 五元素闭环神经系统</h3>
            <p style="font-size: 13px; line-height: 1.8;">
                架构概览：<br>
                <span style="font-family: monospace; font-size: 11px;">
                    输入层 → 中枢层 → 执行层 → 输出层 → 归档层
                </span>
            </p>
            <p style="font-size: 12px; margin-top: 10px; color: #9e9e9e;">
                按 F6 打开设置 | 点击工具栏图标配置
            </p>
        </div>"""
        self._chat_history.clear()
        cursor = self._chat_history.textCursor()
        cursor.movePosition(QTextCursor.Start)
        cursor.insertHtml(welcome)
        cursor.insertBlock()
        fmt = QTextBlockFormat()
        fmt.setAlignment(Qt.AlignLeft)
        cursor.setBlockFormat(fmt)
        self._chat_history.setTextCursor(cursor)
    
    def _on_time_sync_requested(self):
        """用户请求同步网络时间"""
        self._status_bar.showMessage("正在同步网络时间...")
        self._time_sync_btn.setEnabled(False)
        
        self._time_sync_worker = TimeSyncWorker()
        self._time_sync_worker.sync_finished.connect(self._on_time_sync_finished)
        self._time_sync_worker.start()
    
    def _on_time_sync_finished(self, success: bool, msg: str):
        """时间同步完成"""
        self._time_sync_btn.setEnabled(True)
        
        if success:
            self._status_bar.showMessage(f"✅ {msg}", 5000)
            if hasattr(self, '_local_system_panel'):
                self._local_system_panel.set_time_sync_status(msg, True)
        else:
            self._status_bar.showMessage(f"❌ {msg}", 5000)
            if hasattr(self, '_local_system_panel'):
                self._local_system_panel.set_time_sync_status(msg, False)
    
    def _start_worker(self):
        if self._agent:
            self._chat_worker = ChatWorker(self._agent)
            self._chat_worker.message_received.connect(self._handle_message)
            self._chat_worker.content_ready.connect(self._handle_content_ready)
            self._chat_worker.prompt_built.connect(self._handle_prompt_built)
            self._chat_worker.status_update.connect(self._handle_status_update)
            self._chat_worker.error_occurred.connect(self._handle_error)
            self._chat_worker.start()
    
    def _adjust_input_height(self):
        """根据内容自动调整输入框高度"""
        QTimer.singleShot(0, self._apply_input_height)

    def _apply_input_height(self):
        doc = self._input_edit.document()
        viewport = self._input_edit.viewport()

        if viewport.width() > 0:
            doc.setTextWidth(viewport.width())

        h = doc.size().height()
        border = self._input_edit.frameWidth() * 2
        content_height = int(h + border + 2)
        content_height = max(content_height, self._input_edit.minimumHeight())
        content_height = min(content_height, self._input_edit.maximumHeight())

        self._input_edit.setMinimumHeight(content_height)
    
    @Slot(str)
    def _send_message(self):
        text = self._input_edit.toPlainText().strip()
        if not text or not self._chat_worker:
            return

        if not self._llm_available:
            self._append_message("系统", "⚠️ LLM 未就绪，请先配置 API Key 或启动本地 Ollama 模型。")
            return
        
        # 检查是否是命令
        if self._handle_command(text):
            self._input_edit.clear()
            return
        
        self._input_edit.clear()
        self._append_message("用户", text)
        self._llm_sent_count += 1
        self._llm_sent_bytes += len(text.encode("utf-8"))
        self._llm_last_sent_preview = text[:80] + "..." if len(text) > 80 else text
        self._input_status.start_flow("用户输入已接收")
        self._status_bar.showMessage("处理中...")
        self._pipeline.start_flow(text)
        self._chat_worker.set_input(text)
        self._set_input_buttons(False)

    def _set_input_buttons(self, enabled: bool):
        self.send_btn.setEnabled(enabled)
        self.stop_btn.setEnabled(not enabled)

    def _stop_message(self):
        if self._agent:
            self._agent.stop()
        if self._chat_worker:
            self._chat_worker.stop()
            self._chat_worker = None
        self._input_status.set_idle()
        self._pipeline.reset()
        self._status_bar.showMessage("已停止")
        self._set_input_buttons(True)
        QTimer.singleShot(500, self._start_worker)

    # ── 拼音输入法 ───────────────────────────────────

    def _on_pinyin_toggled(self, checked: bool):
        if checked:
            self._input_edit.set_ime_blocked(True)
        else:
            self._input_edit.set_ime_blocked(False)
            self._pinyin_engine.state.reset()
            self._input_status.set_idle()
        self._input_status.get_fuzzy_checkbox().setVisible(checked)

    def _on_fuzzy_toggled(self, checked: bool):
        self._pinyin_engine.set_fuzzy_enabled(checked)
        if self._pinyin_engine.has_candidates():
            self._update_pinyin_state()

    def _update_pinyin_state(self):
        if not self._input_status.get_pinyin_checkbox().isChecked():
            return
        text = self._input_edit.toPlainText()
        cursor = self._input_edit.textCursor()
        cursor_pos = cursor.position()
        self._pinyin_engine.process_text_change(text, cursor_pos)
        if self._pinyin_engine.has_candidates():
            candidates = self._pinyin_engine.get_display_candidates()
            self._input_status.show_pinyin_candidates(candidates, self._pinyin_engine.state.pinyin_buffer)
            page, total = self._pinyin_engine.page_info()
            self._input_status.set_page_info(page, total)
        else:
            self._input_status.set_idle()

    def _refresh_pinyin_display(self):
        """翻页后刷新候选字显示"""
        candidates = self._pinyin_engine.get_display_candidates()
        self._input_status.show_pinyin_candidates(candidates, self._pinyin_engine.state.pinyin_buffer)
        page, total = self._pinyin_engine.page_info()
        self._input_status.set_page_info(page, total)

    def _pinyin_prev_page(self):
        self._pinyin_engine.prev_page()
        self._refresh_pinyin_display()

    def _pinyin_next_page(self):
        self._pinyin_engine.next_page()
        self._refresh_pinyin_display()

    def _select_pinyin_candidate(self, index: int):
        char, pinyin, start, end = self._pinyin_engine.select_candidate(index)
        if not char:
            return
        if start < 0 or end <= start:
            self._pinyin_engine.state.reset()
            self._input_status.set_idle()
            return
        cursor = self._input_edit.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        cursor.insertText(char)
        self._pinyin_engine.state.reset()
        self._input_status.set_idle()

    def _on_pinyin_candidate(self, index_str: str):
        index = int(index_str)
        char, pinyin, start, end = self._pinyin_engine.select_candidate(index)
        if not char:
            self._input_status.set_idle()
            return
        if start < 0 or end <= start:
            self._pinyin_engine.state.reset()
            self._input_status.set_idle()
            return
        cursor = self._input_edit.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        cursor.insertText(char)
        self._pinyin_engine.state.reset()
        self._input_status.set_idle()

    def _handle_command(self, text):
        """处理命令触发——完全放弃快速匹配，全部由大模型决定
        
        根据架构设计要求，所有输入必须先经过云端模型语义分析，
        不再进行任何本地快速匹配判断。
        """
        return False

    def _handle_auto_command(self, text):
        """处理自动化管理命令"""
        parts = text.strip().split()
        if len(parts) < 2:
            self._show_auto_help()
            return
        
        action = parts[1].lower()
        
        # 立即执行备份
        if action == "备份" or action == "backup":
            self._execute_auto_task("auto_backup")
        
        # 立即执行上传或设置定时
        elif action == "上传" or action == "upload":
            if len(parts) > 2:
                try:
                    interval = int(parts[2])
                    self._enable_auto_upload(interval)
                    return
                except ValueError:
                    pass
            self._execute_auto_task("auto_upload")
        
        # 立即执行总结或设置定时
        elif action == "总结" or action == "summary":
            if len(parts) > 2:
                try:
                    interval = int(parts[2])
                    self._enable_auto_summary(interval)
                    return
                except ValueError:
                    pass
            self._execute_auto_task("auto_summary")
        
        # 禁用定时上传
        elif action == "停止上传" or action == "stopupload":
            self._disable_auto_upload()
        
        # 禁用定时总结
        elif action == "停止总结" or action == "stopsummary":
            self._disable_auto_summary()
        
        # 立即执行清理或设置定时
        elif action == "清理" or action == "cleanup":
            if len(parts) > 2:
                try:
                    interval = int(parts[2])
                    self._enable_auto_cleanup(interval)
                    return
                except ValueError:
                    pass
            self._execute_auto_task("auto_cleanup")
        
        # 禁用定时清理
        elif action == "停止清理" or action == "stopcleanup":
            self._disable_auto_cleanup()
        
        # 查看自动化状态
        elif action == "状态" or action == "status":
            self._show_auto_status()
        
        # 列出任务
        elif action == "任务" or action == "tasks":
            self._list_auto_tasks()
        
        # 执行指定任务
        elif action == "执行" or action == "run":
            if len(parts) > 2:
                task_id = parts[2]
                self._execute_auto_task(task_id)
            else:
                self._append_message("系统", "❌ 请指定任务ID")
        
        # 帮助
        elif action == "帮助" or action == "help":
            self._show_auto_help()
        
        else:
            self._show_auto_help()
    
    def _enable_auto_upload(self, interval_hours):
        """启用自动上传"""
        if self._agent and hasattr(self._agent, 'enable_auto_upload'):
            result = self._agent.enable_auto_upload(interval_hours)
            self._append_message("系统", f"✅ {result.get('message', '操作成功')}")
        else:
            self._append_message("系统", "❌ 无法启用自动上传")
    
    def _disable_auto_upload(self):
        """禁用自动上传"""
        if self._agent and hasattr(self._agent, 'disable_auto_upload'):
            result = self._agent.disable_auto_upload()
            self._append_message("系统", f"✅ {result.get('message', '操作成功')}")
        else:
            self._append_message("系统", "❌ 无法禁用自动上传")
    
    def _enable_auto_summary(self, interval_hours):
        """启用自动总结"""
        if self._agent and hasattr(self._agent, 'enable_auto_summary'):
            result = self._agent.enable_auto_summary(interval_hours)
            self._append_message("系统", f"✅ {result.get('message', '操作成功')}")
        else:
            self._append_message("系统", "❌ 无法启用自动总结")
    
    def _disable_auto_summary(self):
        """禁用自动总结"""
        if self._agent and hasattr(self._agent, 'disable_auto_summary'):
            result = self._agent.disable_auto_summary()
            self._append_message("系统", f"✅ {result.get('message', '操作成功')}")
        else:
            self._append_message("系统", "❌ 无法禁用自动总结")
    
    def _enable_auto_cleanup(self, interval_hours):
        """启用自动清理"""
        if self._agent and hasattr(self._agent, 'enable_auto_cleanup'):
            result = self._agent.enable_auto_cleanup(interval_hours)
            self._append_message("系统", f"✅ {result.get('message', '操作成功')}")
        else:
            self._append_message("系统", "❌ 无法启用自动清理")
    
    def _disable_auto_cleanup(self):
        """禁用自动清理"""
        if self._agent and hasattr(self._agent, 'disable_auto_cleanup'):
            result = self._agent.disable_auto_cleanup()
            self._append_message("系统", f"✅ {result.get('message', '操作成功')}")
        else:
            self._append_message("系统", "❌ 无法禁用自动清理")
    
    def _show_auto_status(self):
        """显示自动化状态"""
        if self._agent and hasattr(self._agent, 'get_automation_status'):
            status = self._agent.get_automation_status()
            
            config = status.get('config', {})
            status_text = "<strong>自动化状态:</strong><br><ul>"
            status_text += f"<li>自动上传: {'✅ 已启用' if config.get('auto_upload_enabled') else '❌ 已禁用'}"
            if config.get('auto_upload_interval_hours'):
                status_text += f" (间隔: {config['auto_upload_interval_hours']} 小时)"
            status_text += "</li>"
            
            status_text += f"<li>自动总结: {'✅ 已启用' if config.get('auto_summary_enabled') else '❌ 已禁用'}"
            if config.get('auto_summary_interval_hours'):
                status_text += f" (间隔: {config['auto_summary_interval_hours']} 小时)"
            status_text += "</li>"
            
            status_text += f"<li>自动备份: {'✅ 已启用' if config.get('auto_backup_enabled') else '❌ 已禁用'}"
            if config.get('auto_backup_interval_hours'):
                status_text += f" (间隔: {config['auto_backup_interval_hours']} 小时)"
            status_text += "</li>"
            
            status_text += f"<li>自动清理: {'✅ 已启用' if config.get('auto_cleanup_enabled', True) else '❌ 已禁用'}"
            if config.get('auto_cleanup_interval_hours'):
                status_text += f" (间隔: {config['auto_cleanup_interval_hours']} 小时)"
            status_text += "</li>"
            
            status_text += "</ul>"
            self._append_message("系统", status_text)
        else:
            self._append_message("系统", "❌ 无法获取自动化状态")
    
    def _list_auto_tasks(self):
        """列出自动化任务"""
        if self._agent and hasattr(self._agent, 'list_automation_tasks'):
            tasks = self._agent.list_automation_tasks()
            
            if tasks:
                status_text = "<strong>自动化任务列表:</strong><br><ul>"
                for task in tasks:
                    status_text += f"<li><strong>{task['task_id']}</strong>: "
                    status_text += f"{'✅ 运行中' if task['enabled'] else '❌ 已禁用'}"
                    status_text += f" (间隔: {task['interval_seconds']} 秒)"
                    if task['last_run']:
                        status_text += f" | 上次运行: {task['last_run']}"
                    status_text += "</li>"
                status_text += "</ul>"
            else:
                status_text = "<strong>自动化任务列表:</strong><br><p>暂无任务</p>"
            
            self._append_message("系统", status_text)
        else:
            self._append_message("系统", "❌ 无法获取任务列表")
    
    def _execute_auto_task(self, task_id):
        """执行自动化任务"""
        if self._agent and hasattr(self._agent, 'execute_automation_task'):
            result = self._agent.execute_automation_task(task_id)
            self._append_message("系统", f"✅ {result.get('message', '任务已执行')}")
        else:
            self._append_message("系统", "❌ 无法执行任务")
    
    def _show_auto_help(self):
        """显示自动化管理帮助"""
        help_text = """<strong>自动化管理命令帮助:</strong><br>
            <ul>
            <li><strong>自动 备份</strong> - 立即执行备份任务</li>
            <li><strong>自动 上传</strong> - 立即执行上传任务</li>
            <li><strong>自动 上传 N</strong> - 启用定时上传（每N小时）</li>
            <li><strong>自动 停止上传</strong> - 禁用定时上传</li>
            <li><strong>自动 总结</strong> - 立即执行总结任务</li>
            <li><strong>自动 总结 N</strong> - 启用定时总结（每N小时）</li>
            <li><strong>自动 停止总结</strong> - 禁用定时总结</li>
            <li><strong>自动 状态</strong> - 查看自动化配置状态</li>
            <li><strong>自动 任务</strong> - 列出所有自动化任务</li>
            <li><strong>自动 执行 [任务ID]</strong> - 立即执行指定任务</li>
            <li><strong>自动 帮助</strong> - 显示此帮助</li>
            </ul>
            <p><strong>示例:</strong></p>
            <ul>
            <li>自动 上传 12</li>
            <li>自动 总结 3</li>
            <li>自动 执行 auto_backup</li>
            </ul>"""
        
        self._append_message("系统", help_text)
    
    def _handle_key_command(self, text):
        """处理密钥管理命令"""
        parts = text.strip().split()
        if len(parts) < 2:
            self._show_key_help()
            return
        
        action = parts[1].lower()
        
        # 设置密钥
        if action == "设置" or action == "set":
            if len(parts) < 4:
                self._append_message("系统", "❌ 格式错误！正确格式: 密钥 设置 [提供商] [密钥值]")
                self._append_message("系统", "示例: 密钥 设置 deepseek sk-xxx")
                return
            
            provider = parts[2].lower()
            key_value = " ".join(parts[3:])
            
            self._set_api_key(provider, key_value)
        
        # 查看密钥状态
        elif action == "查看" or action == "status":
            self._show_key_status()
        
        # 帮助
        elif action == "帮助" or action == "help":
            self._show_key_help()
        
        else:
            self._show_key_help()
    
    def _set_api_key(self, provider, key_value):
        """设置API密钥"""
        try:
            from config import save_secret_keys, load_git_token, save_git_token
            
            providers = ["deepseek", "qwen", "glm", "git"]
            
            if provider not in providers:
                self._append_message("系统", f"❌ 不支持的提供商: {provider}")
                self._append_message("系统", f"支持的提供商: {', '.join(providers)}")
                return
            
            if provider == "git":
                # 设置 Git 令牌
                git_config = load_git_token()
                git_config["git_token"] = key_value
                save_git_token(git_config)
                self._append_message("系统", "✅ Git 令牌已更新！")
            else:
                # 设置 API 密钥
                from config import _load_secret_keys
                
                secret_keys = _load_secret_keys()
                secret_keys[f"{provider}_api_key"] = key_value
                save_secret_keys(secret_keys)
                self._append_message("系统", f"✅ {provider} API 密钥已更新！")
            
            # 重新加载配置
            load_config()
            self._status_bar.showMessage("密钥已更新")
            
            # 如果设置的是 LLM 提供商的密钥，自动触发健康检查
            if provider != "git":
                self._append_message("系统", "🔍 正在重新初始化 Agent 并检测 LLM 连接...")
                # 先重新初始化 Agent 以使用新的密钥
                self._init_agent()
                # 然后触发健康检查
                QTimer.singleShot(500, self._run_llm_health_check)
            
        except Exception as e:
            self._append_message("系统", f"❌ 设置密钥失败: {str(e)}")
    
    def _show_key_status(self):
        """显示密钥状态"""
        try:
            from config import _load_secret_keys, load_git_token
            
            secret_keys = _load_secret_keys()
            git_config = load_git_token()
            
            status_text = "<strong>密钥状态:</strong><br><ul>"
            
            # 检查各提供商密钥
            providers = [
                ("DeepSeek", "deepseek_api_key"),
                ("Qwen", "qwen_api_key"),
                ("GLM", "glm_api_key")
            ]
            
            for name, key in providers:
                has_key = bool(secret_keys.get(key, ""))
                status_text += f"<li>{name}: {'✅ 已配置' if has_key else '❌ 未配置'}</li>"
            
            # 检查 Git 令牌
            has_git_token = bool(git_config.get("git_token", ""))
            status_text += f"<li>Git 令牌: {'✅ 已配置' if has_git_token else '❌ 未配置'}</li>"
            
            status_text += "</ul>"
            
            self._append_message("系统", status_text)
            
        except Exception as e:
            self._append_message("系统", f"❌ 获取密钥状态失败: {str(e)}")
    
    def _show_key_help(self):
        """显示密钥管理帮助"""
        help_text = """<strong>密钥管理命令帮助:</strong><br>
            <ul>
            <li><strong>密钥 设置 [提供商] [密钥]</strong> - 设置API密钥</li>
            <li><strong>密钥 查看</strong> - 查看密钥配置状态</li>
            <li><strong>密钥 帮助</strong> - 显示此帮助</li>
            </ul>
            <p><strong>支持的提供商:</strong></p>
            <ul>
            <li>deepseek - DeepSeek API</li>
            <li>qwen - 通义千问 API</li>
            <li>glm - 智谱 GLM API</li>
            <li>git - Git 仓库令牌</li>
            </ul>
            <p><strong>示例:</strong></p>
            <ul>
            <li>密钥 设置 deepseek sk-xxxxxxxx</li>
            <li>密钥 设置 git your_token_here</li>
            </ul>"""
        
        self._append_message("系统", help_text)
    
    def _trigger_upload(self):
        """触发上传到代码仓库（使用安全存储的 Git 令牌）"""
        self._append_message("系统", "正在触发上传...")
        
        try:
            import subprocess
            import os
            
            # 从安全位置加载 Git 令牌
            from config import load_git_token
            
            git_config = load_git_token()
            git_token = git_config.get("git_token", "")
            repo_url = git_config.get("git_repo_url", "https://gitee.com/wang-wei-0688/lightbalance-core.git")
            
            # 检查令牌是否配置
            if not git_token:
                self._append_message("系统", "⚠️ Git 令牌未配置！请在以下文件中设置：")
                from config import GIT_TOKEN_FILE
                self._append_message("系统", f"📁 {GIT_TOKEN_FILE}")
                self._append_message("系统", "格式：{\"git_token\": \"your_token\", \"git_repo_url\": \"your_repo_url\"}")
                return
            
            # 获取项目根目录
            project_dir = ROOT_DIR
            
            # 执行git命令 - 添加文件
            result = subprocess.run(
                ["git", "-C", project_dir, "add", "."],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                self._append_message("系统", f"❌ 添加文件失败: {result.stderr}")
                return
            
            # 生成提交信息
            commit_msg = f"auto-update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            result = subprocess.run(
                ["git", "-C", project_dir, "commit", "-m", commit_msg],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0 and "nothing to commit" not in result.stderr:
                self._append_message("系统", f"❌ 提交失败: {result.stderr}")
                return
            
            # 构建带令牌的 URL
            # 从 repo_url 中提取仓库路径
            if "gitee.com" in repo_url:
                # 提取用户名和仓库名
                parts = repo_url.replace("https://", "").split("/")
                if len(parts) >= 2:
                    user = parts[0].split("@")[-1] if "@" in parts[0] else parts[0]
                    repo = parts[1].replace(".git", "")
                    token_url = f"https://{user}:{git_token}@gitee.com/{user}/{repo}.git"
                else:
                    self._append_message("系统", "❌ 仓库URL格式不正确")
                    return
            else:
                # 其他平台使用原始URL
                token_url = repo_url
            
            # 推送（使用令牌认证）
            result = subprocess.run(
                ["git", "-C", project_dir, "push", token_url, "main"],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode == 0:
                self._append_message("系统", "✅ 上传成功！代码已推送到远程仓库。")
                self._status_bar.showMessage("上传成功")
            else:
                # 隐藏令牌信息
                error_msg = result.stderr.replace(git_token, "***")
                self._append_message("系统", f"❌ 推送失败: {error_msg}")
                
        except subprocess.TimeoutExpired:
            self._append_message("系统", "❌ 操作超时")
        except Exception as e:
            self._append_message("系统", f"❌ 上传异常: {str(e)}")
    
    def _show_system_status(self):
        """显示系统状态"""
        status = self._agent.get_status() if self._agent else {}
        
        status_text = f"""<strong>系统状态:</strong><br>
            <ul>
            <li>LLM可用: {'✅' if status.get('llm_available') else '❌'}</li>
            <li>当前提供商: {status.get('current_provider', '未知')}</li>
            <li>运行状态: {'运行中' if status.get('running') else '停止'}</li>
            <li>会话ID: {status.get('session_id', 'N/A')}</li>
            </ul>"""
        
        self._append_message("系统", status_text)
    
    def _generate_summary(self):
        """生成对话总结"""
        if self._agent and hasattr(self._agent, 'get_self_changes'):
            changes = self._agent.get_self_changes()
            summary = changes.get('summary', '无变化记录')
            
            summary_text = f"""<strong>系统变化总结:</strong><br>
                <p>{summary}</p>
                <p>操作数: {changes.get('operations', {}).get('count', 0)}</p>
                <p>查询时间: {changes.get('timestamp')}</p>"""
            
            self._append_message("系统", summary_text)
        else:
            self._append_message("系统", "⚠️ 无法生成总结，代理未初始化")
    
    def _run_self_check(self):
        """执行系统自检"""
        if self._agent and hasattr(self._agent, '_self_inspection_on_startup'):
            self._append_message("系统", "正在执行自检...")
            self._agent._self_inspection_on_startup()
            self._append_message("系统", "✅ 自检完成")
        else:
            self._append_message("系统", "⚠️ 无法执行自检，代理未初始化")
    
    @Slot(str)
    def _locate_message(self, msg_index):
        """定位到聊天历史中的指定消息位置，滚动到最顶端显示"""
        if msg_index < len(self._user_message_positions):
            pos = self._user_message_positions[msg_index]
            cursor = QTextCursor(self._chat_history.document())
            cursor.setPosition(pos)
            self._chat_history.setTextCursor(cursor)
            self._chat_history.ensureCursorVisible()
            self._chat_history.verticalScrollBar().setValue(
                self._chat_history.verticalScrollBar().value() + self._chat_history.cursorRect(cursor).top()
            )
    
    def _handle_content_ready(self, content):
        """内容就绪——LLM返回结果后立即调用（不等归档）"""
        self._append_message("衡天", content)
        
        provider = "未知"
        if self._agent:
            status = self._agent.get_status()
            provider = status.get("current_provider", "未知")
        
        self._llm_received_count += 1
        self._llm_received_bytes += len(content.encode("utf-8"))
        self._llm_last_received_preview = content[:80] + "..." if len(content) > 80 else content
        
        self._pipeline.set_stage(1, "语义解析与决策", f"任务类型: dialogue")
        self._input_status.set_flow_step(1, "语义解析与决策")
        self._pipeline.set_stage(2, "调用推理引擎", f"模型: {provider}")
        self._input_status.set_flow_step(2, "调用推理引擎")
        self._pipeline.set_stage(3, "生成回复", f"回复长度: {len(content)} 字符")
        self._input_status.set_flow_step(3, "生成回复")
        
        self._status_bar.showMessage("就绪 · 后台归档中...")
    
    @Slot(dict)
    def _handle_message(self, result):
        """闭环完成——归档层已就绪，收尾动画"""
        content = result.get("content", str(result))
        QTimer.singleShot(200, lambda: self._pipeline.complete_flow(content))
        self._input_status.complete_flow()
        self._status_bar.showMessage("就绪")
        self._set_input_buttons(True)
    
    @Slot(list)
    def _handle_prompt_built(self, messages):
        """Prompt 审查——显示发给 LLM 的实际消息体"""
        self._prompt_inspector.show_prompt(messages)
        self._llm_sent_count += 1
        sent_text = messages[-1].get("content", "") if messages else ""
        self._llm_sent_bytes += len(sent_text.encode("utf-8"))
    
    @Slot(dict)
    def _handle_status_update(self, status):
        provider = status.get("current_provider", "unknown")
        model = status.get("current_model", "")
        available = status.get("llm_available", False)
        running = status.get("running", False)
        archive_stats = status.get("archive_stats", {})
        
        self._llm_current_provider = provider
        self._llm_current_model = model
        
        self._system_status.update_llm(available, provider, model)
        self._system_status.update_running(running)
        self._system_status.update_stats(archive_stats)
        try:
            self._llm_comm.update_connection(provider, model, "", available)
            self._llm_comm.update_data_stats(
                self._llm_sent_count, self._llm_sent_bytes, self._llm_last_sent_preview,
                self._llm_received_count, self._llm_received_bytes, self._llm_last_received_preview
            )
        except RuntimeError:
            pass
        self._input_history.refresh(self._conversation_log, self._user_message_index)
    
    @Slot(str)
    def _handle_error(self, error):
        self._append_message("系统错误", error, is_error=True)
        self._status_bar.showMessage("错误")
        self._set_input_buttons(True)
    
    def _append_message(self, sender, content, is_error=False):
        """添加消息到聊天历史"""
        font_size = self._config["font_size"]
        user_color = self._config["user_color"]
        user_text_color = self._config["user_text_color"]
        assistant_color = self._config["assistant_color"]
        assistant_text_color = self._config["assistant_text_color"]
        show_timestamp = self._config["show_timestamp"]
        show_avatars = self._config["show_avatars"]
        
        cursor = self._chat_history.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        msg_position = cursor.position()
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        is_user = sender == "用户"
        bubble_color = user_color if is_user else assistant_color
        text_color = user_text_color if is_user else assistant_text_color
        
        if is_error:
            bubble_color = "#f44336"
            text_color = "#ffffff"
        
        # ── 头部：标签 + 时间戳 ──
        header_parts = []
        if show_avatars:
            tag_color = "#f44336" if is_error else ("#03a9f4" if is_user else "#9c27b0")
            tag_text = f"[{sender}输入]" if is_user else f"[{sender}输出]"
            tag_html = (
                f'<span style="display:inline-block; padding:2px 8px; '
                f'background-color:{tag_color}; border-radius:4px; '
                f'font-size:11px; font-weight:bold; color:white;">'
                f'{tag_text}</span>'
            )
            header_parts.append(tag_html)
        
        if show_timestamp:
            ts_html = (
                f'<span style="color:#9e9e9e; font-size:{font_size-3}px; '
                f'vertical-align:middle; margin-left:8px;">{timestamp}</span>'
            )
            header_parts.append(ts_html)
        
        header_line = " ".join(header_parts)

        border_radius = "12px 12px 4px 12px" if is_user else "12px 12px 12px 4px"
        accent_color = "#03a9f4" if is_user else "#9c27b0"

        rendered_content = render_content(content)
        if not rendered_content.strip():
            rendered_content = content.replace("\n", "<br>")

        html = (
            f'<div style="margin-bottom:24px; margin-top:8px;">'
            f'  <div style="max-width:75%; display:inline-block; text-align:left;">'
            f'    <div style="margin-bottom:6px;">{header_line}</div>'
            f'    <table style="border-collapse:collapse; margin:0; padding:0;">'
            f'      <tr>'
            f'        <td style="width:5px; background-color:{accent_color}; '
            f'                   border-radius:{border_radius if is_user else "0 0 0 0"}; '
            f'                   padding:0; margin:0; vertical-align:top;"></td>'
            f'        <td style="background-color:{bubble_color}; color:{text_color}; '
            f'                   border-radius:{border_radius}; '
            f'                   padding:14px 18px; font-size:{font_size}px; line-height:1.6; '
            f'                   box-shadow:0 2px 8px rgba(0,0,0,0.1);">'
            f'          {rendered_content}'
            f'        </td>'
            f'      </tr>'
            f'    </table>'
            f'  </div>'
            f'</div>'
        )
        
        cursor.insertHtml(html)
        cursor.insertBlock()
        fmt = QTextBlockFormat()
        fmt.setAlignment(Qt.AlignLeft)  # 双方都左对齐
        fmt.setTopMargin(8)
        fmt.setBottomMargin(8)
        cursor.setBlockFormat(fmt)
        self._chat_history.setTextCursor(cursor)

        if self._config["auto_scroll"]:
            self._chat_history.ensureCursorVisible()

        role = "user" if is_user else "assistant"
        self._conversation_log.append({"role": role, "sender": sender, "content": content, "timestamp": timestamp})
        
        if is_user:
            self._user_message_positions.append(msg_position)
            self._user_message_index = len(self._user_message_positions)
        
        self._save_conversation()

    def _save_conversation(self):
        """保存对话到自动保存文件"""
        try:
            os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
            with open(AUTO_SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._conversation_log, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[WARN] 保存对话失败: {e}")

    def _load_conversation(self):
        """加载自动保存的对话"""
        if not os.path.isfile(AUTO_SAVE_FILE):
            return
        try:
            with open(AUTO_SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            conv = data if isinstance(data, list) else data.get("conversation", [])
            for entry in conv:
                sender = entry.get("sender", "用户" if entry.get("role") == "user" else "衡天")
                content = entry.get("content", "")
                if content:
                    self._conversation_log.append(entry)
                    self._append_message_no_save(sender, content)
            if conv:
                self._status_bar.showMessage(f"📂 已恢复 {len(conv)} 条对话记录")
            self._input_history.refresh(self._conversation_log, self._user_message_index)
        except Exception as e:
            print(f"[WARN] 恢复对话失败: {e}")

    def _push_initial_status(self):
        """启动时推送初始状态到所有面板"""
        if self._agent:
            status = self._agent.get_status()
        else:
            status = {}
        
        provider = status.get("current_provider", "unknown")
        model = status.get("current_model", "")
        available = status.get("llm_available", False)
        running = status.get("running", False)
        archive_stats = status.get("archive_stats", {})
        session_id = status.get("session_start_time", "--")
        
        self._llm_current_provider = provider
        self._llm_current_model = model
        
        self._system_status.update_llm(available, provider, model)
        self._system_status.update_running(running)
        self._system_status.update_stats(archive_stats)
        self._system_status.update_session(session_id, len(self._conversation_log))
        self._llm_comm.update_connection(provider, model, "", available)
        self._input_history.refresh(self._conversation_log, self._user_message_index)

        if not available:
            msg = (
                "⚠️ **LLM 未就绪** — 未检测到可用的 AI 模型。\n\n"
                "请配置 API Key：编辑\n"
                "`~/Documents/LightBalance/secret_keys.json`\n\n"
                "或安装 **Ollama** 使用本地模型：\n"
                "1. `ollama pull llama3`\n"
                "2. `ollama serve`"
            )
            self._append_message("系统", msg)
            self._status_bar.showMessage("⚠️ LLM 未就绪", 0)

    def _run_llm_health_check(self):
        """启动 LLM 连通性检测（后台线程）"""
        if not self._agent:
            self._status_bar.showMessage("⚠️ LLM 未初始化，跳过连通性检查")
            return

        try:
            self._llm_comm.update_connection(
                self._llm_current_provider, self._llm_current_model,
                "正在检测连通性...", False
            )
        except RuntimeError:
            pass
        self._status_bar.showMessage("🔍 正在检测 LLM 连通性...")

        # 将线程存储为实例属性，以便在 closeEvent 中可以正确停止
        self._llm_health_worker = LLMHealthCheckWorker(self._agent)
        self._llm_health_worker.result_ready.connect(self._on_llm_health_check_result)
        self._llm_health_worker.start()

    def _on_llm_health_check_result(self, success: bool, message: str):
        """LLM 连通性检测结果处理"""
        try:
            if success:
                self._llm_available = True
                if hasattr(self, '_llm_comm') and self._llm_comm:
                    self._llm_comm.update_connection(
                        self._llm_current_provider, self._llm_current_model,
                        "已连接", True
                    )
                if hasattr(self, '_system_status') and self._system_status:
                    self._system_status.update_llm(True, self._llm_current_provider, self._llm_current_model)
                if hasattr(self, '_status_bar') and self._status_bar:
                    self._status_bar.showMessage(f"✅ {message}", 5000)
            else:
                self._llm_available = False
                if hasattr(self, '_llm_comm') and self._llm_comm:
                    self._llm_comm.update_connection(
                        self._llm_current_provider, self._llm_current_model,
                        f"连接失败: {message}", False
                    )
                if hasattr(self, '_system_status') and self._system_status:
                    self._system_status.update_llm(False, self._llm_current_provider, self._llm_current_model)
                if hasattr(self, '_status_bar') and self._status_bar:
                    self._status_bar.showMessage(f"❌ {message}", 0)
                if hasattr(self, '_conversation_log') and not any("LLM 连通性检测" in e.get("content", "") for e in self._conversation_log):
                    if hasattr(self, '_append_message'):
                        self._append_message("系统", f"⚠️ **LLM 连通性检测失败**\n\n{message}\n\n请检查 API Key 和网络连接后重启。")
        except RuntimeError:
            if _USE_GUARDIAN_EC:
                try:
                    from guardian.error_channel import EC
                    EC.emit_warning("chat_window", "LLM健康检查结果处理时发生 RuntimeError（可能是对象已销毁）")
                except ImportError:
                    pass
            else:
                log_warning("LLM健康检查结果处理时发生 RuntimeError（可能是对象已销毁）")
        except Exception as e:
            if _USE_GUARDIAN_EC:
                try:
                    from guardian.error_channel import EC
                    EC.emit_error("chat_window", f"LLM健康检查结果处理异常: {e}")
                except ImportError:
                    pass
            else:
                log_error(f"LLM健康检查结果处理异常: {e}")

    def _append_message_no_save(self, sender, content):
        """添加消息但不保存（用于恢复历史记录）"""
        font_size = self._config["font_size"]
        user_color = self._config["user_color"]
        user_text_color = self._config["user_text_color"]
        assistant_color = self._config["assistant_color"]
        assistant_text_color = self._config["assistant_text_color"]
        show_timestamp = self._config["show_timestamp"]
        show_avatars = self._config["show_avatars"]

        cursor = self._chat_history.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        msg_position = cursor.position()

        timestamp = datetime.now().strftime("%H:%M:%S")

        is_user = sender == "用户"
        bubble_color = user_color if is_user else assistant_color
        text_color = user_text_color if is_user else assistant_text_color

        header_parts = []
        if show_avatars:
            tag_color = "#03a9f4" if is_user else "#9c27b0"
            tag_text = f"[{sender}输入]" if is_user else f"[{sender}输出]"
            tag_html = (
                f'<span style="display:inline-block; padding:2px 8px; '
                f'background-color:{tag_color}; border-radius:4px; '
                f'font-size:11px; font-weight:bold; color:white;">'
                f'{tag_text}</span>'
            )
            header_parts.append(tag_html)
        
        if show_timestamp:
            ts_html = (
                f'<span style="color:#9e9e9e; font-size:{font_size-3}px; '
                f'vertical-align:middle; margin-left:8px;">{timestamp}</span>'
            )
            header_parts.append(ts_html)

        header_line = " ".join(header_parts)

        border_radius = "12px 12px 4px 12px" if is_user else "12px 12px 12px 4px"
        accent_color = "#03a9f4" if is_user else "#9c27b0"

        html = (
            f'<div style="margin-bottom:24px; margin-top:8px;">'
            f'  <div style="max-width:75%; display:inline-block; text-align:left;">'
            f'    <div style="margin-bottom:6px;">{header_line}</div>'
            f'    <table style="border-collapse:collapse; margin:0; padding:0;">'
            f'      <tr>'
            f'        <td style="width:5px; background-color:{accent_color}; '
            f'                   border-radius:{border_radius if is_user else "0 0 0 0"}; '
            f'                   padding:0; margin:0; vertical-align:top;"></td>'
            f'        <td style="background-color:{bubble_color}; color:{text_color}; '
            f'                   border-radius:{border_radius}; '
            f'                   padding:14px 18px; font-size:{font_size}px; line-height:1.6; '
            f'                   box-shadow:0 2px 8px rgba(0,0,0,0.1);">'
            f'          {render_content(content)}'
            f'        </td>'
            f'      </tr>'
            f'    </table>'
            f'  </div>'
            f'</div>'
        )

        cursor.insertHtml(html)
        cursor.insertBlock()
        fmt = QTextBlockFormat()
        fmt.setAlignment(Qt.AlignLeft)  # 双方都左对齐
        fmt.setTopMargin(8)
        fmt.setBottomMargin(8)
        cursor.setBlockFormat(fmt)
        self._chat_history.setTextCursor(cursor)

        if self._config["auto_scroll"]:
            self._chat_history.ensureCursorVisible()

        if is_user:
            self._user_message_positions.append(msg_position)
            self._user_message_index = len(self._user_message_positions)

    def closeEvent(self, event):
        self._save_dock_layout()
        self._save_conversation()
        
        # 停止聊天工作线程
        if hasattr(self, '_chat_worker') and self._chat_worker:
            self._chat_worker.stop()
            self._chat_worker.wait()
        
        # 停止 LLM 健康检查线程
        if hasattr(self, '_llm_health_worker') and self._llm_health_worker:
            self._llm_health_worker.quit()
            self._llm_health_worker.wait()
        
        # 停止时间同步线程
        if hasattr(self, '_time_sync_worker') and self._time_sync_worker:
            self._time_sync_worker.quit()
            self._time_sync_worker.wait()
        
        event.accept()


class PromptInspectorWidget(QWidget):
    """Prompt 审查面板——显示每次发给 LLM 的实际消息体"""

    def __init__(self):
        super().__init__()
        self._history = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        self._view = QTextEdit()
        self._view.setReadOnly(True)
        self._view.setStyleSheet("""
            QTextEdit {
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 11px;
                color: #333;
                background-color: #fafafa;
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                padding: 8px;
            }
        """)
        layout.addWidget(self._view)

    def show_prompt(self, messages):
        """显示一次 LLM 调用的完整消息体"""
        self._history.append(messages)
        lines = []
        for i, msg in enumerate(messages):
            role = msg.get("role", "?")
            content = msg.get("content", "")
            lines.append(f"{'─'*50}")
            lines.append(f"  [{i}] role: {role}")
            lines.append(f"{'─'*50}")
            for line in content.split("\n"):
                lines.append(f"  {line}")
            lines.append("")
        lines.append(f"{'='*50}")
        lines.append(f"  共 {len(messages)} 条消息 | 第 {len(self._history)} 次调用")
        lines.append(f"{'='*50}")
        self._view.setPlainText("\n".join(lines))
        self._view.verticalScrollBar().setValue(0)


class SystemStatusPanel(QWidget):
    """系统状态面板——数据流管道置顶 + 重要状态 + 闭环统计置底，内部滚动"""

    def __init__(self, pipeline_widget: FlowPipelineWidget):
        super().__init__()
        self._pipeline = pipeline_widget
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        layout.addWidget(scroll_area)

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(4, 4, 4, 4)
        scroll_layout.setSpacing(10)
        scroll_area.setWidget(scroll_content)

        # ── 1. 数据流管道（置顶，最重要的状态） ──
        scroll_layout.addWidget(self._pipeline)

        # ── 2. LLM 状态（重要） ──
        llm_group = QFrame()
        llm_group.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 12px;
                background-color: white;
            }
        """)
        llm_layout = QVBoxLayout(llm_group)
        llm_title = QLabel("<b>🤖 LLM 状态</b>")
        llm_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        llm_layout.addWidget(llm_title)

        self._llm_status = QLabel("未连接")
        self._llm_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #f44336;")
        llm_layout.addWidget(self._llm_status)

        self._llm_provider = QLabel("")
        self._llm_provider.setStyleSheet("font-size: 11px; color: #757575;")
        llm_layout.addWidget(self._llm_provider)

        self._llm_model = QLabel("")
        self._llm_model.setStyleSheet("font-size: 11px; color: #757575;")
        llm_layout.addWidget(self._llm_model)

        scroll_layout.addWidget(llm_group)

        # ── 3. 运行状态（重要） ──
        run_group = QFrame()
        run_group.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 12px;
                background-color: white;
            }
        """)
        run_layout = QVBoxLayout(run_group)
        run_title = QLabel("<b>⚡ 运行状态</b>")
        run_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        run_layout.addWidget(run_title)

        self._run_status = QLabel("空闲")
        self._run_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #4caf50;")
        run_layout.addWidget(self._run_status)

        scroll_layout.addWidget(run_group)

        # ── 4. 系统信息（一般重要） ──
        info_group = QFrame()
        info_group.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 12px;
                background-color: white;
            }
        """)
        info_layout = QVBoxLayout(info_group)
        info_title = QLabel("<b>📊 系统信息</b>")
        info_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        info_layout.addWidget(info_title)

        self._session_label = QLabel("会话: --")
        self._session_label.setStyleSheet("font-size: 11px; color: #757575;")
        info_layout.addWidget(self._session_label)

        self._conv_count_label = QLabel("对话数: 0")
        self._conv_count_label.setStyleSheet("font-size: 11px; color: #757575;")
        info_layout.addWidget(self._conv_count_label)

        scroll_layout.addWidget(info_group)

        # ── 5. 闭环统计（置底，相对不重要的状态） ──
        stats_group = QFrame()
        stats_group.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 12px;
                background-color: white;
            }
        """)
        stats_layout = QVBoxLayout(stats_group)
        stats_title = QLabel("<b>🔄 闭环统计</b>")
        stats_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 8px;")
        stats_layout.addWidget(stats_title)

        self._stat_items = [
            ("total", "总闭环数", "#333"),
            ("completed", "已完成", "#4caf50"),
            ("interrupted", "中断", "#f44336"),
            ("pending", "待处理", "#ff9800"),
        ]
        self._stat_labels = {}
        for key, name, color in self._stat_items:
            h_layout = QHBoxLayout()
            label = QLabel(name)
            label.setStyleSheet("font-size: 12px; color: #666;")
            h_layout.addWidget(label)
            value = QLabel("0")
            value.setStyleSheet(f"font-size: 16px; font-weight: 600; color: {color};")
            h_layout.addWidget(value)
            h_layout.addStretch()
            stats_layout.addLayout(h_layout)
            self._stat_labels[key] = value

        stats_layout.addSpacing(8)

        progress_label = QLabel("完成率")
        progress_label.setStyleSheet("font-size: 12px; color: #666;")
        stats_layout.addWidget(progress_label)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setStyleSheet("""
            QProgressBar {
                border: 1px solid #e0e0e0;
                border-radius: 6px;
                height: 8px;
                background-color: #f5f5f5;
            }
            QProgressBar::chunk {
                background-color: #4caf50;
                border-radius: 6px;
            }
        """)
        stats_layout.addWidget(self._progress)

        self._progress_value = QLabel("0%")
        self._progress_value.setStyleSheet("font-size: 11px; color: #666;")
        stats_layout.addWidget(self._progress_value)

        scroll_layout.addWidget(stats_group)
        scroll_layout.addStretch()

    def update_llm(self, available: bool, provider: str, model: str = ""):
        if available:
            self._llm_status.setText("已连接 ✓")
            self._llm_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #4caf50;")
        else:
            self._llm_status.setText("未连接")
            self._llm_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #f44336;")
        self._llm_provider.setText(f"Provider: {provider}")
        self._llm_model.setText(f"Model: {model}" if model else "")

    def update_running(self, running: bool):
        if running:
            self._run_status.setText("运行中")
            self._run_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #ff9800;")
        else:
            self._run_status.setText("空闲")
            self._run_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #4caf50;")

    def update_stats(self, stats: dict):
        total = stats.get("total_loops", 0)
        completed = stats.get("completed", 0)
        interrupted = stats.get("interrupted", 0)
        pending = stats.get("pending_tasks", 0)

        self._stat_labels["total"].setText(str(total))
        self._stat_labels["completed"].setText(str(completed))
        self._stat_labels["interrupted"].setText(str(interrupted))
        self._stat_labels["pending"].setText(str(pending))

        if total > 0:
            rate = int((completed / total) * 100)
            self._progress.setValue(rate)
            self._progress_value.setText(f"{rate}%")
        else:
            self._progress.setValue(0)
            self._progress_value.setText("0%")

    def update_session(self, session_id: str, conv_count: int):
        self._session_label.setText(f"会话: {session_id}")
        self._conv_count_label.setText(f"对话数: {conv_count}")


class LLMCommunicationWidget(QWidget):
    """LLM 通信数据动态展示面板"""

    def __init__(self):
        super().__init__()
        self._connections = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        layout.addWidget(scroll)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        scroll_layout = QVBoxLayout(content)
        scroll_layout.setContentsMargins(4, 4, 4, 4)
        scroll_layout.setSpacing(10)
        scroll.setWidget(content)

        # ── 当前连接 ──
        conn_group = QFrame()
        conn_group.setStyleSheet("""
            QFrame { border: 1px solid #e0e0e0; border-radius: 8px; padding: 12px; background-color: white; }
        """)
        conn_layout = QVBoxLayout(conn_group)
        conn_title = QLabel("<b>🔗 当前连接</b>")
        conn_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        conn_layout.addWidget(conn_title)

        self._conn_provider = QLabel("Provider: --")
        self._conn_provider.setStyleSheet("font-size: 12px; color: #555;")
        conn_layout.addWidget(self._conn_provider)

        self._conn_model = QLabel("Model: --")
        self._conn_model.setStyleSheet("font-size: 12px; color: #555;")
        conn_layout.addWidget(self._conn_model)

        self._conn_address = QLabel("Address: --")
        self._conn_address.setStyleSheet("font-size: 12px; color: #555;")
        conn_layout.addWidget(self._conn_address)

        self._conn_status = QLabel("状态: 未连接")
        self._conn_status.setStyleSheet("font-size: 12px; font-weight: 600; color: #f44336;")
        conn_layout.addWidget(self._conn_status)

        scroll_layout.addWidget(conn_group)

        # ── 多 LLM 连接列表（将来支持） ──
        multi_group = QFrame()
        multi_group.setStyleSheet("""
            QFrame { border: 1px solid #e0e0e0; border-radius: 8px; padding: 12px; background-color: white; }
        """)
        multi_layout = QVBoxLayout(multi_group)
        multi_title = QLabel("<b>📡 连接列表</b>")
        multi_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        multi_layout.addWidget(multi_title)

        self._conn_tree = QTreeWidget()
        self._conn_tree.setHeaderLabels(["提供商", "模型", "状态"])
        self._conn_tree.setColumnWidth(0, 70)
        self._conn_tree.setColumnWidth(1, 100)
        self._conn_tree.setRootIsDecorated(False)
        self._conn_tree.setStyleSheet("""
            QTreeWidget {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                font-size: 11px;
                color: #333;
                background-color: #fafafa;
            }
            QTreeWidget::item { padding: 4px 0; }
        """)
        self._conn_tree.setFixedHeight(80)
        multi_layout.addWidget(self._conn_tree)

        scroll_layout.addWidget(multi_group)

        # ── 发送数据 ──
        sent_group = QFrame()
        sent_group.setStyleSheet("""
            QFrame { border: 1px solid #e0e0e0; border-radius: 8px; padding: 12px; background-color: white; }
        """)
        sent_layout = QVBoxLayout(sent_group)
        sent_title = QLabel("<b>📤 发送数据</b>")
        sent_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        sent_layout.addWidget(sent_title)

        sent_stats = QHBoxLayout()
        self._sent_count = QLabel("0 条")
        self._sent_count.setStyleSheet("font-size: 12px; color: #555; font-weight: 600;")
        sent_stats.addWidget(self._sent_count)
        self._sent_bytes = QLabel("0 B")
        self._sent_bytes.setStyleSheet("font-size: 12px; color: #757575;")
        sent_stats.addWidget(self._sent_bytes)
        sent_stats.addStretch()
        sent_layout.addLayout(sent_stats)

        self._sent_preview = QLabel("暂无发送记录")
        self._sent_preview.setWordWrap(True)
        self._sent_preview.setStyleSheet("""
            font-size: 11px; color: #888; background-color: #f5f5f5;
            border-radius: 4px; padding: 8px;
        """)
        self._sent_preview.setMaximumHeight(60)
        sent_layout.addWidget(self._sent_preview)

        scroll_layout.addWidget(sent_group)

        # ── 接收数据 ──
        recv_group = QFrame()
        recv_group.setStyleSheet("""
            QFrame { border: 1px solid #e0e0e0; border-radius: 8px; padding: 12px; background-color: white; }
        """)
        recv_layout = QVBoxLayout(recv_group)
        recv_title = QLabel("<b>📥 接收数据</b>")
        recv_title.setStyleSheet("font-size: 13px; color: #333; margin-bottom: 6px;")
        recv_layout.addWidget(recv_title)

        recv_stats = QHBoxLayout()
        self._recv_count = QLabel("0 条")
        self._recv_count.setStyleSheet("font-size: 12px; color: #555; font-weight: 600;")
        recv_stats.addWidget(self._recv_count)
        self._recv_bytes = QLabel("0 B")
        self._recv_bytes.setStyleSheet("font-size: 12px; color: #757575;")
        recv_stats.addWidget(self._recv_bytes)
        recv_stats.addStretch()
        recv_layout.addLayout(recv_stats)

        self._recv_preview = QLabel("暂无接收记录")
        self._recv_preview.setWordWrap(True)
        self._recv_preview.setStyleSheet("""
            font-size: 11px; color: #888; background-color: #f5f5f5;
            border-radius: 4px; padding: 8px;
        """)
        self._recv_preview.setMaximumHeight(60)
        recv_layout.addWidget(self._recv_preview)

        scroll_layout.addWidget(recv_group)
        scroll_layout.addStretch()

    def update_connection(self, provider: str, model: str, address: str, available: bool):
        try:
            self._conn_provider.setText(f"Provider: {provider or '--'}")
            self._conn_model.setText(f"Model: {model or '--'}")
            self._conn_address.setText(f"Address: {address or '--'}")
            if available:
                self._conn_status.setText("状态: 已连接")
                self._conn_status.setStyleSheet("font-size: 12px; font-weight: 600; color: #4caf50;")
            else:
                self._conn_status.setText("状态: 未连接")
                self._conn_status.setStyleSheet("font-size: 12px; font-weight: 600; color: #f44336;")

            found = False
            for i in range(self._conn_tree.topLevelItemCount()):
                item = self._conn_tree.topLevelItem(i)
                if item and item.text(0) == provider:
                    item.setText(1, model)
                    item.setText(2, "已连接" if available else "未连接")
                    found = True
                    break
            if not found:
                item = QTreeWidgetItem(self._conn_tree)
                item.setText(0, provider or "--")
                item.setText(1, model or "--")
                item.setText(2, "已连接" if available else "未连接")
        except RuntimeError:
            pass

    def update_data_stats(self, sent_count: int, sent_bytes: int, sent_preview: str,
                          recv_count: int, recv_bytes: int, recv_preview: str):
        try:
            self._sent_count.setText(f"{sent_count} 条")
            self._sent_bytes.setText(format_bytes(sent_bytes))
            self._sent_preview.setText(sent_preview or "暂无发送记录")

            self._recv_count.setText(f"{recv_count} 条")
            self._recv_bytes.setText(format_bytes(recv_bytes))
            self._recv_preview.setText(recv_preview or "暂无接收记录")
        except RuntimeError:
            pass


class InputHistoryWidget(QWidget):
    """输入历史面板——显示用户输入历史，点击快速定位消息位置，支持多选复制"""

    message_clicked = Signal(int)

    def __init__(self):
        super().__init__()
        self._message_items = []
        self._conversation_log = []  # 保存完整对话日志
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        # 工具栏
        toolbar = QHBoxLayout()
        
        self._select_btn = QToolButton()
        self._select_btn.setText("📋 复制选中")
        self._select_btn.setStyleSheet("""
            QToolButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: bold;
            }
            QToolButton:hover {
                background-color: #1976D2;
            }
            QToolButton:disabled {
                background-color: #bdbdbd;
            }
        """)
        self._select_btn.clicked.connect(self._copy_selected)
        self._select_btn.setEnabled(False)
        toolbar.addWidget(self._select_btn)
        
        toolbar.addStretch()
        layout.addLayout(toolbar)

        # 历史列表
        self._list = QListWidget()
        self._list.setStyleSheet("""
            QListWidget {
                border: 1px solid #e0e0e0;
                border-radius: 6px;
                background-color: white;
                font-size: 12px;
                color: #333;
            }
            QListWidget::item {
                padding: 8px 12px;
                border-bottom: 1px solid #f0f0f0;
            }
            QListWidget::item:hover {
                background-color: #f0f7ff;
            }
            QListWidget::item:selected {
                background-color: #e3f2fd;
                color: #1565c0;
            }
        """)
        self._list.itemClicked.connect(self._on_item_clicked)
        self._list.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self._list)

    def refresh(self, conversation_log: list, current_user_msg_count: int):
        self._list.clear()
        self._message_items.clear()
        self._conversation_log = conversation_log.copy()  # 保存完整对话日志

        user_msgs = []
        user_indices = []  # 记录用户消息在完整日志中的索引
        for i, entry in enumerate(conversation_log):
            if entry.get("role") == "user":
                user_msgs.append((len(user_msgs), entry))
                user_indices.append(i)

        for msg_index, entry in user_msgs:
            content = entry.get("content", "")
            timestamp = entry.get("timestamp", "")
            preview = content[:60] + "..." if len(content) > 60 else content
            display = f"[{timestamp}] {preview}"
            
            item = QListWidgetItem(display)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, msg_index)
            item.setData(Qt.UserRole + 1, content)  # 存储完整内容
            item.setData(Qt.UserRole + 2, user_indices[msg_index])  # 存储在完整日志中的索引
            self._list.addItem(item)
            self._message_items.append(item)

        if self._list.count() > 0:
            self._list.scrollToBottom()

    def _on_item_clicked(self, item):
        """单击事件 - 定位对话记录位置"""
        msg_index = item.data(Qt.UserRole)
        if msg_index is not None:
            self.message_clicked.emit(int(msg_index))

    def _on_item_changed(self, item):
        # 更新选中按钮状态
        has_checked = any(i.checkState() == Qt.Checked for i in self._message_items)
        self._select_btn.setEnabled(has_checked)

    def _copy_selected(self):
        """复制选中的对话内容（包含完整对话）为 Markdown 格式到剪贴板"""
        selected_items = [i for i in self._message_items if i.checkState() == Qt.Checked]
        
        if not selected_items:
            return
        
        # 生成 Markdown 格式内容
        md_lines = []
        md_lines.append("# 对话记录")
        md_lines.append("")
        md_lines.append(f"**导出时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        md_lines.append(f"**选中对话数**: {len(selected_items)}")
        md_lines.append("")
        md_lines.append("---")
        md_lines.append("")
        
        for idx, item in enumerate(selected_items, 1):
            # 获取用户消息内容和时间
            user_content = item.data(Qt.UserRole + 1)
            timestamp = item.text().split("]")[0].strip("[") if "]" in item.text() else ""
            log_index = item.data(Qt.UserRole + 2)  # 在完整日志中的索引
            
            md_lines.append(f"## {idx}. 对话")
            if timestamp:
                md_lines.append(f"**时间**: {timestamp}")
            md_lines.append("")
            
            # 添加用户输入
            md_lines.append("**👤 用户:**")
            md_lines.append(user_content)
            md_lines.append("")
            
            # 查找并添加AI输出（用户消息后面的非用户消息）
            ai_response = self._find_ai_response(log_index)
            if ai_response:
                md_lines.append("**🤖 衡天:**")
                md_lines.append(ai_response)
                md_lines.append("")
            
            md_lines.append("---")
            md_lines.append("")
        
        md_text = "\n".join(md_lines)
        
        # 复制到剪贴板
        clipboard = QApplication.clipboard()
        clipboard.setText(md_text)
        
        # 显示提示
        self._select_btn.setText(f"✅ 已复制 {len(selected_items)} 条")
        QTimer.singleShot(2000, lambda: self._select_btn.setText("📋 复制选中"))
    
    def _find_ai_response(self, user_log_index: int) -> str:
        """查找用户消息后面的AI响应"""
        # 从用户消息的下一条开始查找
        responses = []
        for i in range(user_log_index + 1, len(self._conversation_log)):
            entry = self._conversation_log[i]
            role = entry.get("role", "")
            # 遇到下一个用户消息或系统消息停止
            if role == "user" or role == "system":
                break
            # 收集AI响应和工具输出
            content = entry.get("content", "")
            if content:
                responses.append(content)
        
        return "\n\n".join(responses)


def format_bytes(n: int) -> str:
    """将字节数格式化为可读形式"""
    if n < 1024:
        return f"{n} B"
    elif n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    else:
        return f"{n / (1024 * 1024):.1f} MB"


def run():
    # 修复 Qt DPI 问题 - 在创建 QApplication 之前设置环境变量
    os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
    os.environ['QT_SCALE_FACTOR'] = '1'
    
    if _USE_GUARDIAN_EC:
        try:
            from guardian.error_channel import EC
            EC.emit_info("chat_window", "启动聊天窗口...")
        except ImportError:
            pass
    else:
        log_info("启动聊天窗口...")
    
    try:
        app = QApplication(sys.argv)
        # 设置高 DPI 兼容性属性 - 禁用高 DPI 缩放以避免权限问题
        app.setAttribute(Qt.ApplicationAttribute.AA_DisableHighDpiScaling, True)
        app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
        app.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QWidget {
                font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            }
            QSplitter::handle {
                background-color: #e0e0e0;
                width: 4px;
            }
            QTabWidget::pane {
                border: none;
            }
            QTabBar::tab {
                padding: 8px 16px;
                margin-right: 4px;
                border-radius: 4px 4px 0 0;
                background-color: #e8e8e8;
            }
            QTabBar::tab:selected {
                background-color: white;
                border-bottom: 2px solid #9c27b0;
            }
            QToolButton {
                padding: 6px;
                border: none;
                background-color: transparent;
            }
            QToolButton:hover {
                background-color: #e8e8e8;
                border-radius: 4px;
            }
        """)
        
        window = ChatWindow()
        window.show()
        
        if _USE_GUARDIAN_EC:
            try:
                from guardian.error_channel import EC
                EC.emit_info("chat_window", "聊天窗口已显示")
            except ImportError:
                pass
        else:
            log_info("聊天窗口已显示")
        
        ret = app.exec()
        
        if _USE_GUARDIAN_EC:
            try:
                from guardian.error_channel import EC
                EC.emit_info("chat_window", f"聊天窗口退出，返回码: {ret}")
            except ImportError:
                pass
        else:
            log_info(f"聊天窗口退出，返回码: {ret}")
        
        return ret
        
    except Exception as e:
        error_msg = f"聊天窗口启动失败: {e}"
        error_detail = tb_mod.format_exc()
        
        if _USE_GUARDIAN_EC:
            try:
                from guardian.error_channel import EC
                EC.emit_error("chat_window", error_msg, error_detail)
            except ImportError:
                pass
        else:
            log_error(error_msg, error_detail)
        
        return 1


if __name__ == "__main__":
    run()
