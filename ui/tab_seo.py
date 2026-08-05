import time

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QGroupBox, QMessageBox, QProgressBar, QFrame,
    QScrollArea, QApplication, QFileDialog, QInputDialog,
    QDialog, QTableWidget, QTableWidgetItem, QHeaderView,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

from core.seo_engine import generate_seo
from ui.components.spinner import Spinner
from ui.components.icons import Icons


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


class YouTubeUploadWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, video_path, seo_data, privacy_status):
        super().__init__()
        self.video_path = video_path
        self.seo_data = seo_data
        self.privacy_status = privacy_status

    def run(self):
        try:
            from core.youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()
            if not uploader.authenticate():
                self.error.emit("YouTube authentication failed. Please set up API credentials.")
                return
            result = uploader.upload_with_seo(
                self.video_path, self.seo_data,
                privacy_status=self.privacy_status,
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class CopyRow(QFrame):
    def __init__(self, text):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("CopyRow { background: #262C36; border: 1px solid #3A4350; border-radius: 4px; } CopyRow:hover { border-color: #4A5563; }")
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
        self._titles = []
        self._video_mode = "shorts"
        self._current_ab_test_id = None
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
        self.youtube_btn = QPushButton("Upload to YouTube")
        self.youtube_btn.setObjectName("youtubeUploadButton")
        self.youtube_btn.setFixedHeight(36)
        self.youtube_btn.clicked.connect(self._upload_to_youtube)
        exp_lay.addWidget(self.youtube_btn)
        exp_lay.addStretch()
        main.addWidget(grp_export)

        grp_ab = QGroupBox("A/B Testing")
        ab_lay = QHBoxLayout(grp_ab)
        ab_lay.setSpacing(6)
        ab_lay.setContentsMargins(14, 12, 14, 12)
        self.ab_test_btn = QPushButton(f"{Icons.FILTER} Create A/B Test")
        self.ab_test_btn.setObjectName("abTestButton")
        self.ab_test_btn.setFixedHeight(36)
        self.ab_test_btn.clicked.connect(self._create_ab_test)
        self.ab_test_btn.setEnabled(False)
        ab_lay.addWidget(self.ab_test_btn)
        self.ab_track_btn = QPushButton(f"{Icons.CHART} Track Impression")
        self.ab_track_btn.setObjectName("abTrackButton")
        self.ab_track_btn.setFixedHeight(36)
        self.ab_track_btn.clicked.connect(self._track_impression)
        self.ab_track_btn.setEnabled(False)
        ab_lay.addWidget(self.ab_track_btn)
        self.ab_results_btn = QPushButton(f"{Icons.STAR} View A/B Results")
        self.ab_results_btn.setObjectName("abResultsButton")
        self.ab_results_btn.setFixedHeight(36)
        self.ab_results_btn.clicked.connect(self._view_ab_results)
        ab_lay.addWidget(self.ab_results_btn)
        ab_lay.addStretch()
        main.addWidget(grp_ab)

        self.copy_all_btn = QPushButton(f"{Icons.COPY} Copy All for YouTube")
        self.copy_all_btn.setObjectName("copyAllButton")
        self.copy_all_btn.setFixedHeight(28)
        self.copy_all_btn.clicked.connect(self._copy_all_for_youtube)
        main.addWidget(self.copy_all_btn)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def set_data(self, topic, script):
        self._topic = topic
        self._script = script
        self._video_mode = topic.get("video_mode", "shorts")
        self.title_lbl.setText(topic.get("title", "-"))
        self.sum_lbl.setText(topic.get("summary", "-"))

    def get_seo_data(self):
        return {
            "titles": list(self._titles),
            "description": self.desc.toPlainText(),
            "keywords": list(self._keywords),
            "hashtags": list(self._hashtags),
        }

    def set_seo_data(self, data):
        if not data:
            return
        self._titles = data.get("titles", [])
        self._keywords = data.get("keywords", [])
        self._hashtags = data.get("hashtags", [])
        self.desc.setPlainText(data.get("description", ""))
        while self.titles_lay.count():
            w = self.titles_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        for t in self._titles:
            self.titles_lay.addWidget(CopyRow(t))
        self.kw_chips.set(self._keywords)
        self.ht_chips.set(self._hashtags, "#")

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
        self._titles = result.get("titles", [])
        for t in self._titles:
            self.titles_lay.addWidget(CopyRow(t))
        self.desc.setPlainText(result.get("description", ""))
        self._keywords = result.get("keywords", [])
        self._hashtags = result.get("hashtags", [])
        self.kw_chips.set(self._keywords)
        self.ht_chips.set(self._hashtags, "#")
        self.ab_test_btn.setEnabled(len(self._titles) >= 2)
        self._notify(prov)

    def _on_err(self, msg):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("Generate SEO")
        self._spinner.stop()
        self.progress.setVisible(False)
        QMessageBox.critical(self, "Error", msg)

    def _create_ab_test(self):
        if not self._titles or len(self._titles) < 2:
            QMessageBox.warning(self, "Peringatan", "Minimal 2 title variants dibutuhkan untuk A/B test!")
            return

        from core.ab_testing import ABTestingManager
        ab_manager = ABTestingManager()

        video_id = getattr(self, '_video_id', None) or f"video_{int(time.time())}"

        test_id = ab_manager.create_test(
            video_id=video_id,
            titles=self._titles[:5],
            description=self.desc.toPlainText()[:200] if self.desc.toPlainText() else None
        )

        self._current_ab_test_id = test_id

        QMessageBox.information(
            self, "A/B Test Created",
            f"A/B test berhasil dibuat!\n\n"
            f"Test ID: {test_id}\n"
            f"Variants: {len(self._titles[:5])} titles\n"
            f"Duration: 7 days\n\n"
            f"Gunakan link test untuk tracking impressions."
        )

        self.ab_track_btn.setEnabled(True)

    def _track_impression(self):
        if not self._current_ab_test_id:
            QMessageBox.warning(self, "Peringatan", "Buat A/B test terlebih dahulu!")
            return

        from core.ab_testing import ABTestingManager
        ab_manager = ABTestingManager()

        results = ab_manager.get_test_results(self._current_ab_test_id)
        if not results:
            return

        variants = results.get("variants", [])
        variant_titles = [v["title"] for v in variants]

        title, ok = QInputDialog.getItem(
            self, "Track Impression", "Pilih title yang ditampilkan:",
            variant_titles, 0, False
        )

        if ok and title:
            clicked = QMessageBox.question(
                self, "Track Click",
                "Apakah user mengklik title ini?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            ) == QMessageBox.StandardButton.Yes

            ab_manager.record_impression(self._current_ab_test_id, title, clicked)

            QMessageBox.information(self, "Tracked", f"Impression untuk '{title}' berhasil dicatat!")

    def _view_ab_results(self):
        from core.ab_testing import ABTestingManager
        ab_manager = ABTestingManager()

        tests = ab_manager.get_all_tests()

        if not tests:
            QMessageBox.information(self, "Info", "Belum ada A/B test yang dibuat.")
            return

        test_names = [f"{t['test_id']} - {t.get('description', 'No description')}" for t in tests]
        test_name, ok = QInputDialog.getItem(
            self, "Select Test", "Pilih A/B test:", test_names, 0, False
        )

        if ok and test_name:
            test_id = test_name.split(" - ")[0]
            results = ab_manager.get_test_results(test_id)
            self._show_results_dialog(results)

    def _show_results_dialog(self, results):
        dialog = QDialog(self)
        dialog.setWindowTitle("A/B Test Results")
        dialog.setMinimumSize(500, 400)

        layout = QVBoxLayout(dialog)

        info_label = QLabel(f"Test ID: {results.get('test_id', '')}\n"
                           f"Status: {results.get('status', '')}\n"
                           f"Created: {results.get('created_at', '')}")
        layout.addWidget(info_label)

        table = QTableWidget()
        variants = results.get("variants", [])
        table.setRowCount(len(variants))
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["Title", "Impressions", "Clicks", "CTR"])

        for i, v in enumerate(variants):
            table.setItem(i, 0, QTableWidgetItem(v.get("title", "")))
            table.setItem(i, 1, QTableWidgetItem(str(v.get("impressions", 0))))
            table.setItem(i, 2, QTableWidgetItem(str(v.get("clicks", 0))))
            table.setItem(i, 3, QTableWidgetItem(f"{v.get('ctr', 0):.2f}%"))

        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(table)

        from core.ab_testing import ABTestingManager
        ab_manager = ABTestingManager()
        winner = ab_manager.get_winner(results.get("test_id"))
        if winner:
            winner_label = QLabel(f"{Icons.STAR} Winner: {winner.get('winner_title', '')}\n"
                                f"CTR: {winner.get('winner_ctr', 0):.2f}%\n"
                                f"Confidence: {winner.get('confidence', 0)*100:.1f}%")
            winner_label.setStyleSheet("color: #4FBF8B; font-weight: bold;")
            layout.addWidget(winner_label)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.close)
        layout.addWidget(close_btn)

        dialog.exec()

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

    def _copy_all_for_youtube(self):
        title = self.title_lbl.text() if self.title_lbl.text() != "-" else ""
        description = self.desc.toPlainText()
        tag_list = self._hashtags if self._hashtags else []

        parts = []
        if title:
            parts.append(title)
        if description:
            parts.append(description)
        if tag_list:
            formatted_tags = " ".join(f"#{t}" for t in tag_list)
            parts.append(formatted_tags)

        full_text = "\n\n".join(parts)

        if full_text:
            QApplication.clipboard().setText(full_text)
            self.copy_all_btn.setText("✓ Copied!")
            QTimer.singleShot(2000, lambda: self.copy_all_btn.setText(f"{Icons.COPY} Copy All for YouTube"))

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
            timeline = getattr(self, "_timeline", [])
            export_csv_timeline(timeline, path)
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

    def _upload_to_youtube(self):
        if not self._titles and not self.desc.toPlainText():
            QMessageBox.warning(self, "Peringatan", "Generate SEO terlebih dahulu!")
            return

        video_path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Video", "", "Video Files (*.mp4 *.avi *.mov *.mkv)"
        )
        if not video_path:
            return

        privacy_items = ["Private", "Unlisted", "Public"]
        privacy, ok = QInputDialog.getItem(
            self, "Privacy Status", "Pilih privacy:", privacy_items, 0, False
        )
        if not ok:
            return

        privacy_map = {"Private": "private", "Unlisted": "unlisted", "Public": "public"}

        self.youtube_btn.setEnabled(False)
        self.youtube_btn.setText("Uploading...")

        seo_data = {
            "titles": self._titles if self._titles else [self.title_lbl.text()],
            "description": self.desc.toPlainText(),
            "keywords": self._keywords if self._keywords else [],
            "hashtags": self._hashtags if self._hashtags else [],
        }

        self._upload_worker = YouTubeUploadWorker(video_path, seo_data, privacy_map[privacy])
        self._upload_worker.finished.connect(self._on_upload_done)
        self._upload_worker.error.connect(self._on_upload_error)
        self._upload_worker.start()

    def _on_upload_done(self, result):
        self.youtube_btn.setEnabled(True)
        self.youtube_btn.setText("Upload to YouTube")
        if result.get("success"):
            url = result.get("url", "")
            QMessageBox.information(
                self, "Upload Berhasil",
                f"Video berhasil di-upload!\n\nURL: {url}\n\n"
                f"Video ID: {result.get('video_id', '')}",
            )
        else:
            QMessageBox.critical(self, "Error", f"Gagal upload: {result.get('error', 'Unknown error')}")

    def _on_upload_error(self, error_msg):
        self.youtube_btn.setEnabled(True)
        self.youtube_btn.setText("Upload to YouTube")
        QMessageBox.critical(self, "Error", f"Upload gagal: {error_msg}")

    def _notify(self, prov):
        if not prov or prov == "N/A":
            return
        w = self.parent()
        while w:
            if hasattr(w, "notify_provider"):
                w.notify_provider(prov)
                break
            w = w.parent()
