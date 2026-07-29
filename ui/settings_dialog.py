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
)
from PyQt6.QtCore import Qt


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(520)
        self._init_ui()
        self._load_settings()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        theme_group = QGroupBox("Theme")
        theme_layout = QFormLayout(theme_group)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        theme_layout.addRow("Theme:", self.theme_combo)

        layout.addWidget(theme_group)

        provider_group = QGroupBox("Default Provider")
        provider_layout = QFormLayout(provider_group)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["OpenRouter", "Groq"])
        provider_layout.addRow("Gunakan:", self.provider_combo)

        layout.addWidget(provider_group)

        api_group = QGroupBox("API Keys")
        api_form = QFormLayout(api_group)

        self.openrouter_input = QLineEdit()
        self.openrouter_input.setPlaceholderText("sk-or-...")
        self.openrouter_input.setEchoMode(QLineEdit.EchoMode.Password)
        api_form.addRow("OpenRouter API Key:", self.openrouter_input)

        self.groq_input = QLineEdit()
        self.groq_input.setPlaceholderText("gsk_...")
        self.groq_input.setEchoMode(QLineEdit.EchoMode.Password)
        api_form.addRow("Groq API Key:", self.groq_input)

        layout.addWidget(api_group)

        model_group = QGroupBox("Model")
        model_form = QFormLayout(model_group)

        self.openrouter_model_input = QLineEdit()
        self.openrouter_model_input.setPlaceholderText("google/gemma-4-26b-a4b-it:free")
        model_form.addRow("OpenRouter Model:", self.openrouter_model_input)

        self.groq_model_input = QLineEdit()
        self.groq_model_input.setPlaceholderText("llama-3.1-70b-versatile")
        model_form.addRow("Groq Model:", self.groq_model_input)

        layout.addWidget(model_group)

        hint = QLabel(
            "Model gratis OpenRouter: google/gemma-4-26b-a4b-it:free, "
            "nvidia/nemotron-3-ultra-550b-a55b:free, inclusionai/ling-3.0-flash:free\n"
            "Model Groq: llama-3.1-70b-versatile, gemma2-9b-it, mixtral-8x7b-32768"
        )
        hint.setStyleSheet("color: #555; font-size: 10px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self._save_settings)
        btn_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _load_settings(self):
        from core.db import get_setting

        self.openrouter_input.setText(get_setting("openrouter_api_key") or "")
        self.groq_input.setText(get_setting("groq_api_key") or "")
        self.openrouter_model_input.setText(get_setting("openrouter_model") or "")
        self.groq_model_input.setText(get_setting("groq_model") or "")

        default_provider = get_setting("default_provider") or "openrouter"
        idx = 0 if default_provider == "openrouter" else 1
        self.provider_combo.setCurrentIndex(idx)

        theme = get_setting("theme") or "dark"
        self.theme_combo.setCurrentIndex(0 if theme == "dark" else 1)

    def _save_settings(self):
        from core.db import set_setting

        set_setting("openrouter_api_key", self.openrouter_input.text().strip())
        set_setting("groq_api_key", self.groq_input.text().strip())
        set_setting("openrouter_model", self.openrouter_model_input.text().strip())
        set_setting("groq_model", self.groq_model_input.text().strip())

        provider = "openrouter" if self.provider_combo.currentIndex() == 0 else "groq"
        set_setting("default_provider", provider)

        theme = "dark" if self.theme_combo.currentIndex() == 0 else "light"
        set_setting("theme", theme)

        QMessageBox.information(self, "Success", "Settings saved. Restart app to apply theme.")
        self.accept()
