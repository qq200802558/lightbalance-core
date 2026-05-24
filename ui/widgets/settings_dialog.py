"""Plaw - 设置对话框"""

import json
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QComboBox, QPlainTextEdit,
    QSpinBox, QLabel, QDialogButtonBox,
)
from PySide6.QtCore import Qt

from config import save_config

PROVIDER_MAP = {
    "deepseek": {
        "label": "DeepSeek",
        "key_field": "deepseek_api_key",
        "model_field": "deepseek_model",
        "default_model": "deepseek-chat",
    },
    "qwen": {
        "label": "通义千问",
        "key_field": "qwen_api_key",
        "model_field": "qwen_model",
        "default_model": "qwen-plus",
    },
    "glm": {
        "label": "智谱 GLM",
        "key_field": "glm_api_key",
        "model_field": "glm_model",
        "default_model": "glm-4-plus",
    },
}

MODEL_PRESETS = {
    "deepseek": ["deepseek-chat", "deepseek-reasoner"],
    "qwen": ["qwen-plus", "qwen-max", "qwen-turbo"],
    "glm": ["glm-4-plus", "glm-4-flash", "glm-4-air"],
}


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg.copy()
        self.setWindowTitle("⚙️ 设置")
        self.setMinimumWidth(520)
        self.setMinimumHeight(420)
        self._setup_ui()
        self._on_provider_changed(self.provider.currentIndex())

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight)

        # Provider
        self.provider = QComboBox()
        for k, v in PROVIDER_MAP.items():
            self.provider.addItem(v["label"], k)
        current = self.cfg.get("llm_provider", "deepseek")
        idx = self.provider.findData(current)
        if idx >= 0:
            self.provider.setCurrentIndex(idx)
        self.provider.currentIndexChanged.connect(self._on_provider_changed)
        form.addRow("AI 模型:", self.provider)

        # API Key
        self.api_key = QPlainTextEdit()
        self.api_key.setMaximumHeight(36)
        self.api_key.setPlaceholderText("输入 API Key…")
        self.api_key.setStyleSheet(
            "QPlainTextEdit { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:6px; }"
        )
        form.addRow("API Key:", self.api_key)

        # 模型名称
        self.model_name = QComboBox()
        self.model_name.setEditable(True)
        self.model_name.setStyleSheet(
            "QComboBox { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:4px; }"
        )
        form.addRow("模型:", self.model_name)

        # 最大工具轮数
        self.max_rounds = QSpinBox()
        self.max_rounds.setRange(1, 50)
        self.max_rounds.setValue(self.cfg.get("max_tool_rounds", 10))
        self.max_rounds.setStyleSheet(
            "QSpinBox { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:4px; }"
        )
        form.addRow("最大工具调用轮数:", self.max_rounds)

        layout.addLayout(form)

        # System Prompt
        sys_label = QLabel("系统提示词 (System Prompt)：")
        sys_label.setStyleSheet("color:#a6e3a1; font-weight:bold;")
        layout.addWidget(sys_label)

        self.system_prompt = QPlainTextEdit()
        self.system_prompt.setPlainText(self.cfg.get("system_prompt", ""))
        self.system_prompt.setMinimumHeight(80)
        self.system_prompt.setStyleSheet(
            "QPlainTextEdit { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:8px; "
            "font-size:12px; }"
        )
        layout.addWidget(self.system_prompt)

        # Buttons
        btns = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        btns.accepted.connect(self._on_ok)
        btns.rejected.connect(self.reject)
        btns.setStyleSheet(
            "QPushButton { background:#313244; color:#cdd6f4; "
            "border:1px solid #45475a; border-radius:4px; padding:6px 20px; }"
            "QPushButton:hover { background:#45475a; }"
        )
        layout.addWidget(btns)

    def _on_provider_changed(self, idx):
        provider_key = self.provider.itemData(idx)
        info = PROVIDER_MAP.get(provider_key, PROVIDER_MAP["deepseek"])
        existing_key = self.cfg.get(info["key_field"], "")
        existing_model = self.cfg.get(info["model_field"], info["default_model"])

        self.api_key.setPlainText(existing_key)
        self.model_name.clear()
        presets = MODEL_PRESETS.get(provider_key, [info["default_model"]])
        for m in presets:
            self.model_name.addItem(m)
        if existing_model and existing_model not in presets:
            self.model_name.setEditText(existing_model)
        else:
            idx = self.model_name.findText(existing_model)
            if idx >= 0:
                self.model_name.setCurrentIndex(idx)

    def _on_ok(self):
        provider_key = self.provider.itemData(self.provider.currentIndex())
        self.cfg["llm_provider"] = provider_key
        info = PROVIDER_MAP.get(provider_key, PROVIDER_MAP["deepseek"])
        self.cfg[info["key_field"]] = self.api_key.toPlainText().strip()
        self.cfg[info["model_field"]] = self.model_name.currentText().strip()
        self.cfg["max_tool_rounds"] = self.max_rounds.value()
        self.cfg["system_prompt"] = self.system_prompt.toPlainText().strip()
        save_config(self.cfg)
        self.accept()

    def get_config(self):
        return self.cfg
