import json
import sqlite3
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

from core.db import init_db, save_session, update_session, get_session
from core.ai_client import has_api_key
from ui.components import load_fonts
from ui.components.pipeline_stepper import PipelineStepper
from ui.tab_topic import TabTopic
from ui.tab_script import TabScript
from ui.tab_video import TabVideo
from ui.tab_seo import TabSeo
from ui.tab_history import TabHistory
from ui.tab_trending import TabTrending
from ui.tab_competitor import TabCompetitor
from ui.tab_batch import TabBatch

THEME_PATH = Path(__file__).parent / "style" / "theme.qss"
THEME_LIGHT_PATH = Path(__file__).parent / "style" / "theme_light.qss"


class MainWindow(QMainWindow):
    provider_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ContentForge — Riset & Produksi Konten")
        self.setMinimumSize(960, 640)
        self._app = QApplication.instance()
        self._init_ui()
        self.raise_()
        self.activateWindow()

    def _init_ui(self):
        self._create_menu_bar()
        self._create_central()
        self._create_status_bar()
        self._connect_signals()
        self._update_provider_status()

    def _create_menu_bar(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("&File")
        save_action = file_menu.addAction("&Save Session")
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(lambda: self.save_current_session())
        settings_action = file_menu.addAction("&Settings")
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self._open_settings)
        file_menu.addSeparator()
        quit_action = file_menu.addAction("&Quit")
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)

        view_menu = menu_bar.addMenu("&View")
        history_action = view_menu.addAction("&History")
        history_action.setShortcut("Ctrl+H")
        history_action.triggered.connect(lambda: self._switch_tab(4))

        trending_action = view_menu.addAction("&Trending")
        trending_action.setShortcut("Ctrl+T")
        trending_action.triggered.connect(lambda: self._switch_tab(5))

        competitor_action = view_menu.addAction("&Competitor")
        competitor_action.setShortcut("Ctrl+M")
        competitor_action.triggered.connect(lambda: self._switch_tab(6))

        batch_action = view_menu.addAction("&Batch Mode")
        batch_action.setShortcut("Ctrl+B")
        batch_action.triggered.connect(lambda: self._switch_tab(7))

    def _create_central(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── Row 1: Header ──
        header = QFrame()
        header.setStyleSheet("""
            QFrame {
                background: #1A2330;
                border: 1px solid #2D2D30;
                border-radius: 4px;
            }
        """)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 8, 14, 8)
        header_layout.setSpacing(0)

        logo = QLabel("◆ ContentForge")
        logo.setStyleSheet("color: #F5A623; font-size: 13px; font-weight: bold; background: transparent; border: none;")
        header_layout.addWidget(logo)
        layout.addWidget(header)

        # ── Row 2: Pipeline Stepper ──
        stepper_container = QFrame()
        stepper_container.setStyleSheet("""
            QFrame {
                background: #1A2330;
                border: 1px solid #2D2D30;
                border-radius: 4px;
            }
        """)
        stepper_container.setFixedHeight(52)
        stepper_layout = QHBoxLayout(stepper_container)
        stepper_layout.setContentsMargins(12, 6, 12, 6)
        stepper_layout.setSpacing(0)

        self.stepper = PipelineStepper()
        stepper_layout.addWidget(self.stepper, 1)
        layout.addWidget(stepper_container)

        # ── Row 3: QStackedWidget ──
        self.stack = QStackedWidget()

        self.tab_topic = TabTopic()
        self.stack.addWidget(self.tab_topic)

        self.tab_script = TabScript()
        self.stack.addWidget(self.tab_script)

        self.tab_video = TabVideo()
        self.stack.addWidget(self.tab_video)

        self.tab_seo = TabSeo()
        self.stack.addWidget(self.tab_seo)

        self.tab_history = TabHistory()
        self.stack.addWidget(self.tab_history)

        self.tab_trending = TabTrending()
        self.stack.addWidget(self.tab_trending)

        self.tab_competitor = TabCompetitor()
        self.stack.addWidget(self.tab_competitor)

        self.tab_batch = TabBatch()
        self.stack.addWidget(self.tab_batch)

        layout.addWidget(self.stack, 1)

    def _switch_tab(self, index):
        self.stepper.set_active(index)
        self.stack.setCurrentIndex(index)
        self._on_tab_changed(index)

    def _create_status_bar(self):
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)

        self._provider_dot = QLabel()
        self._provider_dot.setFixedSize(6, 6)
        self._provider_dot.setStyleSheet("background: #3D4650; border-radius: 3px; margin-right: 4px;")
        self._status_bar.addPermanentWidget(self._provider_dot)

        self._provider_status = QLabel("Provider: -")
        self._provider_status.setStyleSheet("color: #8B95A1; font-size: 11px; padding-right: 8px;")
        self._status_bar.addPermanentWidget(self._provider_status)

        self._api_status = QLabel("")
        self._api_status.setStyleSheet("font-size: 11px; padding-right: 8px;")
        self._status_bar.addPermanentWidget(self._api_status)

        self._status_bar.showMessage("Ready")

    def _update_provider_status(self):
        if has_api_key():
            self._api_status.setText("● API Key")
            self._api_status.setStyleSheet("color: #4FBF8B; font-size: 11px; padding-right: 8px;")
        else:
            self._api_status.setText("● No API Key")
            self._api_status.setStyleSheet("color: #E55A5A; font-size: 11px; padding-right: 8px;")

    def _connect_signals(self):
        self.tab_topic.topic_selected.connect(self._on_topic_selected)
        self.provider_changed.connect(self._on_provider_changed)
        self.tab_history.session_loaded.connect(self._on_session_loaded)
        self.stepper.step_clicked.connect(self._switch_tab)
        self.stepper.set_active(0)
        self.stack.setCurrentIndex(0)
        self._current_session_id = None

    def _on_topic_selected(self, topic):
        self.tab_script.set_topic(topic)
        self._switch_tab(1)

    def _on_tab_changed(self, index):
        if index == 2:
            if not self.tab_script._topic_data:
                return
            script_text = self.tab_script.script_edit.toPlainText()
            video_mode = self.tab_script._topic_data.get("video_mode", "shorts")
            self.tab_video.set_script_text(script_text, video_mode)
            if script_text.strip() and not self.tab_video.keyword_input.text().strip():
                self.tab_video._auto_generate_keywords()
        elif index == 3:
            if not self.tab_script._topic_data:
                return
            script_text = self.tab_script.script_edit.toPlainText()
            topic = self.tab_script._topic_data
            self.tab_seo.set_data(topic, script_text)
            timeline = getattr(self.tab_video, "_timeline_data", [])
            self.tab_seo.set_timeline(timeline)
        elif index == 6:
            topic = self.tab_script._topic_data
            if topic and topic.get("title"):
                self.tab_competitor.set_from_topic(topic)

    def _on_session_loaded(self, session):
        topic_data = {}
        if session.get("topic_id"):
            from core.db import get_recent_topics
            topics = get_recent_topics(365)
            topic_data = next((t for t in topics if t["id"] == session["topic_id"]), {})

        if topic_data:
            self.tab_script.set_topic(topic_data)

        if session.get("script_id"):
            from core.db import get_connection
            conn = get_connection()
            try:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT content FROM scripts WHERE id = ?", (session["script_id"],))
                row = cursor.fetchone()
                if row:
                    self.tab_script.script_edit.setPlainText(dict(row).get("content", ""))
            finally:
                conn.close()

        self._current_session_id = session["id"]
        self._switch_tab(0)
        self.tab_history.refresh()
        self.statusBar().showMessage(f"Session loaded: {session.get('name', '') or '#' + str(session['id'])}")

    def save_current_session(self, name: str = ""):
        topic = self.tab_script._topic_data
        script = self.tab_script.script_edit.toPlainText()
        topic_id = topic.get("id") if topic else None

        from core.db import get_connection
        script_id = None
        if topic_id and script:
            conn = get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM scripts WHERE topic_id = ? ORDER BY id DESC LIMIT 1", (topic_id,))
                row = cursor.fetchone()
                if row:
                    script_id = row[0]
            finally:
                conn.close()

        seo_json = "{}"
        timeline_json = "[]"
        keywords_json = "{}"

        session_data = {
            "name": name or (topic.get("title", "")[:30] if topic else ""),
            "topic_id": topic_id,
            "script_id": script_id,
            "seo_json": seo_json,
            "timeline_json": timeline_json,
            "keywords_json": keywords_json,
        }

        if self._current_session_id:
            update_session(self._current_session_id, session_data)
        else:
            self._current_session_id = save_session(session_data)

        self.tab_history.refresh()
        self.statusBar().showMessage("Session saved!")
        return self._current_session_id

    def _on_provider_changed(self, provider):
        self._provider_status.setText(f"Provider: {provider}")
        if "OpenRouter" in provider:
            self._provider_dot.setStyleSheet("background: #4FBF8B; border-radius: 3px; margin-right: 4px;")
        elif "Groq" in provider:
            self._provider_dot.setStyleSheet("background: #F5A623; border-radius: 3px; margin-right: 4px;")
        else:
            self._provider_dot.setStyleSheet("background: #8B95A1; border-radius: 3px; margin-right: 4px;")

    def _open_settings(self):
        from ui.settings_dialog import SettingsDialog
        dialog = SettingsDialog(self)
        if dialog.exec():
            self._update_provider_status()
            self._apply_theme()

    def _apply_theme(self):
        from core.secure_store import secure_get
        theme = secure_get("theme") or "dark"
        if theme == "light" and THEME_LIGHT_PATH.exists():
            self._app.setStyleSheet(THEME_LIGHT_PATH.read_text(encoding="utf-8"))
        else:
            self._app.setStyleSheet(THEME_PATH.read_text(encoding="utf-8"))

    def notify_provider(self, provider):
        if provider and provider != "N/A":
            self.provider_changed.emit(provider)


def main():
    init_db()
    from core.secure_store import migrate_keys_to_keyring
    migrated = migrate_keys_to_keyring()
    if migrated:
        print(f"Migrated {migrated} API keys to OS credential vault.")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    load_fonts()
    from core.secure_store import secure_get
    theme = secure_get("theme") or "dark"
    if theme == "light" and THEME_LIGHT_PATH.exists():
        app.setStyleSheet(THEME_LIGHT_PATH.read_text(encoding="utf-8"))
    elif THEME_PATH.exists():
        app.setStyleSheet(THEME_PATH.read_text(encoding="utf-8"))
    window = MainWindow()
    screen = app.primaryScreen()
    if screen:
        geo = screen.availableGeometry()
        window.resize(min(1200, geo.width() - 100), min(800, geo.height() - 100))
        window.move(geo.center() - window.rect().center())
    window.show()
    window.raise_()
    window.activateWindow()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
