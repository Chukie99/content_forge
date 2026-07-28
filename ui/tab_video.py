import requests
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QGroupBox, QGridLayout, QScrollArea,
    QFrame, QProgressBar, QMessageBox,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QUrl
from PyQt6.QtGui import QPixmap, QDesktopServices, QImage

from core.video_scraper import generate_keywords, search_videos
from ui.components.spinner import Spinner


class KWWorker(QThread):
    done = pyqtSignal(list, str)
    err = pyqtSignal(str)
    def __init__(self, text):
        super().__init__()
        self.text = text
    def run(self):
        try:
            k, p = generate_keywords(self.text)
            self.done.emit(k, p or "N/A")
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


P_COLORS = {"YouTube": "#FF4444", "TikTok": "#25F4EE", "Instagram": "#E1306C"}


class VCard(QFrame):
    def __init__(self, data):
        super().__init__()
        self.data = data
        self._loader = None
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFixedWidth(200)
        self.setFixedHeight(195)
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

        bot = QHBoxLayout()
        plat = data.get("platform", "")
        pc = P_COLORS.get(plat, "#5A6370")
        badge = QLabel(plat)
        badge.setStyleSheet(f"background: {pc}22; color: {pc}; border: 1px solid {pc}44; border-radius: 3px; font-size: 9px; font-weight: 700; padding: 1px 5px;")
        bot.addWidget(badge)
        bot.addStretch()
        ob = QPushButton("↗")
        ob.setFixedSize(22, 22)
        ob.setStyleSheet("background: #2A3138; color: #8B95A1; border: none; border-radius: 3px; font-size: 11px;")
        ob.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(data.get("url", ""))))
        bot.addWidget(ob)
        lay.addLayout(bot)

    def _set_thumb(self, p):
        self.thumb.setPixmap(p.scaled(QSize(188, 106), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))


class TabVideo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._kw_worker = None
        self._search_worker = None
        self._script_text = ""
        self._init_ui()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(6)

        grp1 = QGroupBox("Pencarian Video")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(4)
        g1.setContentsMargins(6, 4, 6, 6)

        kw = QHBoxLayout()
        kw.setSpacing(6)
        kw.addWidget(QLabel("Keyword:"))
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Masukkan keyword...")
        kw.addWidget(self.keyword_input, 1)
        self.auto_btn = QPushButton("Auto dari Naskah")
        self.auto_btn.setProperty("class", "secondary")
        self.auto_btn.setFixedWidth(130)
        self.auto_btn.clicked.connect(self._auto_kw)
        kw.addWidget(self.auto_btn)
        g1.addLayout(kw)

        plat = QHBoxLayout()
        plat.setSpacing(8)
        plat.addWidget(QLabel("Platform:"))
        self.cb_yt = QCheckBox("YouTube")
        self.cb_yt.setChecked(True)
        plat.addWidget(self.cb_yt)
        self.cb_tt = QCheckBox("TikTok")
        plat.addWidget(self.cb_tt)
        self.cb_ig = QCheckBox("Instagram")
        plat.addWidget(self.cb_ig)
        plat.addStretch()
        self._s_spinner = Spinner(14, "#E8A33D")
        self._s_spinner.hide()
        plat.addWidget(self._s_spinner)
        self.search_btn = QPushButton("  Cari Video")
        self.search_btn.setProperty("class", "primary")
        self.search_btn.setFixedWidth(150)
        self.search_btn.clicked.connect(self._search)
        plat.addWidget(self.search_btn)
        g1.addLayout(plat)
        main.addWidget(grp1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        self.progress.setFixedHeight(3)
        main.addWidget(self.progress)

        self.status = QLabel("")
        main.addWidget(self.status)

        grp2 = QGroupBox("Hasil Pencarian")
        g2 = QVBoxLayout(grp2)
        g2.setContentsMargins(6, 4, 6, 6)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_w = QWidget()
        self.grid = QGridLayout(self.grid_w)
        self.grid.setSpacing(6)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(self.grid_w)
        g2.addWidget(scroll)
        main.addWidget(grp2, 1)

    def set_script_text(self, t):
        self._script_text = t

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

    def _kw_done(self, kws, prov):
        self.auto_btn.setEnabled(True)
        self.auto_btn.setText("Auto dari Naskah")
        if kws:
            self.keyword_input.setText(", ".join(kws))
            self.status.setText(f"Keyword dari {prov}: {', '.join(kws)}")
        else:
            self.status.setText("Gagal generate keyword.")

    def _kw_err(self, msg):
        self.auto_btn.setEnabled(True)
        self.auto_btn.setText("Auto dari Naskah")
        self.status.setText(f"Error: {msg}")

    def _search(self):
        q = self.keyword_input.text().strip()
        if not q:
            QMessageBox.warning(self, "Peringatan", "Masukkan keyword.")
            return
        plats = []
        if self.cb_yt.isChecked(): plats.append("YouTube")
        if self.cb_tt.isChecked(): plats.append("TikTok")
        if self.cb_ig.isChecked(): plats.append("Instagram")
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
        errs = [f"[{p}] {r[0]['error']}" for p, r in all_r.items() if r and "error" in r[0]]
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
