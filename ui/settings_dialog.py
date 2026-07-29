from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QFormLayout,
    QMessageBox,
    QComboBox,
    QGroupBox,
    QScrollArea,
    QFrame,
    QWidget,
)
from PyQt6.QtCore import Qt


PROVIDER_LIST = [
    ("openrouter", "OpenRouter", "sk-or-...", "google/gemma-4-26b-a4b-it:free"),
    ("groq", "Groq", "gsk_...", "llama-3.1-70b-versatile"),
    ("gemini", "Gemini (Google)", "AIza...", "gemini-2.0-flash"),
    ("openai", "OpenAI", "sk-...", "gpt-4o-mini"),
    ("deepseek", "DeepSeek", "sk-...", "deepseek-chat"),
    ("qwen", "Qwen (Alibaba)", "sk-...", "qwen-plus"),
]


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(580)
        self.setMinimumHeight(600)
        self._api_inputs = {}
        self._model_inputs = {}
        self._init_ui()
        self._load_settings()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(10)

        theme_group = QGroupBox("Theme")
        theme_layout = QFormLayout(theme_group)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        theme_layout.addRow("Tema:", self.theme_combo)
        layout.addWidget(theme_group)

        provider_group = QGroupBox("Default Provider")
        provider_layout = QFormLayout(provider_group)
        self.provider_combo = QComboBox()
        for key, name, _, _ in PROVIDER_LIST:
            self.provider_combo.addItem(name, key)
        provider_layout.addRow("Gunakan:", self.provider_combo)
        layout.addWidget(provider_group)

        api_group = QGroupBox("API Keys & Models")
        api_form = QFormLayout(api_group)
        api_form.setSpacing(8)

        for key, name, placeholder, default_model in PROVIDER_LIST:
            api_input = QLineEdit()
            api_input.setPlaceholderText(placeholder)
            api_input.setEchoMode(QLineEdit.EchoMode.Password)
            api_input.setMinimumWidth(280)
            api_form.addRow(f"{name} API Key:", api_input)
            self._api_inputs[key] = api_input

            model_input = QLineEdit()
            model_input.setPlaceholderText(default_model)
            model_input.setMinimumWidth(280)
            api_form.addRow(f"{name} Model:", model_input)
            self._model_inputs[key] = model_input

        layout.addWidget(api_group)

        hint = QLabel(
            "Gratis:\n"
            "  • OpenRouter: google/gemma-4-26b-a4b-it:free, nvidia/nemotron-ultra-253b:free\n"
            "  • Groq: llama-3.1-70b-versatile, gemma2-9b-it\n"
            "  • Gemini: gemini-2.0-flash (free tier)\n"
            "  • DeepSeek: deepseek-chat (murah)\n"
            "  • Qwen: qwen-plus (murah)\n"
            "Berbayar:\n"
            "  • OpenAI: gpt-4o-mini, gpt-4o"
        )
        hint.setStyleSheet("color: #666; font-size: 10px; background: transparent;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.save_btn = QPushButton("Save")
        self.save_btn.setProperty("class", "primary")
        self.save_btn.clicked.connect(self._save_settings)
        btn_layout.addWidget(self.save_btn)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)
        main_layout.addLayout(btn_layout)

    def _load_settings(self):
        from core.db import get_setting

        for key, _, _, _ in PROVIDER_LIST:
            api_key = get_setting(f"{key}_api_key") or ""
            model = get_setting(f"{key}_model") or ""
            if key in self._api_inputs:
                self._api_inputs[key].setText(api_key)
            if key in self._model_inputs:
                self._model_inputs[key].setText(model)

        default_provider = get_setting("default_provider") or "openrouter"
        for i, (key, _, _, _) in enumerate(PROVIDER_LIST):
            if key == default_provider:
                self.provider_combo.setCurrentIndex(i)
                break

        theme = get_setting("theme") or "dark"
        self.theme_combo.setCurrentIndex(0 if theme == "dark" else 1)

    def _save_settings(self):
        from core.db import set_setting

        for key, _, _, _ in PROVIDER_LIST:
            if key in self._api_inputs:
                set_setting(f"{key}_api_key", self._api_inputs[key].text().strip())
            if key in self._model_inputs:
                set_setting(f"{key}_model", self._model_inputs[key].text().strip())

        provider_key = self.provider_combo.currentData() or "openrouter"
        set_setting("default_provider", provider_key)

        theme = "dark" if self.theme_combo.currentIndex() == 0 else "light"
        set_setting("theme", theme)

        QMessageBox.information(self, "Success", "Settings saved. Restart app to apply theme.")
        self.accept()
