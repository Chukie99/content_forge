import os
import requests
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QGroupBox, QGridLayout, QScrollArea,
    QFrame, QProgressBar, QMessageBox, QFileDialog, QTabWidget, QSlider,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QUrl
from PyQt6.QtGui import QPixmap, QDesktopServices, QImage

try:
    from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
    from PyQt6.QtMultimediaWidgets import QVideoWidget
    HAS_MULTIMEDIA = True
except ImportError:
    HAS_MULTIMEDIA = False

from core.video_scraper import generate_keywords, search_videos
from core.timeline_engine import generate_timeline
from core.secure_store import secure_get
from ui.components.spinner import Spinner
from ui.components.icons import Icons
from ui.components.timeline_bar import TimelineBar


class RenderWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, timeline, audio_path, image_dir, output_path, music_path=None, music_volume=0.15):
        super().__init__()
        self.timeline = timeline
        self.audio_path = audio_path
        self.image_dir = image_dir
        self.output_path = output_path
        self.music_path = music_path
        self.music_volume = music_volume

    def run(self):
        try:
            from core.video_engine import VideoEngine
            engine = VideoEngine()
            result = engine.generate_video(
                timeline=self.timeline,
                audio_path=self.audio_path,
                image_dir=self.image_dir,
                output_path=self.output_path,
                music_path=self.music_path,
                music_volume=self.music_volume,
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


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


class ImageDownloadWorker(QThread):
    progress = pyqtSignal(int, int, int)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, timeline, download_dir, keywords_per_segment=3):
        super().__init__()
        self.timeline = timeline
        self.download_dir = download_dir
        self.keywords_per_segment = keywords_per_segment

    def run(self):
        try:
            from core.image_downloader import ImageDownloader
            downloader = ImageDownloader(self.download_dir)
            result = downloader.download_for_timeline(
                self.timeline,
                self.keywords_per_segment,
                progress_callback=self._on_progress,
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

    def _on_progress(self, percent, seg_idx, total):
        self.progress.emit(percent, seg_idx, total)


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
        self.setFixedWidth(220)
        self.setFixedHeight(260)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            VCard { background: #262C36; border: 1px solid #2E3540; border-radius: 4px; padding: 8px; }
            VCard:hover { border-color: #4A5563; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)

        self.thumb = QLabel()
        self.thumb.setFixedSize(QSize(200, 112))
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setStyleSheet("background: #1F242C; border-radius: 3px; color: #4A5561; font-size: 10px;")
        self.thumb.setCursor(Qt.CursorShape.PointingHandCursor)
        self.thumb.setText("•••")
        self.thumb.mousePressEvent = lambda _: QDesktopServices.openUrl(QUrl(data.get("url", "")))
        lay.addWidget(self.thumb)

        url = data.get("thumbnail", "")
        if url:
            self._loader = ThumbLoader(url)
            self._loader.loaded.connect(self._set_thumb)
            self._loader.start()

        title = QLabel(data.get("title", "Tanpa Judul"))
        title.setWordWrap(True)
        title.setMaximumHeight(32)
        title.setStyleSheet("font-weight: 600; font-size: 10px; background: transparent; color: #F2F5F8; line-height: 1.3;")
        lay.addWidget(title)

        ch = data.get("channel", "")
        if ch:
            cl = QLabel(ch)
            cl.setWordWrap(True)
            cl.setMaximumHeight(14)
            cl.setStyleSheet("color: #8B95A1; font-size: 9px; background: transparent;")
            lay.addWidget(cl)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)

        if data.get("duration"):
            dur_lbl = QLabel(f"{Icons.CLOCK} {data['duration']}")
            dur_lbl.setStyleSheet("color: #F5A623; font-size: 9px; background: transparent; font-weight: 500;")
            meta_row.addWidget(dur_lbl)

        views = data.get("views")
        if views is not None:
            if views >= 1_000_000:
                views_text = f"{views / 1_000_000:.1f}M views"
            elif views >= 1_000:
                views_text = f"{views / 1_000:.1f}K views"
            else:
                views_text = f"{views} views"
            views_lbl = QLabel(f"{Icons.EYE} {views_text}")
            views_lbl.setStyleSheet("color: #5A6370; font-size: 9px; background: transparent;")
            meta_row.addWidget(views_lbl)

        meta_row.addStretch()
        lay.addLayout(meta_row)

        tags = data.get("tags", [])
        if tags:
            tags_text = ", ".join(tags[:4])
            if len(tags) > 4:
                tags_text += f" +{len(tags) - 4}"
            tags_lbl = QLabel(tags_text)
            tags_lbl.setWordWrap(True)
            tags_lbl.setMaximumHeight(28)
            tags_lbl.setStyleSheet("color: #4FBF8B; font-size: 8px; background: transparent; font-style: italic;")
            lay.addWidget(tags_lbl)

        bot = QHBoxLayout()
        bot.setSpacing(4)
        plat = data.get("platform", "")
        pc = P_COLORS.get(plat, "#5A6370")
        badge = QLabel(plat)
        badge.setStyleSheet(f"background: {pc}22; color: {pc}; border: 1px solid {pc}44; border-radius: 3px; font-size: 9px; font-weight: bold; padding: 1px 4px;")
        bot.addWidget(badge)
        bot.addStretch()

        if data.get("downloadable") and data.get("direct_video_url"):
            dl_btn = QPushButton(Icons.DOWNLOAD)
            dl_btn.setFixedSize(20, 20)
            dl_btn.setToolTip("Download video")
            dl_btn.setStyleSheet("background: #4FBF8B22; color: #4FBF8B; border: 1px solid #4FBF8B44; border-radius: 3px; font-size: 10px;")
            dl_btn.clicked.connect(self._download_video)
            bot.addWidget(dl_btn)

        copy_link_btn = QPushButton(Icons.LINK)
        copy_link_btn.setFixedSize(20, 20)
        copy_link_btn.setToolTip("Copy link")
        copy_link_btn.setStyleSheet("background: #2E3540; color: #8B95A1; border: none; border-radius: 3px; font-size: 10px;")
        copy_link_btn.clicked.connect(self._copy_link)
        bot.addWidget(copy_link_btn)

        ob = QPushButton(Icons.EXTERNAL)
        ob.setFixedSize(20, 20)
        ob.setStyleSheet("background: #2E3540; color: #8B95A1; border: none; border-radius: 3px; font-size: 10px;")
        ob.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(data.get("url", ""))))
        bot.addWidget(ob)
        lay.addLayout(bot)

        self._dl_progress = QProgressBar()
        self._dl_progress.setRange(0, 100)
        self._dl_progress.setFixedHeight(2)
        self._dl_progress.setVisible(False)
        lay.addWidget(self._dl_progress)

    def cleanup(self):
        if self._loader and self._loader.isRunning():
            self._loader.quit()
            self._loader.wait(2000)
        if self._dl_worker and self._dl_worker.isRunning():
            self._dl_worker.quit()
            self._dl_worker.wait(2000)

    def _set_thumb(self, p):
        self.thumb.setPixmap(p.scaled(QSize(176, 99), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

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
        self._dl_worker = None

    def _on_dl_err(self, msg):
        self._dl_progress.setVisible(False)
        QMessageBox.critical(self, "Download Error", f"Gagal download: {msg}")
        self._dl_worker = None


class TabVideo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._kw_worker = None
        self._tl_worker = None
        self._search_worker = None
        self._render_worker = None
        self._img_worker = None
        self._audio_path = None
        self._script_text = ""
        self._all_kws = []
        self._categorized_kws = {}
        self._timeline_data = []
        self._video_mode = "shorts"
        self._downloaded_image_dir = None
        self._music_path = None
        self._init_ui()

    def _check_api_status(self):
        return {
            "youtube": True,
            "pexels": bool(secure_get("pexels_api_key")),
            "pixabay": bool(secure_get("pixabay_api_key")),
            "tiktok": bool(secure_get("scraping_tiktok_enabled") == "1"),
            "instagram": bool(secure_get("scraping_instagram_enabled") == "1"),
            "x": True,
        }

    def _init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background: #1E1E1E;
            }
            QTabBar::tab {
                background: #1E1E1E;
                color: #8B95A1;
                padding: 6px 16px;
                margin-right: 1px;
                border: none;
                border-bottom: 2px solid transparent;
                font-size: 12px;
            }
            QTabBar::tab:hover {
                color: #F2F5F8;
            }
            QTabBar::tab:selected {
                background: #252526;
                color: #F2F5F8;
                border-bottom: 2px solid #F5A623;
            }
        """)

        # ═══════════════════════════════════════
        # TAB 1: Pencarian Video & Keyword
        # ═══════════════════════════════════════
        tab1 = QWidget()
        tab1_lay = QVBoxLayout(tab1)
        tab1_lay.setContentsMargins(0, 0, 0, 0)
        tab1_lay.setSpacing(16)

        # GroupBox: Pencarian Video
        grp_search = QGroupBox("Pencarian Video")
        g_search = QVBoxLayout(grp_search)
        g_search.setSpacing(12)
        g_search.setContentsMargins(14, 12, 14, 12)

        # Row 1: Keyword
        kw_row = QHBoxLayout()
        kw_row.setSpacing(10)
        kw_row.addWidget(QLabel("Keyword:"))
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Masukkan keyword untuk cari footage...")
        kw_row.addWidget(self.keyword_input, 1)
        self.auto_btn = QPushButton("Auto dari Naskah")
        self.auto_btn.setProperty("class", "secondary")
        self.auto_btn.clicked.connect(self._auto_kw)
        kw_row.addWidget(self.auto_btn)
        g_search.addLayout(kw_row)

        # Row 2: Platform
        api_status = self._check_api_status()
        plat_row = QHBoxLayout()
        plat_row.setSpacing(10)
        plat_row.addWidget(QLabel("Platform:"))

        def _status_dot(ok):
            lbl = QLabel("●")
            lbl.setFixedWidth(12)
            lbl.setStyleSheet(f"color: {'#4ADE80' if ok else '#F87171'}; font-size: 10px; background: transparent;")
            return lbl

        self.cb_yt = QCheckBox("YouTube")
        self.cb_yt.setChecked(True)
        self.cb_yt.setToolTip("YouTube: Menggunakan yt-dlp (tidak perlu API key)")
        plat_row.addWidget(self.cb_yt)
        plat_row.addWidget(_status_dot(api_status["youtube"]))

        self.cb_tt = QCheckBox("TikTok")
        self.cb_tt.setToolTip("TikTok: Aktifkan scraping di Settings (Ctrl+,)")
        plat_row.addWidget(self.cb_tt)
        plat_row.addWidget(_status_dot(api_status["tiktok"]))

        self.cb_ig = QCheckBox("Instagram")
        self.cb_ig.setToolTip("Instagram: Aktifkan scraping di Settings (Ctrl+,)")
        plat_row.addWidget(self.cb_ig)
        plat_row.addWidget(_status_dot(api_status["instagram"]))

        self.cb_pexels = QCheckBox("Pexels")
        self.cb_pexels.setToolTip("Pexels: Set API key di Settings (Ctrl+,)")
        plat_row.addWidget(self.cb_pexels)
        plat_row.addWidget(_status_dot(api_status["pexels"]))

        self.cb_pixabay = QCheckBox("Pixabay")
        self.cb_pixabay.setToolTip("Pixabay: Set API key di Settings (Ctrl+,)")
        plat_row.addWidget(self.cb_pixabay)
        plat_row.addWidget(_status_dot(api_status["pixabay"]))

        self.cb_x = QCheckBox("X")
        self.cb_x.setToolTip("X/Twitter: Gunakan API key atau web scraping")
        plat_row.addWidget(self.cb_x)
        plat_row.addWidget(_status_dot(api_status["x"]))

        plat_row.addStretch()
        self._s_spinner = Spinner(12, "#F5A623")
        self._s_spinner.hide()
        plat_row.addWidget(self._s_spinner)
        g_search.addLayout(plat_row)

        # Row 3: Tombol Cari Video
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.search_btn = QPushButton("Cari Video")
        self.search_btn.setProperty("class", "primary")
        self.search_btn.clicked.connect(self._search)
        btn_row.addWidget(self.search_btn)
        g_search.addLayout(btn_row)

        # Progress + status
        status_row = QHBoxLayout()
        status_row.setSpacing(10)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        self.progress.setFixedHeight(3)
        status_row.addWidget(self.progress, 1)
        self.status = QLabel("")
        self.status.setStyleSheet("font-size: 10px; color: #8B95A1; background: transparent;")
        status_row.addWidget(self.status)
        g_search.addLayout(status_row)

        tab1_lay.addWidget(grp_search)

        # GroupBox: Keyword dari Naskah
        grp_kw = QGroupBox("Keyword dari Naskah")
        g_kw = QVBoxLayout(grp_kw)
        g_kw.setSpacing(6)
        g_kw.setContentsMargins(14, 12, 14, 12)

        self.kw_labels = {}
        for cat, label_text in [("visual", "Visual Objects"), ("action", "Actions"), ("setting", "Settings"), ("mood", "Mood")]:
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(f"{label_text}:")
            lbl.setStyleSheet("font-weight: 600; color: #8B95A1; font-size: 10px;")
            row.addWidget(lbl)
            chips = QLabel("")
            chips.setWordWrap(True)
            chips.setStyleSheet("color: #F2F5F8; font-size: 10px;")
            row.addWidget(chips, 1)
            self.kw_labels[cat] = chips
            g_kw.addLayout(row)

        kw_btn_row = QHBoxLayout()
        kw_btn_row.addStretch()
        self.copy_kw_btn = QPushButton("Copy Semua Keyword")
        self.copy_kw_btn.setProperty("class", "secondary")
        self.copy_kw_btn.clicked.connect(self._copy_keywords)
        kw_btn_row.addWidget(self.copy_kw_btn)
        g_kw.addLayout(kw_btn_row)

        self.kw_group = grp_kw
        self.kw_group.setVisible(False)
        tab1_lay.addWidget(self.kw_group)
        tab1_lay.addStretch()

        self._tabs.addTab(tab1, f"{Icons.SEARCH} Pencarian Video & Keyword")

        # ═══════════════════════════════════════
        # TAB 2: Timeline Footage
        # ═══════════════════════════════════════
        tab2 = QWidget()
        tab2_lay = QVBoxLayout(tab2)
        tab2_lay.setContentsMargins(0, 0, 0, 0)
        tab2_lay.setSpacing(16)

        grp_tl = QGroupBox("Timeline Footage per Detik")
        tl_lay = QVBoxLayout(grp_tl)
        tl_lay.setSpacing(6)
        tl_lay.setContentsMargins(14, 12, 14, 12)

        self.timeline_bar = TimelineBar()
        self.timeline_bar.segment_clicked.connect(self._on_segment_clicked)
        tl_lay.addWidget(self.timeline_bar)

        tl_scroll = QScrollArea()
        tl_scroll.setWidgetResizable(True)
        tl_scroll.setFrameShape(QFrame.Shape.NoFrame)
        tl_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.tl_container = QWidget()
        self.tl_layout = QVBoxLayout(self.tl_container)
        self.tl_layout.setSpacing(6)
        self.tl_layout.setContentsMargins(0, 0, 0, 0)
        self.tl_layout.addStretch()
        tl_scroll.setWidget(self.tl_container)
        tl_lay.addWidget(tl_scroll)

        tab2_lay.addWidget(grp_tl, 1)

        tl_btn_row = QHBoxLayout()
        tl_btn_row.setSpacing(8)
        tl_btn_row.addStretch()
        self._tl_spinner = Spinner(12, "#4FBF8B")
        self._tl_spinner.hide()
        tl_btn_row.addWidget(self._tl_spinner)
        self.timeline_btn = QPushButton("Generate Timeline")
        self.timeline_btn.setProperty("class", "secondary")
        self.timeline_btn.clicked.connect(self._gen_timeline)
        tl_btn_row.addWidget(self.timeline_btn)
        self.copy_tl_btn = QPushButton("Copy Timeline")
        self.copy_tl_btn.setProperty("class", "secondary")
        self.copy_tl_btn.setVisible(False)
        self.copy_tl_btn.clicked.connect(self._copy_timeline)
        tl_btn_row.addWidget(self.copy_tl_btn)

        self.download_img_btn = QPushButton(f"{Icons.DOWNLOAD} Download Images")
        self.download_img_btn.setObjectName("downloadImagesButton")
        self.download_img_btn.setFixedHeight(36)
        self.download_img_btn.clicked.connect(self._download_images)
        self.download_img_btn.setEnabled(False)
        tl_btn_row.addWidget(self.download_img_btn)

        self.render_btn = QPushButton(f"{Icons.FILM} Render Video")
        self.render_btn.setObjectName("renderButton")
        self.render_btn.setFixedHeight(36)
        self.render_btn.clicked.connect(self._render_video)
        self.render_btn.setEnabled(False)
        tl_btn_row.addWidget(self.render_btn)
        tab2_lay.addLayout(tl_btn_row)

        # Video Preview
        if HAS_MULTIMEDIA:
            self.preview_widget = QWidget()
            self.preview_widget.setObjectName("previewWidget")
            preview_layout = QVBoxLayout(self.preview_widget)
            preview_layout.setContentsMargins(8, 8, 8, 8)
            preview_layout.setSpacing(6)

            self.video_widget = QVideoWidget()
            self.video_widget.setFixedHeight(200)
            self.video_widget.setStyleSheet("background-color: #1F242C; border-radius: 4px;")
            preview_layout.addWidget(self.video_widget)

            preview_controls = QHBoxLayout()
            preview_controls.setSpacing(8)
            self.play_btn = QPushButton(f"{Icons.PLAY} Play")
            self.play_btn.setObjectName("playBtn")
            self.play_btn.setFixedHeight(28)
            self.play_btn.clicked.connect(self._toggle_preview)
            preview_controls.addWidget(self.play_btn)
            self.stop_btn = QPushButton(f"{Icons.STOP} Stop")
            self.stop_btn.setObjectName("stopBtn")
            self.stop_btn.setFixedHeight(28)
            self.stop_btn.clicked.connect(self._stop_preview)
            preview_controls.addWidget(self.stop_btn)
            self.preview_slider = QSlider(Qt.Orientation.Horizontal)
            self.preview_slider.setStyleSheet("""
                QSlider::groove:horizontal {
                    background: #2E3540;
                    height: 4px;
                    border-radius: 2px;
                }
                QSlider::handle:horizontal {
                    background: #F5A623;
                    width: 12px;
                    height: 12px;
                    margin: -4px 0;
                    border-radius: 6px;
                }
                QSlider::handle:horizontal:hover {
                    background: #FFB940;
                }
            """)
            self.preview_slider.sliderMoved.connect(self._seek_preview)
            preview_controls.addWidget(self.preview_slider, 1)
            preview_layout.addLayout(preview_controls)

            self.media_player = QMediaPlayer()
            self.audio_output = QAudioOutput()
            self.audio_output.setVolume(0.8)
            self.media_player.setAudioOutput(self.audio_output)
            self.media_player.setVideoOutput(self.video_widget)
            self.media_player.positionChanged.connect(self._update_slider)
            self.media_player.durationChanged.connect(self._update_slider_range)

            tab2_lay.addWidget(self.preview_widget)
            self.preview_widget.hide()

        music_row = QHBoxLayout()
        music_row.setSpacing(8)
        music_row.addStretch()
        self.music_btn = QPushButton(f"{Icons.MUSIC} Background Music (Optional)")
        self.music_btn.setProperty("class", "secondary")
        self.music_btn.clicked.connect(self._select_music)
        self.music_btn.setEnabled(False)
        music_row.addWidget(self.music_btn)
        self.music_volume_label = QLabel("Volume:")
        self.music_volume_label.setStyleSheet("color: #8B95A1; font-size: 10px;")
        music_row.addWidget(self.music_volume_label)
        self.music_volume_input = QLineEdit("15")
        self.music_volume_input.setFixedWidth(40)
        self.music_volume_input.setStyleSheet("background: #262C36; color: #F2F5F8; border: 1px solid #2E3540; border-radius: 3px; padding: 4px; font-size: 10px;")
        music_row.addWidget(self.music_volume_input)
        self.music_volume_pct = QLabel("%")
        self.music_volume_pct.setStyleSheet("color: #8B95A1; font-size: 10px;")
        music_row.addWidget(self.music_volume_pct)
        tab2_lay.addLayout(music_row)

        self.grp_tl = grp_tl
        self._tabs.addTab(tab2, f"{Icons.CLOCK} Timeline Footage")

        # ═══════════════════════════════════════
        # TAB 3: Hasil Pencarian
        # ═══════════════════════════════════════
        tab3 = QWidget()
        tab3_lay = QVBoxLayout(tab3)
        tab3_lay.setContentsMargins(0, 0, 0, 0)
        tab3_lay.setSpacing(16)

        self.grid_scroll = QScrollArea()
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.grid_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.grid_w = QWidget()
        self.grid = QGridLayout(self.grid_w)
        self.grid.setSpacing(10)
        self.grid.setContentsMargins(4, 4, 4, 4)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.grid_scroll.setWidget(self.grid_w)
        tab3_lay.addWidget(self.grid_scroll)

        self._tabs.addTab(tab3, f"{Icons.IMAGE} Hasil Pencarian")

        # ═══════════════════════════════════════
        # Attach tab widget to outer layout
        # ═══════════════════════════════════════
        outer.addWidget(self._tabs)

    def set_script_text(self, t, video_mode="shorts"):
        self._script_text = t
        self._video_mode = video_mode

    def get_timeline_data(self):
        return list(self._timeline_data) if self._timeline_data else []

    def get_keywords_data(self):
        return {
            "all": list(self._all_kws) if self._all_kws else [],
            "categorized": dict(self._categorized_kws) if self._categorized_kws else {},
        }

    def set_timeline_data(self, data):
        if data:
            self._timeline_data = data
            self._fill_timeline(data)
            self.timeline_bar.set_timeline(data)

    def set_keywords_data(self, data):
        if not data:
            return
        self._all_kws = data.get("all", [])
        self._categorized_kws = data.get("categorized", {})
        if self._all_kws:
            self.keyword_input.setText(", ".join(self._all_kws[:5]))
            self.kw_group.setVisible(True)
            self.copy_kw_btn.setVisible(True)
            for cat in ("visual", "action", "setting", "mood"):
                items = self._categorized_kws.get(cat, [])
                self.kw_labels[cat].setText(", ".join(items) if items else "-")

    def _auto_generate_keywords(self):
        self._auto_kw()

    def _auto_kw(self):
        if not self._script_text:
            QMessageBox.warning(self, "Peringatan", "Tidak ada naskah dari Tab 2.")
            return
        if self._kw_worker and self._kw_worker.isRunning():
            return
        self.auto_btn.setEnabled(False)
        self.auto_btn.setText("Generating...")
        self.status.setText("Generating keyword...")
        self._kw_worker = KWWorker(self._script_text)
        self._kw_worker.done.connect(self._kw_done)
        self._kw_worker.err.connect(self._kw_err)
        self._kw_worker.start()

    def _kw_done(self, kws, prov, categorized):
        self.auto_btn.setEnabled(True)
        self.auto_btn.setText("Auto dari Naskah")
        self._all_kws = kws
        self._categorized_kws = categorized or {}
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
        self.timeline_btn.setText("Generating...")
        self._tl_spinner.start()
        self.status.setText("Membuat timeline footage...")
        self._tl_worker = TimelineWorker(self._script_text, self._video_mode)
        self._tl_worker.done.connect(self._tl_done)
        self._tl_worker.err.connect(self._tl_err)
        self._tl_worker.start()

    def _tl_done(self, timeline, prov):
        self.timeline_btn.setEnabled(True)
        self.timeline_btn.setText("Generate Timeline")
        self._tl_spinner.stop()
        self._timeline_data = timeline
        self._fill_timeline(timeline)
        self.timeline_bar.set_timeline(timeline)
        self.render_btn.setEnabled(True)
        self.download_img_btn.setEnabled(True)
        self.music_btn.setEnabled(True)
        self.status.setText(f"Timeline: {len(timeline)} segmen dari {prov}")

    def _tl_err(self, msg):
        self.timeline_btn.setEnabled(True)
        self.timeline_btn.setText("Generate Timeline")
        self._tl_spinner.stop()
        self.status.setText(f"Error: {msg}")

    def _fill_timeline(self, timeline):
        while self.tl_layout.count():
            child = self.tl_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()

        for i, seg in enumerate(timeline):
            row = QFrame()
            row.setFrameShape(QFrame.Shape.NoFrame)
            row.setStyleSheet("""
                QFrame { background: #262C36; border: 1px solid #2E3540; border-radius: 4px; padding: 8px; }
                QFrame:hover { border-color: #4A5563; }
            """)
            rl = QVBoxLayout(row)
            rl.setContentsMargins(10, 8, 10, 8)
            rl.setSpacing(4)

            top = QHBoxLayout()
            top.setSpacing(6)

            time_lbl = QLabel(f"{seg['start_sec']}s - {seg['end_sec']}s")
            time_lbl.setStyleSheet("background: #F5A62322; color: #F5A623; border: 1px solid #F5A62344; border-radius: 3px; padding: 2px 6px; font-size: 10px; font-weight: bold; font-family: 'JetBrains Mono', monospace;")
            time_lbl.setFixedWidth(64)
            time_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            top.addWidget(time_lbl)

            type_lbl = QLabel(seg.get("footage_type_label", "🎬 Stock"))
            type_lbl.setStyleSheet("background: #4FBF8B22; color: #4FBF8B; border: 1px solid #4FBF8B44; border-radius: 3px; padding: 2px 6px; font-size: 9px;")
            top.addWidget(type_lbl)

            stage = seg.get("stage", "")
            if stage:
                STAGE_COLORS = {
                    "hook": ("#FF6B6B", f"{Icons.BOLT} Hook"),
                    "setup": ("#FFA726", f"{Icons.SETTINGS} Setup"),
                    "build": ("#42A5F5", f"{Icons.CHART} Build"),
                    "climax": ("#AB47BC", f"{Icons.STAR} Climax"),
                    "resolution": ("#66BB6A", f"{Icons.CHECK} Resolution"),
                    "cta": ("#F5A623", f"{Icons.MEGAPHONE} CTA"),
                    "content": ("#4FCF8B", f"{Icons.FILE_TEXT} Content"),
                    "transition": ("#78909C", f"{Icons.ARROW_RIGHT} Transition"),
                }
                color, label = STAGE_COLORS.get(stage, ("#8B95A1", stage.title()))
                stage_lbl = QLabel(label)
                stage_lbl.setStyleSheet(f"background: {color}22; color: {color}; border: 1px solid {color}44; border-radius: 3px; padding: 2px 6px; font-size: 9px;")
                top.addWidget(stage_lbl)

            if seg.get("chapter"):
                ch_lbl = QLabel(seg["chapter"])
                ch_lbl.setStyleSheet("background: #9C27B022; color: #CE93D8; border: 1px solid #9C27B044; border-radius: 3px; padding: 2px 6px; font-size: 9px;")
                top.addWidget(ch_lbl)

            top.addStretch()

            seg_lbl = QLabel(f"Segmen {i+1}")
            seg_lbl.setStyleSheet("color: #8B95A1; font-size: 9px;")
            top.addWidget(seg_lbl)
            rl.addLayout(top)

            desc = QLabel(seg.get("footage_description", ""))
            desc.setWordWrap(True)
            desc.setMaximumHeight(40)
            desc.setStyleSheet("color: #F2F5F8; font-size: 10px; line-height: 1.3;")
            rl.addWidget(desc)

            script_seg = QLabel(f'"{seg.get("segment", "")[:100]}..."')
            script_seg.setWordWrap(True)
            script_seg.setMaximumHeight(28)
            script_seg.setStyleSheet("color: #5A6370; font-size: 9px; font-style: italic;")
            rl.addWidget(script_seg)

            kw_row = QHBoxLayout()
            kw_row.setSpacing(4)
            kw_lbl = QLabel("Keywords:")
            kw_lbl.setStyleSheet("color: #8B95A1; font-size: 9px;")
            kw_row.addWidget(kw_lbl)

            kw_text = ", ".join(seg.get("keywords_en", []))
            kw_val = QLabel(kw_text[:150])
            kw_val.setWordWrap(True)
            kw_val.setStyleSheet("color: #F5A623; font-size: 9px;")
            kw_row.addWidget(kw_val, 1)

            copy_btn = QPushButton(Icons.COPY)
            copy_btn.setFixedSize(22, 22)
            copy_btn.setStyleSheet("background: #2E3540; border: none; border-radius: 3px; font-size: 10px;")
            all_kw = ", ".join(seg.get("keywords_en", []))
            copy_btn.clicked.connect(lambda _, k=all_kw: self._copy_text(k))
            kw_row.addWidget(copy_btn)

            rl.addLayout(kw_row)

            self.tl_layout.insertWidget(self.tl_layout.count() - 1, row)

        self.grp_tl.setVisible(True)
        self.copy_tl_btn.setVisible(True)

    def _on_segment_clicked(self, index):
        if 0 <= index < len(self._timeline_data):
            seg = self._timeline_data[index]
            stage = seg.get("stage", "")
            desc = seg.get("footage_description", "")
            self.status.setText(f"Segmen {index+1}: [{stage.upper()}] {desc[:80]}")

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

    def set_audio_path(self, path):
        self._audio_path = path

    def _download_images(self):
        if not self._timeline_data:
            QMessageBox.warning(self, "Peringatan", "Generate timeline terlebih dahulu!")
            return
        download_dir = QFileDialog.getExistingDirectory(
            self, "Pilih Folder Untuk Menyimpan Gambar", "output/images"
        )
        if not download_dir:
            return
        self.download_img_btn.setEnabled(False)
        self.download_img_btn.setText("⏳ Downloading...")
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status.setText("Mendownload gambar untuk timeline...")
        self._img_worker = ImageDownloadWorker(
            self._timeline_data, download_dir
        )
        self._img_worker.progress.connect(self._on_img_progress)
        self._img_worker.finished.connect(self._on_img_done)
        self._img_worker.error.connect(self._on_img_error)
        self._img_worker.start()

    def _on_img_progress(self, percent, seg_idx, total):
        self.progress.setValue(percent)
        self.status.setText(f"Mendownload gambar... segmen {seg_idx + 1}/{total}")

    def _on_img_done(self, result):
        self.download_img_btn.setEnabled(True)
        self.download_img_btn.setText("📥 Download Images")
        self.progress.setVisible(False)
        if result.get("success"):
            total = result.get("total_images", 0)
            self._downloaded_image_dir = self._get_latest_download_dir()
            self.status.setText(f"Download selesai! {total} gambar tersimpan.")
            QMessageBox.information(
                self, "Selesai",
                f"{total} gambar berhasil didownload.\n"
                f"Lokasi: {self._downloaded_image_dir}",
            )
        else:
            self.status.setText("Download gagal.")
            QMessageBox.critical(
                self, "Error",
                f"Gagal download gambar: {result.get('error', 'Unknown error')}",
            )

    def _on_img_error(self, error_msg):
        self.download_img_btn.setEnabled(True)
        self.download_img_btn.setText(f"{Icons.DOWNLOAD} Download Images")
        self.progress.setVisible(False)
        self.status.setText(f"Download error: {error_msg}")
        QMessageBox.critical(self, "Error", f"Gagal download gambar: {error_msg}")

    def _get_latest_download_dir(self):
        """Return the most recent download directory."""
        from pathlib import Path
        base = Path("output/images")
        if not base.is_dir():
            return str(base)
        segments = sorted(
            [d for d in base.iterdir() if d.is_dir() and d.name.startswith("segment_")],
            key=lambda d: d.stat().st_mtime,
            reverse=True,
        )
        if segments:
            return str(segments[0].parent)
        return str(base)

    def _render_video(self):
        if not self._timeline_data:
            QMessageBox.warning(self, "Peringatan", "Generate timeline terlebih dahulu!")
            return
        audio_path = self._get_audio_path()
        if not audio_path:
            QMessageBox.warning(self, "Peringatan", "Generate voice over terlebih dahulu di tab Naskah!")
            return
        if self._downloaded_image_dir and os.path.isdir(self._downloaded_image_dir):
            image_dir = self._downloaded_image_dir
        else:
            image_dir = QFileDialog.getExistingDirectory(self, "Pilih Folder Gambar/Footage")
            if not image_dir:
                return
        output_path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Video", "output_video.mp4", "Video Files (*.mp4)"
        )
        if not output_path:
            return
        self.render_btn.setEnabled(False)
        self.render_btn.setText("⏳ Rendering...")
        self.status.setText("Rendering video...")
        music_volume = float(self.music_volume_input.text()) / 100.0 if self.music_volume_input.text() else 0.15
        self._render_worker = RenderWorker(
            self._timeline_data, audio_path, image_dir, output_path,
            music_path=self._music_path, music_volume=music_volume
        )
        self._render_worker.finished.connect(self._on_render_done)
        self._render_worker.error.connect(self._on_render_error)
        self._render_worker.start()

    def _on_render_done(self, result):
        self.render_btn.setEnabled(True)
        self.render_btn.setText(f"{Icons.FILM} Render Video")
        if result.get("success"):
            self.status.setText("Rendering selesai!")
            QMessageBox.information(
                self, "Selesai",
                f"Video berhasil dibuat!\n{result['output_path']}\n"
                f"Durasi: {result['duration']:.1f} detik",
            )
            if HAS_MULTIMEDIA:
                self._load_preview(result['output_path'])
        else:
            self.status.setText("Rendering gagal.")
            QMessageBox.critical(self, "Error", f"Gagal render: {result.get('error', 'Unknown error')}")

    def _on_render_error(self, error_msg):
        self.render_btn.setEnabled(True)
        self.render_btn.setText("🎬 Render Video")
        self.status.setText(f"Render error: {error_msg}")
        QMessageBox.critical(self, "Error", f"Render gagal: {error_msg}")

    def _load_preview(self, video_path):
        if not HAS_MULTIMEDIA:
            return
        self.media_player.setSource(QUrl.fromLocalFile(video_path))
        self.preview_widget.show()
        self.play_btn.setText(f"{Icons.PLAY} Play")

    def _toggle_preview(self):
        if not HAS_MULTIMEDIA:
            return
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
            self.play_btn.setText(f"{Icons.PLAY} Play")
        else:
            self.media_player.play()
            self.play_btn.setText(f"{Icons.PAUSE} Pause")

    def _stop_preview(self):
        if not HAS_MULTIMEDIA:
            return
        self.media_player.stop()
        self.play_btn.setText(f"{Icons.PLAY} Play")
        self.preview_slider.setValue(0)

    def _seek_preview(self, position):
        if not HAS_MULTIMEDIA:
            return
        self.media_player.setPosition(position)

    def _update_slider(self, position):
        if not HAS_MULTIMEDIA:
            return
        self.preview_slider.setValue(position)

    def _update_slider_range(self, duration):
        if not HAS_MULTIMEDIA:
            return
        self.preview_slider.setRange(0, duration)

    def _get_audio_path(self):
        return getattr(self, "_audio_path", None)

    def _select_music(self):
        """Select background music file"""
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Musik Latar", "", "Audio Files (*.mp3 *.wav *.m4a)"
        )
        if path:
            self._music_path = path
            self.music_btn.setText(f"{Icons.MUSIC} {os.path.basename(path)}")
        else:
            self._music_path = None
            self.music_btn.setText(f"{Icons.MUSIC} Background Music (Optional)")

    def _search(self):
        q = self.keyword_input.text().strip()
        if not q:
            QMessageBox.warning(self, "Peringatan", "Masukkan keyword terlebih dahulu!")
            return
        plats = []
        if self.cb_yt.isChecked(): plats.append("YouTube")
        if self.cb_tt.isChecked(): plats.append("TikTok")
        if self.cb_ig.isChecked(): plats.append("Instagram")
        if self.cb_pexels.isChecked(): plats.append("Pexels")
        if self.cb_pixabay.isChecked(): plats.append("Pixabay")
        if self.cb_x.isChecked(): plats.append("X")
        if not plats:
            QMessageBox.warning(self, "Peringatan", "Pilih minimal satu platform!")
            return

        api_status = self._check_api_status()
        warnings = []
        if self.cb_pexels.isChecked() and not api_status["pexels"]:
            warnings.append("Pexels API key belum di-set di Settings")
        if self.cb_pixabay.isChecked() and not api_status["pixabay"]:
            warnings.append("Pixabay API key belum di-set di Settings")
        if self.cb_tt.isChecked() and not api_status["tiktok"]:
            warnings.append("TikTok scraping belum diaktifkan di Settings")
        if self.cb_ig.isChecked() and not api_status["instagram"]:
            warnings.append("Instagram scraping belum diaktifkan di Settings")

        if warnings:
            reply = QMessageBox.question(
                self, "Peringatan",
                "Beberapa platform belum dikonfigurasi:\n" + "\n".join(warnings) +
                "\n\nTetap lanjutkan pencarian?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return

        self.search_btn.setEnabled(False)
        self.search_btn.setText("Mencari...")
        self._s_spinner.start()
        self.progress.setVisible(True)
        self.status.setText(f"Mencari di: {', '.join(plats)}...")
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
        max_row = 0
        max_col = 0
        for i in range(self.grid.count()):
            item = self.grid.itemAt(i)
            if item and item.widget():
                r, c, _, _ = self.grid.getItemPosition(i)
                if r > max_row or (r == max_row and c >= max_col):
                    max_row = r
                    max_col = c
        if max_col >= 3:
            r = max_row + 1
            c = 0
        else:
            r = max_row
            c = max_col + 1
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
        self.search_btn.setText("Cari Video")
        self._s_spinner.stop()
        self.progress.setVisible(False)
        total = sum(len(v) for v in all_r.values())

        if total == 0:
            missing = []
            if self.cb_yt.isChecked():
                missing.append("YouTube (pastikan yt-dlp terinstall: pip install yt-dlp)")
            if self.cb_pexels.isChecked():
                missing.append("Pexels (set API key di Settings)")
            if self.cb_pixabay.isChecked():
                missing.append("Pixabay (set API key di Settings)")
            if self.cb_tt.isChecked():
                missing.append("TikTok (aktifkan scraping di Settings)")
            if self.cb_ig.isChecked():
                missing.append("Instagram (aktifkan scraping di Settings)")
            if self.cb_x.isChecked():
                missing.append("X (install Playwright atau set API key)")
            if missing:
                self.status.setText(f"Tidak ada hasil. Periksa: {', '.join(missing)}")
            else:
                self.status.setText("Tidak ada hasil ditemukan")
            return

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
        self.search_btn.setText("Cari Video")
        self._s_spinner.stop()
        self.progress.setVisible(False)
        self.status.setText(f"Error: {msg}")

    def _clear(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                if hasattr(w, 'cleanup'):
                    w.cleanup()
                w.deleteLater()
        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()
