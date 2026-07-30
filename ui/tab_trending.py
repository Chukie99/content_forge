from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QProgressBar, QGroupBox, QFrame, QScrollArea, QComboBox, QApplication
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from ui.components.badge import Badge
from ui.components.spinner import Spinner


class TrendWorker(QThread):
    done = pyqtSignal(list, str)
    error = pyqtSignal(str)

    def __init__(self, topic=""):
        super().__init__()
        self.topic = topic

    def run(self):
        from core.trending_engine import fetch_google_trends, fetch_youtube_trending, analyze_trends
        trends = []
        errors = []

        try:
            gt = fetch_google_trends()
            trends.extend(gt)
        except Exception as e:
            errors.append(f"Google Trends: {e}")

        try:
            yt = fetch_youtube_trending()
            trends.extend(yt)
        except Exception as e:
            errors.append(f"YouTube Trending: {e}")

        if not trends:
            self.error.emit("Tidak ada data trending dari semua sumber. " + "; ".join(errors))
            return

        ideas, prov, err = analyze_trends(trends, self.topic)
        if err:
            self.error.emit(err)
        else:
            self.done.emit(ideas, prov or "N/A")


class TabTrending(QWidget):
    def __init__(self):
        super().__init__()
        self._ideas = []
        self._init_ui()

    def _init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        main_scroll = QScrollArea()
        main_scroll.setWidgetResizable(True)
        main_scroll.setFrameShape(QFrame.Shape.NoFrame)
        main_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        main_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content = QWidget()
        main = QVBoxLayout(content)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(12)

        grp1 = QGroupBox("TRENDING TOPICS")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(6)
        g1.setContentsMargins(14, 12, 14, 12)

        r0 = QHBoxLayout()
        r0.setSpacing(8)
        r0.addWidget(QLabel("Fokus (opsional):"))
        self.topic_input = QComboBox()
        self.topic_input.setEditable(True)
        self.topic_input.setPlaceholderText("Contoh: Teknologi, Kuliner, Komedi...")
        self.topic_input.setMinimumWidth(200)
        self.topic_input.setFixedHeight(26)
        r0.addWidget(self.topic_input, 1)
        g1.addLayout(r0)

        main.addWidget(grp1)

        btn = QHBoxLayout()
        btn.setSpacing(8)
        btn.addStretch()
        self._spinner = Spinner(12, "#F5A623")
        self._spinner.hide()
        btn.addWidget(self._spinner)
        self.gen_btn = QPushButton("Fetch & Analyze Trending")
        self.gen_btn.setProperty("class", "primary")
        self.gen_btn.setFixedWidth(220)
        self.gen_btn.setFixedHeight(28)
        self.gen_btn.clicked.connect(self._gen)
        btn.addWidget(self.gen_btn)
        main.addLayout(btn)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        self.progress.setFixedHeight(3)
        main.addWidget(self.progress)

        self.prov_lbl = QLabel("")
        main.addWidget(self.prov_lbl)

        self.ideas_lay = QVBoxLayout()
        self.ideas_lay.setSpacing(8)
        main.addLayout(self.ideas_lay)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def _gen(self):
        self.gen_btn.setEnabled(False)
        self.gen_btn.setText("Analyzing...")
        self._spinner.show()
        self.progress.setVisible(True)

        topic = self.topic_input.currentText().strip()
        self._worker = TrendWorker(topic)
        self._worker.done.connect(self._on_done)
        self._worker.error.connect(self._on_err)
        self._worker.start()

    def _on_done(self, ideas, prov):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Fetch & Analyze Trending")
        self._spinner.stop()
        self.progress.setVisible(False)
        self.prov_lbl.setText(f"Provider: {prov}")

        while self.ideas_lay.count():
            w = self.ideas_lay.takeAt(0).widget()
            if w:
                w.deleteLater()

        self._ideas = ideas
        for item in ideas:
            card = self._make_card(item)
            self.ideas_lay.addWidget(card)

        if not ideas:
            self.ideas_lay.addWidget(QLabel("Tidak ada ide ditemukan. Coba topik lain."))

    def _make_card(self, item):
        card = QFrame()
        card.setStyleSheet("""
            QFrame { background: #1A2330; border: 1px solid #2D2D30; border-radius: 4px; padding: 10px; }
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.addWidget(QLabel(item.get("title", "")))
        top.addStretch()
        score = item.get("viral_score", "B")
        top.addWidget(Badge(score))
        lay.addLayout(top)

        src = QLabel(f"Source: {item.get('source', '')}")
        src.setStyleSheet("color: #8B95A1; font-size: 9px; background: transparent;")
        lay.addWidget(src)

        summary = QLabel(item.get("summary", ""))
        summary.setWordWrap(True)
        summary.setStyleSheet("font-size: 10px; background: transparent;")
        lay.addWidget(summary)

        bottom = QHBoxLayout()
        bottom.setSpacing(4)
        bottom.addStretch()
        for label in [item.get("emotion_trigger", ""), item.get("angle", "")]:
            if label:
                tag = QLabel(label)
                tag.setStyleSheet("background: #2D2D30; color: #8B95A1; border-radius: 3px; padding: 2px 5px; font-size: 9px;")
                bottom.addWidget(tag)
        lay.addLayout(bottom)

        return card

    def _on_err(self, msg):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Fetch & Analyze Trending")
        self._spinner.stop()
        self.progress.setVisible(False)
        self.ideas_lay.addWidget(QLabel(f"Error: {msg}"))
