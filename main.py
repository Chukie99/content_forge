import sys
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QMenuBar,
    QStatusBar,
    QStackedWidget,
    QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.db import init_db
from core.ai_client import has_api_key
from ui.components import load_fonts
from ui.components.pipeline_stepper import PipelineStepper
from ui.tab_topic import TabTopic
from ui.tab_script import TabScript
from ui.tab_video import TabVideo
from ui.tab_seo import TabSeo

THEME_PATH = Path(__file__).parent / "style" / "theme.qss"


class MainWindow(QMainWindow):
    provider_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ContentForge — Riset & Produksi Konten")
        self.setMinimumSize(960, 640)
        self._init_ui()

    def _init_ui(self):
        self._create_menu_bar()
        self._create_central()
        self._create_status_bar()
        self._connect_signals()
        self._update_provider_status()

    def _create_menu_bar(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("&File")
        settings_action = file_menu.addAction("&Settings")
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self._open_settings)
        file_menu.addSeparator()
        quit_action = file_menu.addAction("&Quit")
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)

    def _create_central(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setFixedHeight(42)
        header.setStyleSheet("""
            QFrame {
                background: #1C2128;
                border-bottom: 1px solid #2A3138;
            }
        """)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 0, 12, 0)
        header_layout.setSpacing(0)

        logo = QLabel("◆ ContentForge")
        logo.setStyleSheet("color: #E8A33D; font-size: 13px; font-weight: 700; background: transparent; border: none;")
        header_layout.addWidget(logo)

        header_layout.addSpacing(16)

        self.stepper = PipelineStepper()
        header_layout.addWidget(self.stepper, 1)

        layout.addWidget(header)

        self.stack = QStackedWidget()

        self.tab_topic = TabTopic()
        self.stack.addWidget(self.tab_topic)

        self.tab_script = TabScript()
        self.stack.addWidget(self.tab_script)

        self.tab_video = TabVideo()
        self.stack.addWidget(self.tab_video)

        self.tab_seo = TabSeo()
        self.stack.addWidget(self.tab_seo)

        layout.addWidget(self.stack, 1)

        self.stepper.mousePressEvent = self._on_stepper_click

    def _on_stepper_click(self, event):
        pos = event.position()
        w = self.stepper.width()
        count = 4
        spacing = (w - 40) // (count - 1) if count > 1 else 0
        for i in range(count):
            x = 20 + i * spacing
            if abs(pos.x() - (x + 14)) < 20:
                self._switch_tab(i)
                break

    def _switch_tab(self, index):
        self.stepper.set_active(index)
        self.stack.setCurrentIndex(index)
        self._on_tab_changed(index)

    def _create_status_bar(self):
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)

        self._provider_dot = QLabel()
        self._provider_dot.setFixedSize(8, 8)
        self._provider_dot.setStyleSheet("background: #3D4650; border-radius: 4px; margin-right: 6px;")
        self._status_bar.addPermanentWidget(self._provider_dot)

        self._provider_status = QLabel("Provider: -")
        self._provider_status.setStyleSheet("color: #8B95A1; font-size: 11px; padding-right: 12px;")
        self._status_bar.addPermanentWidget(self._provider_status)

        self._api_status = QLabel("")
        self._api_status.setStyleSheet("font-size: 11px; padding-right: 12px;")
        self._status_bar.addPermanentWidget(self._api_status)

        self._status_bar.showMessage("Ready")

    def _update_provider_status(self):
        if has_api_key():
            self._api_status.setText("● API Key")
            self._api_status.setStyleSheet("color: #4FBF8B; font-size: 11px; padding-right: 12px;")
        else:
            self._api_status.setText("● No API Key")
            self._api_status.setStyleSheet("color: #E55A5A; font-size: 11px; padding-right: 12px;")

    def _connect_signals(self):
        self.tab_topic.topic_selected.connect(self._on_topic_selected)
        self.provider_changed.connect(self._on_provider_changed)
        self.stepper.set_active(0)
        self.stack.setCurrentIndex(0)

    def _on_topic_selected(self, topic):
        self.tab_script.set_topic(topic)
        self._switch_tab(1)

    def _on_tab_changed(self, index):
        if index == 2:
            script_text = self.tab_script.script_edit.toPlainText()
            self.tab_video.set_script_text(script_text)
            if script_text.strip() and not self.tab_video.keyword_input.text().strip():
                self.tab_video._auto_generate_keywords()
        elif index == 3:
            script_text = self.tab_script.script_edit.toPlainText()
            topic = self.tab_script._topic_data
            self.tab_seo.set_data(topic, script_text)

    def _on_provider_changed(self, provider):
        self._provider_status.setText(f"Provider: {provider}")
        if "OpenRouter" in provider:
            self._provider_dot.setStyleSheet("background: #4FBF8B; border-radius: 4px; margin-right: 6px;")
        elif "Groq" in provider:
            self._provider_dot.setStyleSheet("background: #E8A33D; border-radius: 4px; margin-right: 6px;")
        else:
            self._provider_dot.setStyleSheet("background: #8B95A1; border-radius: 4px; margin-right: 6px;")

    def _open_settings(self):
        from ui.settings_dialog import SettingsDialog
        dialog = SettingsDialog(self)
        if dialog.exec():
            self._update_provider_status()

    def notify_provider(self, provider):
        if provider and provider != "N/A":
            self.provider_changed.emit(provider)


def main():
    init_db()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    load_fonts()
    if THEME_PATH.exists():
        app.setStyleSheet(THEME_PATH.read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
