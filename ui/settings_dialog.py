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
    QCheckBox,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal


PROVIDER_LIST = [
    ("openrouter", "OpenRouter", "sk-or-...", "google/gemma-4-26b-a4b-it:free"),
    ("groq", "Groq", "gsk_...", "llama-3.1-70b-versatile"),
    ("gemini", "Gemini (Google)", "AIza...", "gemini-2.0-flash"),
    ("openai", "OpenAI", "sk-...", "gpt-4o-mini"),
    ("deepseek", "DeepSeek", "sk-...", "deepseek-chat"),
    ("qwen", "Qwen (Alibaba)", "sk-...", "qwen-plus"),
]


class ModelFetchWorker(QThread):
    done = pyqtSignal(str, list)
    err = pyqtSignal(str, str)

    def __init__(self, provider_key, api_key):
        super().__init__()
        self.provider_key = provider_key
        self.api_key = api_key

    def run(self):
        from core.ai_client import fetch_models
        models, error = fetch_models(self.provider_key)
        if error:
            self.err.emit(self.provider_key, error)
        elif models:
            self.done.emit(self.provider_key, models)
        else:
            self.err.emit(self.provider_key, "Tidak ada model ditemukan")


class TestConnectionWorker(QThread):
    done = pyqtSignal(str, str)
    err = pyqtSignal(str, str)

    def __init__(self, provider_key, api_key):
        super().__init__()
        self.provider_key = provider_key
        self.api_key = api_key

    def run(self):
        import time
        import requests
        from core.ai_client import PROVIDERS
        provider = PROVIDERS.get(self.provider_key)
        if not provider:
            self.err.emit(self.provider_key, "Provider tidak dikenal")
            return

        start = time.time()
        try:
            if provider.get("native_format"):
                model = "gemini-2.0-flash"
                url = provider["url"].format(model=model, key=self.api_key)
                payload = {
                    "contents": [{"role": "user", "parts": [{"text": "Say hi"}]}],
                    "generationConfig": {"maxOutputTokens": 10},
                }
                resp = requests.post(url, json=payload, timeout=15)
            else:
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
                payload = {
                    "model": provider["default_model"],
                    "messages": [{"role": "user", "content": "Say hi"}],
                    "max_tokens": 10,
                }
                resp = requests.post(provider["url"], headers=headers, json=payload, timeout=15)

            latency = int((time.time() - start) * 1000)
            if resp.status_code == 200:
                data = resp.json()
                if "choices" in data or "candidates" in data:
                    self.done.emit(self.provider_key, f"✓ Berhasil ({latency}ms)")
                else:
                    self.err.emit(self.provider_key, f"Response tidak valid ({latency}ms)")
            elif resp.status_code == 401:
                self.err.emit(self.provider_key, "API key tidak valid")
            elif resp.status_code == 429:
                self.err.emit(self.provider_key, "Rate limit terlampaui")
            else:
                self.err.emit(self.provider_key, f"HTTP {resp.status_code}")
        except requests.Timeout:
            self.err.emit(self.provider_key, "Timeout (15s)")
        except requests.ConnectionError:
            self.err.emit(self.provider_key, "Koneksi gagal")
        except Exception as e:
            self.err.emit(self.provider_key, str(e))


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(600)
        self.setMinimumHeight(620)
        self._api_inputs = {}
        self._model_combos = {}
        self._model_workers = {}
        self._test_labels = {}
        self._test_workers = {}
        self._init_ui()
        self._load_settings()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(12)

        theme_group = QGroupBox("Theme")
        tml = QFormLayout(theme_group)
        tml.setSpacing(6)
        tml.setContentsMargins(14, 12, 14, 12)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        self.theme_combo.setFixedHeight(26)
        tml.addRow("Tema:", self.theme_combo)
        layout.addWidget(theme_group)

        provider_group = QGroupBox("Default Provider")
        pvl = QFormLayout(provider_group)
        pvl.setSpacing(6)
        pvl.setContentsMargins(14, 12, 14, 12)
        self.provider_combo = QComboBox()
        self.provider_combo.setFixedHeight(26)
        for key, name, _, _ in PROVIDER_LIST:
            self.provider_combo.addItem(name, key)
        pvl.addRow("Gunakan:", self.provider_combo)
        layout.addWidget(provider_group)

        api_group = QGroupBox("API Keys & Models")
        api_form = QFormLayout(api_group)
        api_form.setSpacing(6)
        api_form.setContentsMargins(14, 12, 14, 12)

        for key, name, placeholder, default_model in PROVIDER_LIST:
            api_input = QLineEdit()
            api_input.setPlaceholderText(placeholder)
            api_input.setEchoMode(QLineEdit.EchoMode.Password)
            api_input.setMinimumWidth(260)
            api_input.setFixedHeight(26)
            api_form.addRow(f"{name} API Key:", api_input)
            self._api_inputs[key] = api_input

            test_row = QHBoxLayout()
            test_row.setSpacing(6)
            test_btn = QPushButton("Test Connection")
            test_btn.setFixedWidth(110)
            test_btn.setFixedHeight(24)
            test_btn.setProperty("class", "secondary")
            test_btn.clicked.connect(lambda _, k=key: self._test_connection(k))
            test_row.addWidget(test_btn)

            self._test_labels[key] = QLabel("")
            self._test_labels[key].setStyleSheet("font-size: 10px; background: transparent;")
            test_row.addWidget(self._test_labels[key], 1)
            test_row.addStretch()
            api_form.addRow("", test_row)

            model_row = QHBoxLayout()
            model_row.setSpacing(6)
            model_combo = QComboBox()
            model_combo.setEditable(True)
            model_combo.setPlaceholderText(default_model)
            model_combo.setMinimumWidth(220)
            model_combo.setFixedHeight(26)
            model_combo.addItem(default_model)
            model_row.addWidget(model_combo, 1)
            self._model_combos[key] = model_combo

            refresh_btn = QPushButton("Refresh")
            refresh_btn.setFixedWidth(64)
            refresh_btn.setFixedHeight(24)
            refresh_btn.setProperty("class", "secondary")
            refresh_btn.clicked.connect(lambda _, k=key: self._refresh_models(k))
            model_row.addWidget(refresh_btn)

            api_form.addRow(f"{name} Model:", model_row)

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

        scraping_group = QGroupBox("Social Media Scraping (Best-Effort)")
        scraping_form = QVBoxLayout(scraping_group)
        scraping_form.setSpacing(6)
        scraping_form.setContentsMargins(14, 12, 14, 12)

        scraping_note = QLabel(
            "Catatan: Fitur scraping TikTok & Instagram bergantung pada struktur website pihak ketiga "
            "dan bisa gagal sewaktu-waktu. Nonaktifkan jika tidak diperlukan."
        )
        scraping_note.setStyleSheet("color: #8B95A1; font-size: 9px; background: transparent;")
        scraping_note.setWordWrap(True)
        scraping_form.addWidget(scraping_note)

        self.tiktok_scraping_cb = QCheckBox("Enable TikTok Scraping (default: off)")
        scraping_form.addWidget(self.tiktok_scraping_cb)

        self.instagram_scraping_cb = QCheckBox("Enable Instagram Scraping (default: off)")
        scraping_form.addWidget(self.instagram_scraping_cb)

        layout.addWidget(scraping_group)

        stock_group = QGroupBox("Stock Video API Keys")
        stock_form = QFormLayout(stock_group)
        stock_form.setSpacing(6)

        self.pexels_api_input = QLineEdit()
        self.pexels_api_input.setPlaceholderText("Pexels API key (gratis dari pexels.com/api)")
        self.pexels_api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pexels_api_input.setMinimumWidth(260)
        self.pexels_api_input.setFixedHeight(26)
        stock_form.addRow("Pexels API Key:", self.pexels_api_input)

        self.pixabay_api_input = QLineEdit()
        self.pixabay_api_input.setPlaceholderText("Pixabay API key (gratis dari pixabay.com/api/docs)")
        self.pixabay_api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pixabay_api_input.setMinimumWidth(260)
        self.pixabay_api_input.setFixedHeight(26)
        stock_form.addRow("Pixabay API Key:", self.pixabay_api_input)

        stock_hint = QLabel(
            "Gratis:\n"
            "  • Pexels: pexels.com → Daftar → API → My API Key\n"
            "  • Pixabay: pixabay.com/api/docs/"
        )
        stock_hint.setStyleSheet("color: #666; font-size: 9px; background: transparent;")
        stock_hint.setWordWrap(True)
        stock_form.addRow("", stock_hint)

        layout.addWidget(stock_group)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.save_btn = QPushButton("Save")
        self.save_btn.setProperty("class", "primary")
        self.save_btn.setFixedHeight(28)
        self.save_btn.clicked.connect(self._save_settings)
        btn_layout.addWidget(self.save_btn)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setFixedHeight(28)
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)
        main_layout.addLayout(btn_layout)

    def _refresh_models(self, provider_key):
        api_key = self._api_inputs[provider_key].text().strip()
        if not api_key:
            QMessageBox.warning(self, "Peringatan", f"Masukkan API key {provider_key} terlebih dahulu.")
            return

        combo = self._model_combos[provider_key]
        combo.clear()
        combo.addItem("Loading...")

        worker = ModelFetchWorker(provider_key, api_key)
        worker.done.connect(self._on_models_loaded)
        worker.err.connect(self._on_models_error)
        self._model_workers[provider_key] = worker
        worker.start()

    def _on_models_loaded(self, provider_key, models):
        combo = self._model_combos[provider_key]
        combo.clear()
        for m in models:
            combo.addItem(m)

    def _on_models_error(self, provider_key, error):
        combo = self._model_combos[provider_key]
        combo.clear()
        QMessageBox.warning(self, "Error", f"Gagal fetch model {provider_key}: {error}")

    def _test_connection(self, provider_key):
        api_key = self._api_inputs[provider_key].text().strip()
        if not api_key:
            QMessageBox.warning(self, "Peringatan", f"Masukkan API key {provider_key} terlebih dahulu.")
            return

        self._test_labels[provider_key].setText("Testing...")
        self._test_labels[provider_key].setStyleSheet("color: #8B95A1; font-size: 10px; background: transparent;")

        worker = TestConnectionWorker(provider_key, api_key)
        worker.done.connect(self._on_test_done)
        worker.err.connect(self._on_test_err)
        self._test_workers[provider_key] = worker
        worker.start()

    def _on_test_done(self, provider_key, message):
        self._test_labels[provider_key].setText(message)
        self._test_labels[provider_key].setStyleSheet("color: #4FBF8B; font-size: 10px; background: transparent;")

    def _on_test_err(self, provider_key, error):
        self._test_labels[provider_key].setText(f"✗ {error}")
        self._test_labels[provider_key].setStyleSheet("color: #E55A5A; font-size: 10px; background: transparent;")

    def _load_settings(self):
        from core.secure_store import secure_get

        for key, _, _, _ in PROVIDER_LIST:
            api_key = secure_get(f"{key}_api_key") or ""
            model = secure_get(f"{key}_model") or ""
            if key in self._api_inputs:
                self._api_inputs[key].setText(api_key)
            if key in self._model_combos:
                if model:
                    combo = self._model_combos[key]
                    idx = combo.findText(model)
                    if idx >= 0:
                        combo.setCurrentIndex(idx)
                    else:
                        combo.setEditText(model)

        default_provider = secure_get("default_provider") or "openrouter"
        for i, (key, _, _, _) in enumerate(PROVIDER_LIST):
            if key == default_provider:
                self.provider_combo.setCurrentIndex(i)
                break

        theme = secure_get("theme") or "dark"
        self.theme_combo.setCurrentIndex(0 if theme == "dark" else 1)

        self.pexels_api_input.setText(secure_get("pexels_api_key") or "")
        self.pixabay_api_input.setText(secure_get("pixabay_api_key") or "")

        self.tiktok_scraping_cb.setChecked(secure_get("scraping_tiktok_enabled") == "1")
        self.instagram_scraping_cb.setChecked(secure_get("scraping_instagram_enabled") == "1")

    def _save_settings(self):
        from core.secure_store import secure_set

        for key, _, _, _ in PROVIDER_LIST:
            if key in self._api_inputs:
                secure_set(f"{key}_api_key", self._api_inputs[key].text().strip())
            if key in self._model_combos:
                model_text = self._model_combos[key].currentText().strip()
                secure_set(f"{key}_model", model_text)

        provider_key = self.provider_combo.currentData() or "openrouter"
        secure_set("default_provider", provider_key)

        theme = "dark" if self.theme_combo.currentIndex() == 0 else "light"
        secure_set("theme", theme)

        secure_set("pexels_api_key", self.pexels_api_input.text().strip())
        secure_set("pixabay_api_key", self.pixabay_api_input.text().strip())

        secure_set("scraping_tiktok_enabled", "1" if self.tiktok_scraping_cb.isChecked() else "0")
        secure_set("scraping_instagram_enabled", "1" if self.instagram_scraping_cb.isChecked() else "0")

        QMessageBox.information(self, "Success", "Settings saved. Restart app to apply theme.")
        self.accept()
