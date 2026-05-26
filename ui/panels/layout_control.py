"""布局控制面板 - 提供灵活的面板布局管理功能"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QPushButton, QLabel, QComboBox, QSpinBox,
    QListWidget, QListWidgetItem, QCheckBox,
    QToolButton, QSizePolicy, QGridLayout
)
from PySide6.QtCore import Qt, Signal


class LayoutControlPanel(QWidget):
    """布局控制面板 - 允许用户自由设置停靠面板的布局"""
    
    layout_changed = Signal(str)  # 布局模式改变
    panel_toggled = Signal(str, bool)  # 面板显示/隐藏
    panel_order_changed = Signal(list)  # 面板顺序改变
    panel_width_changed = Signal(str, int)  # 面板宽度改变
    area_toggled = Signal(str, bool)  # 区域显示/隐藏
    preset_selected = Signal(str)  # 预设布局选择
    show_guides_changed = Signal(bool)  # 虚线显示开关
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._dock_info = {}  # 存储面板信息
        self._setup_ui()
        
    def _setup_ui(self):
        """设置界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        
        # ── 布局模式选择 ──
        mode_group = QGroupBox("布局模式")
        mode_layout = QVBoxLayout(mode_group)
        
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["纵向排列", "横向排列", "混合排列"])
        self._mode_combo.currentTextChanged.connect(self._on_mode_changed)
        mode_layout.addWidget(self._mode_combo)
        
        # 快速切换按钮
        btn_layout = QHBoxLayout()
        self._vertical_btn = QPushButton("📐")
        self._vertical_btn.setToolTip("纵向排列")
        self._vertical_btn.clicked.connect(lambda: self._mode_combo.setCurrentText("纵向排列"))
        self._horizontal_btn = QPushButton("📏")
        self._horizontal_btn.setToolTip("横向排列")
        self._horizontal_btn.clicked.connect(lambda: self._mode_combo.setCurrentText("横向排列"))
        self._mixed_btn = QPushButton("🔀")
        self._mixed_btn.setToolTip("混合排列")
        self._mixed_btn.clicked.connect(lambda: self._mode_combo.setCurrentText("混合排列"))
        
        self._vertical_btn.setFixedSize(32, 32)
        self._horizontal_btn.setFixedSize(32, 32)
        self._mixed_btn.setFixedSize(32, 32)
        
        btn_layout.addWidget(self._vertical_btn)
        btn_layout.addWidget(self._horizontal_btn)
        btn_layout.addWidget(self._mixed_btn)
        btn_layout.addStretch()
        mode_layout.addLayout(btn_layout)
        
        layout.addWidget(mode_group)
        
        # ── 停靠区域控制 ──
        area_group = QGroupBox("停靠区域")
        area_layout = QGridLayout(area_group)
        
        # 区域配置
        self._area_checkboxes = {}
        areas = [
            ("top", "🔝 顶部"),
            ("left", "⬅️ 左侧"),
            ("center", "⚙️ 中央"),
            ("right", "➡️ 右侧"),
            ("bottom", "🔻 底部"),
        ]
        
        for i, (key, label) in enumerate(areas):
            checkbox = QCheckBox(label)
            checkbox.setChecked(True)
            checkbox.stateChanged.connect(lambda state, k=key: self._on_area_toggled(k, state == Qt.Checked))
            self._area_checkboxes[key] = checkbox
            row = i // 2
            col = i % 2
            area_layout.addWidget(checkbox, row, col)
        
        layout.addWidget(area_group)
        
        # ── 面板列表 ──
        panel_group = QGroupBox("面板列表")
        panel_layout = QVBoxLayout(panel_group)
        
        self._panel_list = QListWidget()
        self._panel_list.setSelectionMode(QListWidget.SingleSelection)
        self._panel_list.setDragDropMode(QListWidget.InternalMove)
        self._panel_list.setMinimumHeight(150)
        panel_layout.addWidget(self._panel_list)
        
        # 面板操作按钮
        btn_panel_layout = QHBoxLayout()
        
        self._up_btn = QToolButton()
        self._up_btn.setText("↑")
        self._up_btn.clicked.connect(self._move_up)
        
        self._down_btn = QToolButton()
        self._down_btn.setText("↓")
        self._down_btn.clicked.connect(self._move_down)
        
        self._toggle_btn = QToolButton()
        self._toggle_btn.setText("✓/✕")
        self._toggle_btn.clicked.connect(self._toggle_selected)
        
        btn_panel_layout.addWidget(self._up_btn)
        btn_panel_layout.addWidget(self._down_btn)
        btn_panel_layout.addWidget(self._toggle_btn)
        btn_panel_layout.addStretch()
        
        panel_layout.addLayout(btn_panel_layout)
        
        layout.addWidget(panel_group)
        
        # ── 面板宽度设置 ──
        width_group = QGroupBox("面板宽度")
        width_layout = QHBoxLayout(width_group)
        
        width_layout.addWidget(QLabel("宽度:"))
        self._width_spin = QSpinBox()
        self._width_spin.setRange(100, 1200)
        self._width_spin.setValue(300)
        self._width_spin.setSuffix(" px")
        width_layout.addWidget(self._width_spin)
        
        self._apply_width_btn = QPushButton("应用")
        self._apply_width_btn.clicked.connect(self._apply_width)
        width_layout.addWidget(self._apply_width_btn)
        
        layout.addWidget(width_group)
        
        # ── 预设布局 ──
        preset_group = QGroupBox("预设布局")
        preset_layout = QVBoxLayout(preset_group)
        
        # 预设方案
        presets = [
            ("classic", "🏛️ 经典三栏"),
            ("minimal", "🎨 极简模式"),
            ("developer", "💻 开发模式"),
            ("fullscreen", "🖥️ 全屏模式"),
            ("wide", "📺 宽屏模式"),
            ("custom", "⚙️ 自定义"),
        ]
        
        self._preset_buttons = {}
        btn_row1 = QHBoxLayout()
        btn_row2 = QHBoxLayout()
        
        for i, (key, label) in enumerate(presets):
            btn = QPushButton(label)
            btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            btn.clicked.connect(lambda _, k=key: self._on_preset_selected(k))
            self._preset_buttons[key] = btn
            if i < 3:
                btn_row1.addWidget(btn)
            else:
                btn_row2.addWidget(btn)
        
        btn_row1.addStretch()
        btn_row2.addStretch()
        preset_layout.addLayout(btn_row1)
        preset_layout.addLayout(btn_row2)
        
        layout.addWidget(preset_group)
        
        # ── 布局辅助设置 ──
        guide_group = QGroupBox("布局辅助")
        guide_layout = QHBoxLayout(guide_group)
        
        self._show_guides_checkbox = QCheckBox("显示布局虚线")
        self._show_guides_checkbox.setChecked(False)
        self._show_guides_checkbox.stateChanged.connect(lambda state: self.show_guides_changed.emit(state == Qt.Checked))
        guide_layout.addWidget(self._show_guides_checkbox)
        
        guide_layout.addStretch()
        layout.addWidget(guide_group)
        
        # ── 重置布局 ──
        reset_layout = QHBoxLayout()
        self._reset_btn = QPushButton("🔄 重置布局")
        self._reset_btn.clicked.connect(self._reset_layout)
        reset_layout.addWidget(self._reset_btn)
        reset_layout.addStretch()
        layout.addLayout(reset_layout)
        
        layout.addStretch()
        
    def set_dock_info(self, dock_info: dict):
        """设置面板信息"""
        self._dock_info = dock_info
        self._update_panel_list()
        
    def _update_panel_list(self):
        """更新面板列表"""
        self._panel_list.clear()
        for key, info in self._dock_info.items():
            item = QListWidgetItem(info.get("label", key))
            item.setData(Qt.UserRole, key)
            item.setCheckState(Qt.Checked if info.get("visible", True) else Qt.Unchecked)
            self._panel_list.addItem(item)
            
    def _on_mode_changed(self, mode):
        """布局模式改变"""
        mode_code = {
            "纵向排列": "vertical",
            "横向排列": "horizontal", 
            "混合排列": "mixed"
        }.get(mode, "vertical")
        self.layout_changed.emit(mode_code)
        
    def _on_area_toggled(self, area_key: str, enabled: bool):
        """区域显示/隐藏切换"""
        self.area_toggled.emit(area_key, enabled)
        
    def _on_preset_selected(self, preset_key: str):
        """预设布局选择"""
        self.preset_selected.emit(preset_key)
        
    def _move_up(self):
        """上移选中项"""
        current_row = self._panel_list.currentRow()
        if current_row > 0:
            item = self._panel_list.takeItem(current_row)
            self._panel_list.insertItem(current_row - 1, item)
            self._panel_list.setCurrentRow(current_row - 1)
            self._emit_order_changed()
            
    def _move_down(self):
        """下移选中项"""
        current_row = self._panel_list.currentRow()
        if current_row < self._panel_list.count() - 1:
            item = self._panel_list.takeItem(current_row)
            self._panel_list.insertItem(current_row + 1, item)
            self._panel_list.setCurrentRow(current_row + 1)
            self._emit_order_changed()
            
    def _toggle_selected(self):
        """切换选中项的状态"""
        item = self._panel_list.currentItem()
        if item:
            key = item.data(Qt.UserRole)
            new_state = Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
            item.setCheckState(new_state)
            self.panel_toggled.emit(key, new_state == Qt.Checked)
            
    def _emit_order_changed(self):
        """发射面板顺序改变信号"""
        order = []
        for i in range(self._panel_list.count()):
            item = self._panel_list.item(i)
            order.append(item.data(Qt.UserRole))
        self.panel_order_changed.emit(order)
        
    def _apply_width(self):
        """应用宽度设置"""
        width = self._width_spin.value()
        for i in range(self._panel_list.count()):
            item = self._panel_list.item(i)
            key = item.data(Qt.UserRole)
            self.panel_width_changed.emit(key, width)
            
    def _apply_preset(self, widths):
        """应用预设宽度"""
        for i, width in enumerate(widths):
            if i < self._panel_list.count():
                item = self._panel_list.item(i)
                key = item.data(Qt.UserRole)
                self.panel_width_changed.emit(key, width)
            
    def _reset_layout(self):
        """重置布局"""
        # 重置面板列表
        for i in range(self._panel_list.count()):
            item = self._panel_list.item(i)
            item.setCheckState(Qt.Checked)
            key = item.data(Qt.UserRole)
            self.panel_toggled.emit(key, True)
        
        # 重置区域选择
        for checkbox in self._area_checkboxes.values():
            checkbox.setChecked(True)
            key = next(k for k, v in self._area_checkboxes.items() if v == checkbox)
            self.area_toggled.emit(key, True)
        
        # 重置布局模式
        self._mode_combo.setCurrentText("纵向排列")
        self.layout_changed.emit("vertical")
        
        # 重置虚线显示
        self._show_guides_checkbox.setChecked(False)
        self.show_guides_changed.emit(False)
        
    def set_mode(self, mode: str):
        """设置布局模式"""
        mode_text = {
            "vertical": "纵向排列",
            "horizontal": "横向排列",
            "mixed": "混合排列"
        }.get(mode, "纵向排列")
        self._mode_combo.setCurrentText(mode_text)