from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QProgressBar, QGroupBox, QFrame, QScrollArea, QComboBox,
    QLineEdit, QMessageBox, QApplication, QSplitter
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from ui.components.badge import Badge
from ui.components.spinner import Spinner


class CompetitorWorker(QThread):
    done = pyqtSignal(dict, str)
    error = pyqtSignal(str)

    def __init__(self, query, niche=""):
        super().__init__()
        self.query = query
        self.niche = niche

    def run(self):
        from core.competitor_engine import analyze_competitors
        result, prov, err = analyze_competitors(self.query, self.niche)
        if err:
            self.error.emit(err)
        else:
            self.done.emit(result, prov or "N/A")


class TabCompetitor(QWidget):
    def __init__(self):
        super().__init__()
        self._result = {}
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

        grp1 = QGroupBox("COMPETITOR ANALYSIS")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(6)
        g1.setContentsMargins(14, 12, 14, 12)

        r0 = QHBoxLayout()
        r0.setSpacing(8)
        r0.addWidget(QLabel("Query/Niche:"))
        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Contoh: cara membuat konten viral, tutorial masak, etc.")
        self.query_input.setFixedHeight(26)
        r0.addWidget(self.query_input, 1)
        g1.addLayout(r0)

        r0b = QHBoxLayout()
        r0b.setSpacing(8)
        r0b.addWidget(QLabel("Niche (opsional):"))
        self.niche_input = QComboBox()
        self.niche_input.setEditable(True)
        self.niche_input.setPlaceholderText("Pilih atau ketik niche...")
        self.niche_input.addItems([
            "Teknologi", "Kuliner", "Komedi", "Edukasi", "Olahraga",
            "Kecantikan", "Kesehatan", "Travel", "Gaming", "Bisnis"
        ])
        self.niche_input.setMinimumWidth(200)
        self.niche_input.setFixedHeight(26)
        r0b.addWidget(self.niche_input, 1)
        g1.addLayout(r0b)

        main.addWidget(grp1)

        btn = QHBoxLayout()
        btn.setSpacing(8)
        btn.addStretch()
        self._spinner = Spinner(12, "#F5A623")
        self._spinner.hide()
        btn.addWidget(self._spinner)
        self.gen_btn = QPushButton("Analyze Competitors")
        self.gen_btn.setProperty("class", "primary")
        self.gen_btn.setFixedWidth(200)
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

        splitter = QSplitter(Qt.Orientation.Horizontal)

        comp_widget = QWidget()
        comp_layout = QVBoxLayout(comp_widget)
        comp_layout.setContentsMargins(0, 0, 0, 0)
        comp_layout.setSpacing(6)
        comp_layout.addWidget(QLabel("Kompetitor"))
        self.comp_scroll = QScrollArea()
        self.comp_scroll.setWidgetResizable(True)
        self.comp_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.comp_container = QWidget()
        self.comp_lay = QVBoxLayout(self.comp_container)
        self.comp_lay.setSpacing(6)
        self.comp_lay.addStretch()
        self.comp_scroll.setWidget(self.comp_container)
        comp_layout.addWidget(self.comp_scroll)
        splitter.addWidget(comp_widget)

        analysis_widget = QWidget()
        analysis_layout = QVBoxLayout(analysis_widget)
        analysis_layout.setContentsMargins(0, 0, 0, 0)
        analysis_layout.setSpacing(6)
        analysis_layout.addWidget(QLabel("Analisis & Ide Konten"))
        self.analysis_edit = QTextEdit()
        self.analysis_edit.setReadOnly(True)
        self.analysis_edit.setPlaceholderText("Analisis akan muncul di sini...")
        analysis_layout.addWidget(self.analysis_edit)
        splitter.addWidget(analysis_widget)

        splitter.setSizes([300, 400])
        main.addWidget(splitter, 1)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def set_from_topic(self, topic_data):
        title = topic_data.get("title", "")
        if title:
            self.query_input.setText(title)

    def _gen(self):
        query = self.query_input.text().strip()
        if not query:
            QMessageBox.warning(self, "Peringatan", "Masukkan query atau topik untuk dianalisis.")
            return
        self.gen_btn.setEnabled(False)
        self.gen_btn.setText("Analyzing...")
        self._spinner.show()
        self.progress.setVisible(True)

        niche = self.niche_input.currentText().strip()
        self._worker = CompetitorWorker(query, niche)
        self._worker.done.connect(self._on_done)
        self._worker.error.connect(self._on_err)
        self._worker.start()

    def _on_done(self, result, prov):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Analyze Competitors")
        self._spinner.stop()
        self.progress.setVisible(False)
        self.prov_lbl.setText(f"Provider: {prov}")
        self._result = result

        while self.comp_lay.count():
            w = self.comp_lay.takeAt(0).widget()
            if w:
                w.deleteLater()

        competitors = result.get("competitors", [])
        raw = result.get("raw_competitors", [])
        display = competitors if competitors else raw

        for c in display:
            card = self._make_comp_card(c)
            self.comp_lay.addWidget(card)
        self.comp_lay.addStretch()

        analysis = result.get("analysis", {})
        analysis_text = ""
        if analysis.get("niche_gaps"):
            analysis_text += "## Niche Gaps:\n" + analysis["niche_gaps"] + "\n\n"
        if analysis.get("trending_hooks"):
            analysis_text += "## Trending Hooks:\n" + analysis["trending_hooks"] + "\n\n"
        if analysis.get("content_ideas"):
            analysis_text += "## Ide Konten:\n" + analysis["content_ideas"] + "\n\n"
        if analysis.get("unique_angle"):
            analysis_text += "## Unique Angle:\n" + analysis["unique_angle"] + "\n\n"
        self.analysis_edit.setPlainText(analysis_text or "Analisis tidak tersedia.")

    def _make_comp_card(self, comp):
        card = QFrame()
        card.setStyleSheet("""
            QFrame { background: #262C36; border: 1px solid #3A4350; border-radius: 4px; padding: 10px; }
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)

        top = QHBoxLayout()
        title = QLabel(comp.get("title", "Untitled"))
        title.setWordWrap(True)
        title.setStyleSheet("font-weight: 600; font-size: 10px;")
        top.addWidget(title, 1)
        lay.addLayout(top)

        channel = comp.get("channel", comp.get("uploader", ""))
        if channel:
            ch_lbl = QLabel(f"Channel: {channel}")
            ch_lbl.setStyleSheet("color: #8B95A1; font-size: 9px; background: transparent;")
            lay.addWidget(ch_lbl)

        views = comp.get("views", "")
        if views:
            v_lbl = QLabel(f"Views: {views:,}" if isinstance(views, int) else f"Views: {views}")
            v_lbl.setStyleSheet("color: #8B95A1; font-size: 9px; background: transparent;")
            lay.addWidget(v_lbl)

        strengths = comp.get("strengths", "")
        weaknesses = comp.get("weaknesses", "")
        if strengths:
            s_lbl = QLabel(f"+ {strengths}")
            s_lbl.setStyleSheet("color: #4FBF8B; font-size: 9px; background: transparent;")
            lay.addWidget(s_lbl)
        if weaknesses:
            w_lbl = QLabel(f"- {weaknesses}")
            w_lbl.setStyleSheet("color: #E55A5A; font-size: 9px; background: transparent;")
            lay.addWidget(w_lbl)

        return card

    def _on_err(self, msg):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Analyze Competitors")
        self._spinner.stop()
        self.progress.setVisible(False)
        QMessageBox.critical(self, "Error", msg)
