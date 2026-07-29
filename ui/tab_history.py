from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox,
    QMessageBox, QSplitter, QTextEdit, QFrame, QScrollArea,
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.db import get_sessions, get_session, delete_session, get_all_topics_with_scripts, get_script_versions


class TabHistory(QWidget):
    session_loaded = pyqtSignal(dict)
    topic_loaded = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.refresh()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(8)

        self.splitter = QSplitter()
        self.splitter.setOrientation(Qt.Orientation.Horizontal)

        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(6)

        grp_sessions = QGroupBox("Sessions")
        s_lay = QVBoxLayout(grp_sessions)
        s_lay.setSpacing(4)
        s_lay.setContentsMargins(8, 6, 8, 8)

        self.session_table = QTableWidget()
        self.session_table.setColumnCount(3)
        self.session_table.setHorizontalHeaderLabels(["Name", "Topic", "Date"])
        h = self.session_table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.session_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.session_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.session_table.verticalHeader().setVisible(False)
        self.session_table.clicked.connect(self._on_session_click)
        s_lay.addWidget(self.session_table)

        btn_row = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setProperty("class", "secondary")
        self.refresh_btn.clicked.connect(self.refresh)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addStretch()
        self.delete_btn = QPushButton("Hapus")
        self.delete_btn.setProperty("class", "secondary")
        self.delete_btn.clicked.connect(self._delete_session)
        btn_row.addWidget(self.delete_btn)
        s_lay.addLayout(btn_row)

        left_lay.addWidget(grp_sessions)

        grp_topics = QGroupBox("Semua Topik")
        t_lay = QVBoxLayout(grp_topics)
        t_lay.setSpacing(4)
        t_lay.setContentsMargins(8, 6, 8, 8)

        self.topic_table = QTableWidget()
        self.topic_table.setColumnCount(3)
        self.topic_table.setHorizontalHeaderLabels(["Title", "Score", "Date"])
        th = self.topic_table.horizontalHeader()
        th.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        th.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        th.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.topic_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.topic_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.topic_table.verticalHeader().setVisible(False)
        self.topic_table.clicked.connect(self._on_topic_click)
        t_lay.addWidget(self.topic_table)

        left_lay.addWidget(grp_topics)
        self.splitter.addWidget(left)

        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(6)

        grp_detail = QGroupBox("Detail")
        d_lay = QVBoxLayout(grp_detail)
        d_lay.setSpacing(4)
        d_lay.setContentsMargins(8, 6, 8, 8)

        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setPlaceholderText("Pilih session atau topik untuk melihat detail...")
        d_lay.addWidget(self.detail_text)

        self.load_btn = QPushButton("  Load Session Ini")
        self.load_btn.setProperty("class", "primary")
        self.load_btn.setFixedWidth(180)
        self.load_btn.setEnabled(False)
        self.load_btn.clicked.connect(self._load_session)
        d_lay.addWidget(self.load_btn, alignment=Qt.AlignmentFlag.AlignRight)

        right_lay.addWidget(grp_detail)
        self.splitter.addWidget(right)

        self.splitter.setSizes([350, 350])
        main.addWidget(self.splitter, 1)

        self._selected_session = None

    def refresh(self):
        sessions = get_sessions()
        self.session_table.setRowCount(len(sessions))
        for i, s in enumerate(sessions):
            self.session_table.setItem(i, 0, QTableWidgetItem(s.get("name", "") or f"Session {s['id']}"))
            self.session_table.setItem(i, 1, QTableWidgetItem(s.get("topic_title", "") or "-"))
            self.session_table.setItem(i, 2, QTableWidgetItem(s.get("updated_at", "")[:16]))
            self.session_table.item(i, 0).setData(Qt.ItemDataRole.UserRole, s["id"])

        topics = get_all_topics_with_scripts()
        self.topic_table.setRowCount(len(topics))
        for i, t in enumerate(topics):
            self.topic_table.setItem(i, 0, QTableWidgetItem(t.get("title", "")[:40]))
            self.topic_table.setItem(i, 1, QTableWidgetItem(t.get("viral_score", "-")))
            self.topic_table.setItem(i, 2, QTableWidgetItem(t.get("created_at", "")[:16]))
            self.topic_table.item(i, 0).setData(Qt.ItemDataRole.UserRole, t["id"])

    def _on_session_click(self, index):
        row = index.row()
        item = self.session_table.item(row, 0)
        if not item:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        session = get_session(sid)
        if not session:
            return
        self._selected_session = session

        lines = []
        lines.append(f"Session: {session.get('name', '') or '#' + str(session['id'])}")
        lines.append(f"Topic: {session.get('topic_title', '-')}")
        lines.append(f"Updated: {session.get('updated_at', '')[:16]}")

        try:
            seo = json.loads(session.get("seo_json", "{}"))
            if seo:
                lines.append(f"\nSEO Titles: {len(seo.get('titles', []))}")
                lines.append(f"Keywords: {len(seo.get('keywords', []))}")
        except Exception:
            pass

        try:
            tl = json.loads(session.get("timeline_json", "[]"))
            if tl:
                lines.append(f"Timeline: {len(tl)} segments")
        except Exception:
            pass

        self.detail_text.setPlainText("\n".join(lines))
        self.load_btn.setEnabled(True)

    def _on_topic_click(self, index):
        row = index.row()
        item = self.topic_table.item(row, 0)
        if not item:
            return
        tid = item.data(Qt.ItemDataRole.UserRole)
        topics = get_all_topics_with_scripts()
        topic = next((t for t in topics if t["id"] == tid), None)
        if not topic:
            return

        lines = []
        lines.append(f"Title: {topic.get('title', '')}")
        lines.append(f"Summary: {topic.get('summary', '')}")
        lines.append(f"Score: {topic.get('viral_score', '')}")
        lines.append(f"Category: {topic.get('category', '')}")
        lines.append(f"Emotion: {topic.get('emotion_trigger', '')}")

        if topic.get("script_content"):
            lines.append(f"\nScript ({topic.get('script_style', '')}):")
            lines.append(topic["script_content"][:500])
            if len(topic["script_content"]) > 500:
                lines.append("...")

            versions = get_script_versions(tid)
            if len(versions) > 1:
                lines.append(f"\nVersions: {len(versions)}")

        self.detail_text.setPlainText("\n".join(lines))
        self._selected_session = None
        self.load_btn.setEnabled(False)

    def _load_session(self):
        if self._selected_session:
            self.session_loaded.emit(self._selected_session)

    def _delete_session(self):
        row = self.session_table.currentRow()
        if row < 0:
            return
        item = self.session_table.item(row, 0)
        if not item:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        reply = QMessageBox.question(self, "Konfirmasi", "Hapus session ini?")
        if reply == QMessageBox.StandardButton.Yes:
            delete_session(sid)
            self.refresh()


import json
