from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QGroupBox, QMessageBox, QProgressBar, QFrame,
    QScrollArea, QApplication,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from core.seo_engine import generate_seo
from ui.components.spinner import Spinner


class Worker(QThread):
    done = pyqtSignal(dict, str)
    err = pyqtSignal(str)
    def __init__(self, title, summary, script):
        super().__init__()
        self.title = title
        self.summary = summary
        self.script = script
    def run(self):
        try:
            r, p, err = generate_seo(self.title, self.summary, self.script)
            if r is None:
                self.err.emit(err or "Tidak ada respons dari AI.")
                return
            self.done.emit(r, p or "N/A")
        except Exception as e:
            self.err.emit(str(e))


class CopyRow(QFrame):
    def __init__(self, text):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("CopyRow { background: #0D1117; border: 1px solid #2D2D30; border-radius: 4px; } CopyRow:hover { border-color: #3D4E60; }")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 8, 8)
        lay.setSpacing(8)
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(lbl, 1)
        b = QPushButton("Copy")
        b.setProperty("class", "secondary")
        b.setFixedWidth(48)
        b.setFixedHeight(24)
        b.clicked.connect(lambda: QApplication.clipboard().setText(text))
        lay.addWidget(b)


class Chips(QWidget):
    def __init__(self):
        super().__init__()
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(6)
        self._lay.addStretch()

    def set(self, items, prefix=""):
        while self._lay.count() > 1:
            w = self._lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        for item in items:
            lbl = QLabel(f"{prefix}{item}")
            lbl.setStyleSheet("background: #F5A62315; color: #F5A623; border: 1px solid #F5A62333; padding: 3px 10px; border-radius: 10px; font-size: 10px;")
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._lay.insertWidget(self._lay.count() - 1, lbl)


class TabSeo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._topic = {}
        self._script = ""
        self._keywords = []
        self._hashtags = []
        self._video_mode = "shorts"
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

        grp1 = QGroupBox("Informasi Video")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(4)
        g1.setContentsMargins(14, 12, 14, 12)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        r1.addWidget(QLabel("Judul:"))
        self.title_lbl = QLabel("-")
        self.title_lbl.setStyleSheet("font-weight: bold;")
        r1.addWidget(self.title_lbl, 1)
        g1.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(QLabel("Ringkasan:"))
        self.sum_lbl = QLabel("-")
        self.sum_lbl.setWordWrap(True)
        r2.addWidget(self.sum_lbl, 1)
        g1.addLayout(r2)

        main.addWidget(grp1)

        btn = QHBoxLayout()
        btn.addStretch()
        self._spinner = Spinner(12, "#F5A623")
        self._spinner.hide()
        btn.addWidget(self._spinner)
        self.gen_btn = QPushButton("Generate SEO")
        self.gen_btn.setProperty("class", "primary")
        self.gen_btn.setFixedWidth(160)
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

        grp2 = QGroupBox("Alternatif Judul")
        self.titles_lay = QVBoxLayout(grp2)
        self.titles_lay.setSpacing(6)
        self.titles_lay.setContentsMargins(14, 12, 14, 12)
        main.addWidget(grp2)

        grp3 = QGroupBox("Deskripsi")
        g3 = QVBoxLayout(grp3)
        g3.setSpacing(6)
        g3.setContentsMargins(14, 12, 14, 12)
        self.desc = QTextEdit()
        self.desc.setReadOnly(True)
        self.desc.setMaximumHeight(72)
        g3.addWidget(self.desc)
        db = QPushButton("Copy Deskripsi")
        db.setProperty("class", "secondary")
        db.setFixedWidth(100)
        db.setFixedHeight(24)
        db.clicked.connect(self._copy_desc)
        g3.addWidget(db, alignment=Qt.AlignmentFlag.AlignRight)
        main.addWidget(grp3)

        grp4 = QGroupBox("Keywords")
        grp4_lay = QVBoxLayout(grp4)
        grp4_lay.setSpacing(6)
        grp4_lay.setContentsMargins(14, 12, 14, 12)
        self.kw_chips = Chips()
        grp4_lay.addWidget(self.kw_chips)
        kw_btn_row = QHBoxLayout()
        kw_btn_row.addStretch()
        self.copy_kw_btn = QPushButton("Copy Keywords")
        self.copy_kw_btn.setProperty("class", "secondary")
        self.copy_kw_btn.setFixedWidth(110)
        self.copy_kw_btn.setFixedHeight(24)
        self.copy_kw_btn.clicked.connect(self._copy_keywords)
        kw_btn_row.addWidget(self.copy_kw_btn)
        grp4_lay.addLayout(kw_btn_row)
        main.addWidget(grp4)

        grp5 = QGroupBox("Hashtag")
        grp5_lay = QVBoxLayout(grp5)
        grp5_lay.setSpacing(6)
        grp5_lay.setContentsMargins(14, 12, 14, 12)
        self.ht_chips = Chips()
        grp5_lay.addWidget(self.ht_chips)
        ht_btn_row = QHBoxLayout()
        ht_btn_row.addStretch()
        self.copy_ht_btn = QPushButton("Copy Hashtags")
        self.copy_ht_btn.setProperty("class", "secondary")
        self.copy_ht_btn.setFixedWidth(110)
        self.copy_ht_btn.setFixedHeight(24)
        self.copy_ht_btn.clicked.connect(self._copy_hashtags)
        ht_btn_row.addWidget(self.copy_ht_btn)
        grp5_lay.addLayout(ht_btn_row)
        main.addWidget(grp5)

        grp_export = QGroupBox("Export")
        exp_lay = QHBoxLayout(grp_export)
        exp_lay.setSpacing(6)
        exp_lay.setContentsMargins(14, 12, 14, 12)
        export_txt = QPushButton("Report (.txt)")
        export_txt.setProperty("class", "secondary")
        export_txt.setFixedHeight(24)
        export_txt.clicked.connect(self._export_txt)
        exp_lay.addWidget(export_txt)
        export_csv = QPushButton("Timeline (.csv)")
        export_csv.setProperty("class", "secondary")
        export_csv.setFixedHeight(24)
        export_csv.clicked.connect(self._export_csv)
        exp_lay.addWidget(export_csv)
        export_json = QPushButton("All (.json)")
        export_json.setProperty("class", "secondary")
        export_json.setFixedHeight(24)
        export_json.clicked.connect(self._export_json)
        exp_lay.addWidget(export_json)
        export_srt = QPushButton("Subtitle (.srt)")
        export_srt.setProperty("class", "secondary")
        export_srt.setFixedHeight(24)
        export_srt.clicked.connect(self._export_srt)
        exp_lay.addWidget(export_srt)
        export_edl = QPushButton("EDL")
        export_edl.setProperty("class", "secondary")
        export_edl.setFixedHeight(24)
        export_edl.clicked.connect(self._export_edl)
        exp_lay.addWidget(export_edl)
        export_chapters = QPushButton("Chapters")
        export_chapters.setProperty("class", "secondary")
        export_chapters.setFixedHeight(24)
        export_chapters.clicked.connect(self._export_chapters)
        exp_lay.addWidget(export_chapters)
        export_srt_long = QPushButton("SRT (Long)")
        export_srt_long.setProperty("class", "secondary")
        export_srt_long.setFixedHeight(24)
        export_srt_long.clicked.connect(self._export_srt_long)
        exp_lay.addWidget(export_srt_long)
        exp_lay.addStretch()
        main.addWidget(grp_export)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def set_data(self, topic, script):
        self._topic = topic
        self._script = script
        self._video_mode = topic.get("video_mode", "shorts")
        self.title_lbl.setText(topic.get("title", "-"))
        self.sum_lbl.setText(topic.get("summary", "-"))

    def _gen(self):
        if not self._topic:
            QMessageBox.warning(self, "Peringatan", "Selesaikan Tahap 1 & 2.")
            return
        if not self._script.strip():
            QMessageBox.warning(self, "Peringatan", "Generate naskah di Tab 2.")
            return
        self.gen_btn.setEnabled(False)
        self.gen_btn.setText("Generating...")
        self._spinner.start()
        self.progress.setVisible(True)
        self.prov_lbl.setText("Menghubungi AI...")

        self._worker = Worker(
            self._topic.get("title", ""),
            self._topic.get("summary", ""),
            self._script,
        )
        self._worker.done.connect(self._on_done)
        self._worker.err.connect(self._on_err)
        self._worker.start()

    def _on_done(self, result, prov):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Generate SEO")
        self._spinner.stop()
        self.progress.setVisible(False)
        self.prov_lbl.setText(f"Provider: {prov}")

        while self.titles_lay.count():
            w = self.titles_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        for t in result.get("titles", []):
            self.titles_lay.addWidget(CopyRow(t))
        self.desc.setPlainText(result.get("description", ""))
        self._keywords = result.get("keywords", [])
        self._hashtags = result.get("hashtags", [])
        self.kw_chips.set(self._keywords)
        self.ht_chips.set(self._hashtags, "#")
        self._notify(prov)

    def _on_err(self, msg):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Generate SEO")
        self._spinner.stop()
        self.progress.setVisible(False)
        QMessageBox.critical(self, "Error", msg)

    def _copy_desc(self):
        t = self.desc.toPlainText()
        if t:
            QApplication.clipboard().setText(t)

    def _copy_keywords(self):
        if self._keywords:
            QApplication.clipboard().setText(", ".join(self._keywords))

    def _copy_hashtags(self):
        if self._hashtags:
            text = " ".join(f"#{h}" for h in self._hashtags)
            QApplication.clipboard().setText(text)

    def _export_txt(self):
        from core.export_engine import export_text_report
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Report", "report.txt", "Text (*.txt)")
        if path:
            topic = self._topic
            script = self._script
            titles = []
            for i in range(self.titles_lay.count()):
                w = self.titles_lay.itemAt(i).widget()
                if w and hasattr(w, 'text'):
                    titles.append(w.text())
            seo = {"titles": titles, "description": self.desc.toPlainText(), "keywords": self._keywords, "hashtags": self._hashtags}
            export_text_report(topic, script, seo, [], path)
            QMessageBox.information(self, "Exported", f"Report saved to {path}")

    def _export_csv(self):
        from core.export_engine import export_csv_timeline
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Timeline", "timeline.csv", "CSV (*.csv)")
        if path:
            export_csv_timeline([], path)
            QMessageBox.information(self, "Exported", f"Timeline saved to {path}")

    def _export_json(self):
        from core.export_engine import export_all_json
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export All", "contentforge_export.json", "JSON (*.json)")
        if path:
            titles = []
            for i in range(self.titles_lay.count()):
                w = self.titles_lay.itemAt(i).widget()
                if w and hasattr(w, 'text'):
                    titles.append(w.text())
            seo = {"titles": titles, "description": self.desc.toPlainText(), "keywords": self._keywords, "hashtags": self._hashtags}
            export_all_json(self._topic, self._script, seo, [], {}, path)
            QMessageBox.information(self, "Exported", f"All data saved to {path}")

    def _export_srt(self):
        from core.export_engine import export_srt
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Subtitle", "subtitle.srt", "SRT (*.srt)")
        if path:
            timeline = getattr(self, "_timeline", [])
            export_srt(timeline, self._script, path)
            QMessageBox.information(self, "Exported", f"Subtitle saved to {path}")

    def _export_edl(self):
        from core.export_engine import export_edl
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export EDL", "timeline.edl", "EDL (*.edl)")
        if path:
            timeline = getattr(self, "_timeline", [])
            export_edl(timeline, path)
            QMessageBox.information(self, "Exported", f"EDL saved to {path}")

    def set_timeline(self, timeline):
        self._timeline = timeline

    def _export_chapters(self):
        from core.export_engine import export_chapter_markers
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Chapter Markers", "chapters.txt", "Text (*.txt)")
        if path:
            timeline = getattr(self, "_timeline", [])
            export_chapter_markers(timeline, path)
            QMessageBox.information(self, "Exported", f"Chapter markers saved to {path}")

    def _export_srt_long(self):
        from core.export_engine import export_srt_long
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export SRT (Long)", "subtitle_long.srt", "SRT (*.srt)")
        if path:
            timeline = getattr(self, "_timeline", [])
            export_srt_long(timeline, self._script, path)
            QMessageBox.information(self, "Exported", f"Long-form SRT saved to {path}")

    def _notify(self, prov):
        if not prov or prov == "N/A":
            return
        w = self.parent()
        while w:
            if hasattr(w, "notify_provider"):
                w.notify_provider(prov)
                break
            w = w.parent()
