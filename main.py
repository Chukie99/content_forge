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

        self.tab_history = TabHistory()
        self.stack.addWidget(self.tab_history)

        self.tab_trending = TabTrending()
        self.stack.addWidget(self.tab_trending)

        self.tab_competitor = TabCompetitor()
        self.stack.addWidget(self.tab_competitor)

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
        self.tab_history.session_loaded.connect(self._on_session_loaded)
        self.stepper.set_active(0)
        self.stack.setCurrentIndex(0)
        self._current_session_id = None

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
            conn.row_factory = __import__("sqlite3").Row
            cursor = conn.cursor()
            cursor.execute("SELECT content FROM scripts WHERE id = ?", (session["script_id"],))
            row = cursor.fetchone()
            conn.close()
            if row:
                self.tab_script.script_edit.setPlainText(dict(row).get("content", ""))

        self._current_session_id = session["id"]
        self._switch_tab(0)
        self.tab_history.refresh()
        self.statusBar().showMessage(f"Session loaded: {session.get('name', '') or '#' + str(session['id'])}")

    def save_current_session(self, name: str = ""):
        topic = self.tab_script._topic_data
        script = self.tab_script.script_edit.toPlainText()
        topic_id = topic.get("id") if topic else None

        import json
        from core.db import get_connection
        script_id = None
        if topic_id and script:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM scripts WHERE topic_id = ? ORDER BY id DESC LIMIT 1", (topic_id,))
            row = cursor.fetchone()
            conn.close()
            if row:
                script_id = row[0]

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
            self._apply_theme()

    def _apply_theme(self):
        from core.db import get_setting
        theme = get_setting("theme") or "dark"
        if theme == "light" and THEME_LIGHT_PATH.exists():
            self._app.setStyleSheet(THEME_LIGHT_PATH.read_text(encoding="utf-8"))
        else:
            self._app.setStyleSheet(THEME_PATH.read_text(encoding="utf-8"))

    def notify_provider(self, provider):
        if provider and provider != "N/A":
            self.provider_changed.emit(provider)


def main():
    init_db()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    load_fonts()
    from core.db import get_setting
    theme = get_setting("theme") or "dark"
    if theme == "light" and THEME_LIGHT_PATH.exists():
        app.setStyleSheet(THEME_LIGHT_PATH.read_text(encoding="utf-8"))
    elif THEME_PATH.exists():
        app.setStyleSheet(THEME_PATH.read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
