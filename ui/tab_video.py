import os
import requests
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QGroupBox, QGridLayout, QScrollArea,
    QFrame, QProgressBar, QMessageBox, QSplitter, QFileDialog,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QUrl
from PyQt6.QtGui import QPixmap, QDesktopServices, QImage

from core.video_scraper import generate_keywords, search_videos
from core.timeline_engine import generate_timeline
from ui.components.spinner import Spinner


class KWWorker(QThread):
    done = pyqtSignal(list, str, dict)
    err = pyqtSignal(str)
    def __init__(self, text):
        super().__init__()
        self.text = text
    def run(self):
        try:
            k, categorized, p, error = generate_keywords(self.text)
            if error and not k:
                self.err.emit(error)
                return
            self.done.emit(k, p or "N/A", categorized)
        except Exception as e:
            self.err.emit(str(e))


class SearchWorker(QThread):
    done = pyqtSignal(dict)
    err = pyqtSignal(str)
    platform_done = pyqtSignal(str, list)
    def __init__(self, q, platforms):
        super().__init__()
        self.q = q
        self.platforms = platforms
    def run(self):
        try:
            r = search_videos(self.q, self.platforms)
            for p, v in r.items():
                self.platform_done.emit(p, v)
            self.done.emit(r)
        except Exception as e:
            self.err.emit(str(e))


class TimelineWorker(QThread):
    done = pyqtSignal(list, str)
    err = pyqtSignal(str)
    def __init__(self, script, video_mode="shorts"):
        super().__init__()
        self.script = script
        self.video_mode = video_mode
    def run(self):
        try:
            timeline, provider, error = generate_timeline(self.script, self.video_mode)
            if error and not timeline:
                self.err.emit(error)
                return
            self.done.emit(timeline, provider or "N/A")
        except Exception as e:
            self.err.emit(str(e))


class ThumbLoader(QThread):
    loaded = pyqtSignal(QPixmap)
    def __init__(self, url):
        super().__init__()
        self.url = url
    def run(self):
        try:
            r = requests.get(self.url, timeout=10)
            if r.status_code == 200:
                img = QImage()
                img.loadFromData(r.content)
                if not img.isNull():
                    self.loaded.emit(QPixmap.fromImage(img))
        except Exception:
            pass


class DownloadWorker(QThread):
    progress = pyqtSignal(int)
    done = pyqtSignal(str)
    err = pyqtSignal(str)
    def __init__(self, url, filepath):
        super().__init__()
        self.url = url
        self.filepath = filepath
    def run(self):
        try:
            resp = requests.get(self.url, stream=True, timeout=60)
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0))
            downloaded = 0
            with open(self.filepath, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        self.progress.emit(int(downloaded * 100 / total))
            self.done.emit(self.filepath)
        except Exception as e:
            self.err.emit(str(e))


P_COLORS = {"YouTube": "#FF4444", "TikTok": "#25F4EE", "Instagram": "#E1306C"}


class VCard(QFrame):
    def __init__(self, data):
        super().__init__()
        self.data = data
        self._loader = None
        self._dl_worker = None
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFixedWidth(200)
        self.setFixedHeight(240)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            VCard { background: #1C2128; border: 1px solid #2A3138; border-radius: 8px; padding: 6px; }
            VCard:hover { border-color: #3D4650; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        self.thumb = QLabel()
        self.thumb.setFixedSize(QSize(188, 106))
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setStyleSheet("background: #0D1117; border-radius: 4px; color: #4A5561; font-size: 10px;")
        self.thumb.setText("•••")
        lay.addWidget(self.thumb)

        url = data.get("thumbnail", "")
        if url:
            self._loader = ThumbLoader(url)
            self._loader.loaded.connect(self._set_thumb)
            self._loader.start()

        title = QLabel(data.get("title", "?")[:55])
        title.setWordWrap(True)
        title.setStyleSheet("font-weight: 600; font-size: 11px; background: transparent; color: #E8EAED;")
        lay.addWidget(title)

        ch = data.get("channel", "")
        if ch:
            cl = QLabel(ch[:35])
            cl.setStyleSheet("color: #5A6370; font-size: 10px; background: transparent;")
            lay.addWidget(cl)

        if data.get("duration"):
            dur_lbl = QLabel(f"Durasi: {data['duration']}")
            dur_lbl.setStyleSheet("color: #8B95A1; font-size: 10px; background: transparent;")
            lay.addWidget(dur_lbl)

        bot = QHBoxLayout()
        plat = data.get("platform", "")
        pc = P_COLORS.get(plat, "#5A6370")
        badge = QLabel(plat)
        badge.setStyleSheet(f"background: {pc}22; color: {pc}; border: 1px solid {pc}44; border-radius: 3px; font-size: 9px; font-weight: 700; padding: 1px 5px;")
        bot.addWidget(badge)
        bot.addStretch()

        if data.get("downloadable") and data.get("direct_video_url"):
            dl_btn = QPushButton("⬇")
            dl_btn.setFixedSize(22, 22)
            dl_btn.setToolTip("Download video")
            dl_btn.setStyleSheet("background: #4FBF8B22; color: #4FBF8B; border: 1px solid #4FBF8B44; border-radius: 3px; font-size: 11px;")
            dl_btn.clicked.connect(self._download_video)
            bot.addWidget(dl_btn)

        copy_link_btn = QPushButton("🔗")
        copy_link_btn.setFixedSize(22, 22)
        copy_link_btn.setToolTip("Copy link")
        copy_link_btn.setStyleSheet("background: #2A3138; color: #8B95A1; border: none; border-radius: 3px; font-size: 11px;")
        copy_link_btn.clicked.connect(self._copy_link)
        bot.addWidget(copy_link_btn)

        ob = QPushButton("↗")
        ob.setFixedSize(22, 22)
        ob.setStyleSheet("background: #2A3138; color: #8B95A1; border: none; border-radius: 3px; font-size: 11px;")
        ob.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(data.get("url", ""))))
        bot.addWidget(ob)
        lay.addLayout(bot)

        self._dl_progress = QProgressBar()
        self._dl_progress.setRange(0, 100)
        self._dl_progress.setFixedHeight(3)
        self._dl_progress.setVisible(False)
        lay.addWidget(self._dl_progress)

    def _set_thumb(self, p):
        self.thumb.setPixmap(p.scaled(QSize(188, 106), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def _copy_link(self):
        from PyQt6.QtWidgets import QApplication
        url = self.data.get("url", "")
        QApplication.clipboard().setText(url)

    def _download_video(self):
        direct_url = self.data.get("direct_video_url", "")
        if not direct_url:
            return
        default_name = f"video_{self.data.get('video_id', 'unknown')}.mp4"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Simpan Video", default_name, "Video (*.mp4)"
        )
        if not filepath:
            return
        self._dl_progress.setVisible(True)
        self._dl_progress.setValue(0)
        self._dl_worker = DownloadWorker(direct_url, filepath)
        self._dl_worker.progress.connect(self._dl_progress.setValue)
        self._dl_worker.done.connect(self._on_dl_done)
        self._dl_worker.err.connect(self._on_dl_err)
        self._dl_worker.start()

    def _on_dl_done(self, path):
        self._dl_progress.setVisible(False)
        QMessageBox.information(self, "Downloaded", f"Video tersimpan ke:\n{path}")

    def _on_dl_err(self, msg):
        self._dl_progress.setVisible(False)
        QMessageBox.critical(self, "Download Error", f"Gagal download: {msg}")


class TabVideo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._kw_worker = None
        self._tl_worker = None
        self._search_worker = None
        self._script_text = ""
        self._all_kws = []
        self._timeline_data = []
        self._video_mode = "shorts"
        self._init_ui()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(8)

        grp_search = QGroupBox("Pencarian Video")
        g_search = QVBoxLayout(grp_search)
        g_search.setSpacing(10)
        g_search.setContentsMargins(10, 8, 10, 10)

        kw = QHBoxLayout()
        kw.setSpacing(6)
        kw.addWidget(QLabel("Keyword:"))
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Masukkan keyword untuk cari footage...")
        kw.addWidget(self.keyword_input, 1)
        self.auto_btn = QPushButton("Auto dari Naskah")
        self.auto_btn.setProperty("class", "secondary")
        self.auto_btn.setFixedWidth(130)
        self.auto_btn.clicked.connect(self._auto_kw)
        kw.addWidget(self.auto_btn)
        g_search.addLayout(kw)

        plat = QHBoxLayout()
        plat.setSpacing(10)
        plat.addWidget(QLabel("Platform:"))
        self.cb_yt = QCheckBox("YouTube")
        self.cb_yt.setChecked(True)
        plat.addWidget(self.cb_yt)
        self.cb_tt = QCheckBox("TikTok")
        plat.addWidget(self.cb_tt)
        self.cb_ig = QCheckBox("Instagram")
        plat.addWidget(self.cb_ig)
        self.cb_pexels = QCheckBox("Pexels")
        plat.addWidget(self.cb_pexels)
        self.cb_pixabay = QCheckBox("Pixabay")
        plat.addWidget(self.cb_pixabay)
        self.cb_x = QCheckBox("X")
        plat.addWidget(self.cb_x)
        plat.addStretch()
        self._s_spinner = Spinner(14, "#E8A33D")
        self._s_spinner.hide()
        plat.addWidget(self._s_spinner)
        self.search_btn = QPushButton("  Cari Video")
        self.search_btn.setProperty("class", "primary")
        self.search_btn.setFixedWidth(150)
        self.search_btn.clicked.connect(self._search)
        plat.addWidget(self.search_btn)
        g_search.addLayout(plat)
        main.addWidget(grp_search)

        grp_kw = QGroupBox("Keyword dari Naskah")
        g_kw = QVBoxLayout(grp_kw)
        g_kw.setSpacing(6)
        g_kw.setContentsMargins(10, 8, 10, 10)

        self.kw_labels = {}
        for cat, label_text in [("visual", "Visual Objects"), ("action", "Actions"), ("setting", "Settings"), ("mood", "Mood")]:
            row = QHBoxLayout()
            row.setSpacing(6)
            lbl = QLabel(f"{label_text}:")
            lbl.setFixedWidth(100)
            lbl.setStyleSheet("font-weight: 600; color: #8B95A1; font-size: 11px;")
            row.addWidget(lbl)
            chips = QLabel("")
            chips.setWordWrap(True)
            chips.setStyleSheet("color: #E8EAED; font-size: 11px;")
            row.addWidget(chips, 1)
            self.kw_labels[cat] = chips
            g_kw.addLayout(row)

        kw_btn_row = QHBoxLayout()
        kw_btn_row.addStretch()
        self.copy_kw_btn = QPushButton("Copy Semua Keyword")
        self.copy_kw_btn.setProperty("class", "secondary")
        self.copy_kw_btn.setFixedWidth(150)
        self.copy_kw_btn.clicked.connect(self._copy_keywords)
        kw_btn_row.addWidget(self.copy_kw_btn)
        g_kw.addLayout(kw_btn_row)

        self.kw_group = grp_kw
        self.kw_group.setVisible(False)
        main.addWidget(self.kw_group)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        self.progress.setFixedHeight(3)
        main.addWidget(self.progress)

        self.status = QLabel("")
        main.addWidget(self.status)

        self.splitter = QSplitter()
        self.splitter.setOrientation(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)

        grp_tl = QGroupBox("Timeline Footage per Detik")
        tl_lay = QVBoxLayout(grp_tl)
        tl_lay.setSpacing(6)
        tl_lay.setContentsMargins(10, 8, 10, 10)

        tl_scroll = QScrollArea()
        tl_scroll.setWidgetResizable(True)
        tl_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.tl_container = QWidget()
        self.tl_layout = QVBoxLayout(self.tl_container)
        self.tl_layout.setSpacing(4)
        self.tl_layout.setContentsMargins(0, 0, 0, 0)
        self.tl_layout.addStretch()
        tl_scroll.setWidget(self.tl_container)
        tl_lay.addWidget(tl_scroll)

        tl_btn_row = QHBoxLayout()
        tl_btn_row.addStretch()
        self._tl_spinner = Spinner(14, "#4FBF8B")
        self._tl_spinner.hide()
        tl_btn_row.addWidget(self._tl_spinner)
        self.timeline_btn = QPushButton("  Generate Timeline")
        self.timeline_btn.setProperty("class", "secondary")
        self.timeline_btn.setFixedWidth(170)
        self.timeline_btn.clicked.connect(self._gen_timeline)
        tl_btn_row.addWidget(self.timeline_btn)
        self.copy_tl_btn = QPushButton("Copy Timeline")
        self.copy_tl_btn.setProperty("class", "secondary")
        self.copy_tl_btn.setFixedWidth(120)
        self.copy_tl_btn.setVisible(False)
        self.copy_tl_btn.clicked.connect(self._copy_timeline)
        tl_btn_row.addWidget(self.copy_tl_btn)
        tl_lay.addLayout(tl_btn_row)

        self.grp_tl = grp_tl
        self.splitter.addWidget(self.grp_tl)

        grp2 = QGroupBox("Hasil Pencarian")
        g2 = QVBoxLayout(grp2)
        g2.setContentsMargins(10, 8, 10, 10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_w = QWidget()
        self.grid = QGridLayout(self.grid_w)
        self.grid.setSpacing(6)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(self.grid_w)
        g2.addWidget(scroll)

        self.splitter.addWidget(grp2)
        self.splitter.setSizes([250, 350])
        main.addWidget(self.splitter, 1)

    def set_script_text(self, t, video_mode="shorts"):
        self._script_text = t
        self._video_mode = video_mode

    def _auto_generate_keywords(self):
        self._auto_kw()

    def _auto_kw(self):
        if not self._script_text:
            QMessageBox.warning(self, "Peringatan", "Tidak ada naskah dari Tab 2.")
            return
        if self._kw_worker and self._kw_worker.isRunning():
            return
        self.auto_btn.setEnabled(False)
        self.auto_btn.setText("  Generating...")
        self.status.setText("Generating keyword...")
        self._kw_worker = KWWorker(self._script_text)
        self._kw_worker.done.connect(self._kw_done)
        self._kw_worker.err.connect(self._kw_err)
        self._kw_worker.start()

    def _kw_done(self, kws, prov, categorized):
        self.auto_btn.setEnabled(True)
        self.auto_btn.setText("Auto dari Naskah")
        self._all_kws = kws
        if kws:
            self.keyword_input.setText(", ".join(kws[:5]))
            self.status.setText(f"Keyword dari {prov}: {len(kws)} keyword generated")
            if categorized:
                for cat in ("visual", "action", "setting", "mood"):
                    items = categorized.get(cat, [])
                    self.kw_labels[cat].setText(", ".join(items) if items else "-")
                self.kw_group.setVisible(True)
            self.copy_kw_btn.setVisible(True)
        else:
            self.status.setText("Gagal generate keyword.")

    def _kw_err(self, msg):
        self.auto_btn.setEnabled(True)
        self.auto_btn.setText("Auto dari Naskah")
        self.status.setText(f"Error: {msg}")

    def _copy_keywords(self):
        if self._all_kws:
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText("\n".join(self._all_kws))
            self.status.setText(f"✓ {len(self._all_kws)} keyword tersalin")

    def _gen_timeline(self):
        if not self._script_text:
            QMessageBox.warning(self, "Peringatan", "Tidak ada naskah dari Tab 2.")
            return
        if self._tl_worker and self._tl_worker.isRunning():
            return
        self.timeline_btn.setEnabled(False)
        self.timeline_btn.setText("  Generating...")
        self._tl_spinner.start()
        self.status.setText("Membuat timeline footage...")
        self._tl_worker = TimelineWorker(self._script_text, self._video_mode)
        self._tl_worker.done.connect(self._tl_done)
        self._tl_worker.err.connect(self._tl_err)
        self._tl_worker.start()

    def _tl_done(self, timeline, prov):
        self.timeline_btn.setEnabled(True)
        self.timeline_btn.setText("  Generate Timeline")
        self._tl_spinner.stop()
        self._timeline_data = timeline
        self._fill_timeline(timeline)
        self.status.setText(f"Timeline: {len(timeline)} segmen dari {prov}")

    def _tl_err(self, msg):
        self.timeline_btn.setEnabled(True)
        self.timeline_btn.setText("  Generate Timeline")
        self._tl_spinner.stop()
        self.status.setText(f"Error: {msg}")

    def _fill_timeline(self, timeline):
        while self.tl_layout.count():
            w = self.tl_layout.takeAt(0).widget()
            if w:
                w.deleteLater()

        for i, seg in enumerate(timeline):
            row = QFrame()
            row.setFrameShape(QFrame.Shape.NoFrame)
            row.setStyleSheet("""
                QFrame { background: #1C2128; border: 1px solid #2A3138; border-radius: 6px; padding: 6px; }
                QFrame:hover { border-color: #3D4650; }
            """)
            rl = QVBoxLayout(row)
            rl.setContentsMargins(8, 6, 8, 6)
            rl.setSpacing(4)

            top = QHBoxLayout()
            top.setSpacing(8)

            time_lbl = QLabel(f"{seg['start_sec']}s - {seg['end_sec']}s")
            time_lbl.setStyleSheet("background: #E8A33D22; color: #E8A33D; border: 1px solid #E8A33D44; border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 700; font-family: 'JetBrains Mono', monospace;")
            time_lbl.setFixedWidth(70)
            time_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            top.addWidget(time_lbl)

            type_lbl = QLabel(seg.get("footage_type_label", "🎬 Stock"))
            type_lbl.setStyleSheet("background: #4FBF8B22; color: #4FBF8B; border: 1px solid #4FBF8B44; border-radius: 4px; padding: 2px 8px; font-size: 10px;")
            top.addWidget(type_lbl)

            top.addStretch()

            seg_lbl = QLabel(f"Segmen {i+1}")
            seg_lbl.setStyleSheet("color: #8B95A1; font-size: 10px;")
            top.addWidget(seg_lbl)
            rl.addLayout(top)

            desc = QLabel(seg.get("footage_description", ""))
            desc.setWordWrap(True)
            desc.setStyleSheet("color: #E8EAED; font-size: 11px; font-weight: 500;")
            rl.addWidget(desc)

            script_seg = QLabel(f'"{seg.get("segment", "")[:80]}..."')
            script_seg.setWordWrap(True)
            script_seg.setStyleSheet("color: #5A6370; font-size: 10px; font-style: italic;")
            rl.addWidget(script_seg)

            kw_row = QHBoxLayout()
            kw_row.setSpacing(4)
            kw_lbl = QLabel("Keywords:")
            kw_lbl.setStyleSheet("color: #8B95A1; font-size: 10px;")
            kw_row.addWidget(kw_lbl)

            kw_text = ", ".join(seg.get("keywords_en", []))
            kw_val = QLabel(kw_text[:120])
            kw_val.setWordWrap(True)
            kw_val.setStyleSheet("color: #E8A33D; font-size: 10px;")
            kw_row.addWidget(kw_val, 1)

            copy_btn = QPushButton("📋")
            copy_btn.setFixedSize(24, 24)
            copy_btn.setStyleSheet("background: #2A3138; border: none; border-radius: 3px; font-size: 12px;")
            all_kw = ", ".join(seg.get("keywords_en", []))
            copy_btn.clicked.connect(lambda _, k=all_kw: self._copy_text(k))
            kw_row.addWidget(copy_btn)

            rl.addLayout(kw_row)

            self.tl_layout.insertWidget(self.tl_layout.count() - 1, row)

        self.grp_tl.setVisible(True)
        self.copy_tl_btn.setVisible(True)

    def _copy_text(self, text):
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(text)
        self.status.setText("✓ Tersalin")

    def _copy_timeline(self):
        if not hasattr(self, "_timeline_data") or not self._timeline_data:
            return
        lines = []
        for seg in self._timeline_data:
            lines.append(f"[{seg['start_sec']}s - {seg['end_sec']}s] {seg.get('footage_description', '')}")
            lines.append(f"  Keywords: {', '.join(seg.get('keywords_en', []))}")
            lines.append("")
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText("\n".join(lines))
        self.status.setText(f"✓ Timeline ({len(self._timeline_data)} segmen) tersalin")

    def _search(self):
        q = self.keyword_input.text().strip()
        if not q:
            QMessageBox.warning(self, "Peringatan", "Masukkan keyword.")
            return
        plats = []
        if self.cb_yt.isChecked(): plats.append("YouTube")
        if self.cb_tt.isChecked(): plats.append("TikTok")
        if self.cb_ig.isChecked(): plats.append("Instagram")
        if self.cb_pexels.isChecked(): plats.append("Pexels")
        if self.cb_pixabay.isChecked(): plats.append("Pixabay")
        if self.cb_x.isChecked(): plats.append("X")
        if not plats:
            QMessageBox.warning(self, "Peringatan", "Pilih platform.")
            return

        self.search_btn.setEnabled(False)
        self.search_btn.setText("  Searching...")
        self._s_spinner.start()
        self.progress.setVisible(True)
        self.status.setText(f"Mencari di {', '.join(plats)}...")
        self._clear()

        self._search_worker = SearchWorker(q, plats)
        self._search_worker.platform_done.connect(self._on_plat)
        self._search_worker.done.connect(self._on_done)
        self._search_worker.err.connect(self._on_err)
        self._search_worker.start()

    def _on_plat(self, plat, results):
        if results and "error" in results[0]:
            self.status.setText(f"[{plat}] {results[0]['error']}")
            return
        r = self.grid.count() // 4
        c = 0
        for v in results:
            if "error" in v:
                continue
            self.grid.addWidget(VCard(v), r, c)
            c += 1
            if c >= 4:
                c = 0
                r += 1
        total = sum(1 for i in range(self.grid.count()) if self.grid.itemAt(i).widget())
        self.status.setText(f"[{plat}] {len(results)} video. Total: {total}")

    def _on_done(self, all_r):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("  Cari Video")
        self._s_spinner.stop()
        self.progress.setVisible(False)
        total = sum(len(v) for v in all_r.values())
        errs = []
        for p, r in all_r.items():
            if r and isinstance(r[0], dict) and "error" in r[0]:
                errs.append(f"[{p}] {r[0]['error']}")
        if errs:
            self.status.setText(f"{total} video. ⚠ {' | '.join(errs)}")
        else:
            self.status.setText(f"Selesai. {total} video.")

    def _on_err(self, msg):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("  Cari Video")
        self._s_spinner.stop()
        self.progress.setVisible(False)
        self.status.setText(f"Error: {msg}")

    def _clear(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
