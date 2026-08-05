from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTextEdit, QGroupBox, QFileDialog,
    QMessageBox, QProgressBar, QFrame, QScrollArea,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtGui import QDesktopServices

from core.script_engine import generate_script, save_script_to_db
from core.script_templates import ScriptTemplateManager
from core.translate_engine import detect_language, translate_text, TARGET_LANGS
from ui.components.badge import Badge
from ui.components.spinner import Spinner
from ui.components.fonts import style_mono


class Worker(QThread):
    finished = pyqtSignal(str, str)
    error = pyqtSignal(str)

    def __init__(self, title, summary, reason, style, custom, video_mode="shorts", chapters=None):
        super().__init__()
        self.title = title
        self.summary = summary
        self.reason = reason
        self.style = style
        self.custom = custom
        self.video_mode = video_mode
        self.chapters = chapters or []

    def run(self):
        try:
            s, p, err = generate_script(
                self.title, self.summary, self.reason, self.style, self.custom,
                self.video_mode, self.chapters,
            )
            if s is None:
                self.error.emit(err or "Tidak ada respons dari AI.")
                return
            self.finished.emit(s, p or "N/A")
        except Exception as e:
            self.error.emit(str(e))


class TranslateWorker(QThread):
    finished = pyqtSignal(str, str)
    error = pyqtSignal(str)

    def __init__(self, text, target_lang):
        super().__init__()
        self.text = text
        self.target_lang = target_lang

    def run(self):
        try:
            result, prov, err = translate_text(self.text, self.target_lang)
            if err:
                self.error.emit(err)
            else:
                self.finished.emit(result, prov or "N/A")
        except Exception as e:
            self.error.emit(str(e))


class TTSWorker(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, text, voice_id, sample_path=None):
        super().__init__()
        self.text = text
        self.voice_id = voice_id
        self.sample_path = sample_path

    def run(self):
        try:
            from core.tts_engine import generate_voice
            path, err = generate_voice(self.text, self.voice_id, self.sample_path)
            if err:
                self.error.emit(err)
            else:
                self.finished.emit(path)
        except Exception as e:
            self.error.emit(str(e))


class TabScript(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._topic_data = {}
        self._template_manager = ScriptTemplateManager()
        self._init_ui()
        self._load_voices()
        self._load_templates()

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

        grp1 = QGroupBox("Topik Terpilih")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(4)
        g1.setContentsMargins(14, 12, 14, 12)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        r1.addWidget(QLabel("Judul:"))
        self.title_label = QLabel("-")
        self.title_label.setStyleSheet("font-weight: bold;")
        r1.addWidget(self.title_label, 1)
        g1.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(QLabel("Ringkasan:"))
        self.summary_label = QLabel("-")
        self.summary_label.setWordWrap(True)
        r2.addWidget(self.summary_label, 1)
        g1.addLayout(r2)

        r3 = QHBoxLayout()
        r3.setSpacing(8)
        r3.addWidget(QLabel("Alasan:"))
        self.reason_label = QLabel("-")
        self.reason_label.setWordWrap(True)
        r3.addWidget(self.reason_label, 1)
        g1.addLayout(r3)

        r4 = QHBoxLayout()
        r4.setSpacing(8)
        r4.addWidget(QLabel("Skor Viral:"))
        self.score_badge = Badge("C")
        r4.addWidget(self.score_badge)
        r4.addStretch()
        g1.addLayout(r4)

        main.addWidget(grp1)

        grp2 = QGroupBox("Gaya Penulisan")
        g2 = QVBoxLayout(grp2)
        g2.setSpacing(4)
        g2.setContentsMargins(14, 12, 14, 12)

        r5 = QHBoxLayout()
        r5.setSpacing(8)
        r5.addWidget(QLabel("Gaya:"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["Misteri", "Bersahabat", "Dramatis", "Edukatif", "Custom"])
        self.style_combo.setMinimumWidth(120)
        self.style_combo.setFixedHeight(26)
        r5.addWidget(self.style_combo)
        r5.addStretch()
        self._spinner = Spinner(12, "#F5A623")
        self._spinner.hide()
        r5.addWidget(self._spinner)
        self.generate_btn = QPushButton("Generate Script")
        self.generate_btn.setProperty("class", "primary")
        self.generate_btn.setFixedWidth(160)
        self.generate_btn.setFixedHeight(28)
        self.generate_btn.clicked.connect(self._on_generate)
        r5.addWidget(self.generate_btn)
        g2.addLayout(r5)

        template_row = QHBoxLayout()
        template_row.setSpacing(8)
        template_row.addWidget(QLabel("Template:"))
        self.template_combo = QComboBox()
        self.template_combo.setMinimumWidth(150)
        self.template_combo.setFixedHeight(26)
        self.template_combo.currentIndexChanged.connect(self._on_template_changed)
        template_row.addWidget(self.template_combo)
        self.template_info_label = QLabel("")
        self.template_info_label.setWordWrap(True)
        self.template_info_label.setStyleSheet("color: #8B95A1; font-size: 10px;")
        template_row.addWidget(self.template_info_label, 1)
        self.manage_templates_btn = QPushButton("Manage Templates")
        self.manage_templates_btn.setProperty("class", "secondary")
        self.manage_templates_btn.setFixedWidth(130)
        self.manage_templates_btn.setFixedHeight(26)
        self.manage_templates_btn.clicked.connect(self._manage_templates)
        template_row.addWidget(self.manage_templates_btn)
        g2.addLayout(template_row)

        main.addWidget(grp2)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(3)
        main.addWidget(self.progress_bar)

        self.provider_label = QLabel("")
        main.addWidget(self.provider_label)

        grp3 = QGroupBox("Naskah")
        g3 = QVBoxLayout(grp3)
        g3.setSpacing(6)
        g3.setContentsMargins(14, 12, 14, 12)

        self.script_edit = QTextEdit()
        self.script_edit.setPlaceholderText("Naskah akan muncul di sini...")
        self.script_edit.setMinimumHeight(100)
        self.script_edit.textChanged.connect(self._update_count)
        g3.addWidget(self.script_edit)

        info = QHBoxLayout()
        info.setSpacing(12)
        self.char_label = QLabel("0 karakter")
        self.char_label.setStyleSheet(style_mono(11, 500) + "color: #8B95A1;")
        info.addWidget(self.char_label)
        self.duration_label = QLabel("0:00")
        self.duration_label.setStyleSheet(style_mono(11, 500) + "color: #F5A623;")
        info.addWidget(self.duration_label)
        self.target_label = QLabel("Target: 60s")
        self.target_label.setStyleSheet("color: #5A6370; font-size: 10px;")
        info.addWidget(self.target_label)
        info.addStretch()
        self.result_label = QLabel("")
        info.addWidget(self.result_label)
        g3.addLayout(info)
        main.addWidget(grp3, 1)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()
        for text, cb in [("Copy", self._copy), ("Download .txt", self._download)]:
            b = QPushButton(text)
            b.setProperty("class", "secondary")
            b.setFixedHeight(26)
            b.clicked.connect(cb)
            btns.addWidget(b)
        save_btn = QPushButton("Save Session")
        save_btn.setProperty("class", "secondary")
        save_btn.setFixedHeight(26)
        save_btn.clicked.connect(self._save_session)
        btns.addWidget(save_btn)
        nxt = QPushButton("Lanjut Tahap 3  →")
        nxt.setProperty("class", "secondary")
        nxt.setFixedHeight(26)
        nxt.clicked.connect(self._next)
        btns.addWidget(nxt)
        main.addLayout(btns)

        grp_translate = QGroupBox("Translate / Multi-Bahasa")
        gt = QVBoxLayout(grp_translate)
        gt.setSpacing(6)
        gt.setContentsMargins(14, 12, 14, 12)

        tr_row = QHBoxLayout()
        tr_row.setSpacing(8)
        self.lang_combo = QComboBox()
        for code, name in TARGET_LANGS:
            self.lang_combo.addItem(name, code)
        self.lang_combo.setMinimumWidth(160)
        self.lang_combo.setFixedHeight(26)
        tr_row.addWidget(self.lang_combo)
        self.detect_btn = QPushButton("Auto Detect")
        self.detect_btn.setProperty("class", "secondary")
        self.detect_btn.setFixedWidth(100)
        self.detect_btn.setFixedHeight(26)
        self.detect_btn.clicked.connect(self._detect_lang)
        tr_row.addWidget(self.detect_btn)
        self.translate_btn = QPushButton("Translate")
        self.translate_btn.setProperty("class", "primary")
        self.translate_btn.setFixedWidth(100)
        self.translate_btn.setFixedHeight(26)
        self.translate_btn.clicked.connect(self._translate)
        tr_row.addWidget(self.translate_btn)
        self._tr_spinner = Spinner(10, "#F5A623")
        self._tr_spinner.hide()
        tr_row.addWidget(self._tr_spinner)
        self.lang_label = QLabel("")
        self.lang_label.setStyleSheet("color: #8B95A1; font-size: 10px;")
        tr_row.addWidget(self.lang_label)
        tr_row.addStretch()
        gt.addLayout(tr_row)

        main.addWidget(grp_translate)

        grp_tts = QGroupBox("Voice Over (TTS)")
        gt = QVBoxLayout(grp_tts)
        gt.setSpacing(6)
        gt.setContentsMargins(14, 12, 14, 12)

        tts_row = QHBoxLayout()
        tts_row.setSpacing(8)
        self.tts_voice_combo = QComboBox()
        self.tts_voice_combo.setMinimumWidth(260)
        self.tts_voice_combo.setFixedHeight(26)
        self.tts_voice_combo.currentIndexChanged.connect(self._on_voice_changed)
        tts_row.addWidget(self.tts_voice_combo, 1)
        self.tts_btn = QPushButton("Generate Voice Over")
        self.tts_btn.setProperty("class", "primary")
        self.tts_btn.setFixedWidth(160)
        self.tts_btn.setFixedHeight(26)
        self.tts_btn.clicked.connect(self._generate_tts)
        tts_row.addWidget(self.tts_btn)
        self._tts_spinner = Spinner(10, "#F5A623")
        self._tts_spinner.hide()
        tts_row.addWidget(self._tts_spinner)
        gt.addLayout(tts_row)

        self._sample_row = QWidget()
        sample_lay = QHBoxLayout(self._sample_row)
        sample_lay.setContentsMargins(0, 0, 0, 0)
        sample_lay.setSpacing(8)
        self._sample_lbl = QLabel("Sample Suara:")
        self._sample_lbl.setStyleSheet("font-size: 10px; color: #8B95A1; background: transparent;")
        sample_lay.addWidget(self._sample_lbl)
        self._sample_path_label = QLabel("Belum ada sample")
        self._sample_path_label.setStyleSheet("font-size: 10px; color: #5A6370; background: transparent;")
        sample_lay.addWidget(self._sample_path_label, 1)
        self._load_sample_btn = QPushButton("Load Sample (.wav/.mp3)")
        self._load_sample_btn.setProperty("class", "secondary")
        self._load_sample_btn.setFixedWidth(160)
        self._load_sample_btn.setFixedHeight(24)
        self._load_sample_btn.clicked.connect(self._load_voice_sample)
        sample_lay.addWidget(self._load_sample_btn)
        self._sample_row.setVisible(False)
        gt.addWidget(self._sample_row)

        tts_player_row = QHBoxLayout()
        tts_player_row.setSpacing(8)
        self.tts_play_btn = QPushButton("▶ Play")
        self.tts_play_btn.setProperty("class", "secondary")
        self.tts_play_btn.setFixedWidth(68)
        self.tts_play_btn.setFixedHeight(26)
        self.tts_play_btn.setEnabled(False)
        self.tts_play_btn.clicked.connect(self._play_tts)
        tts_player_row.addWidget(self.tts_play_btn)
        self.tts_stop_btn = QPushButton("■ Stop")
        self.tts_stop_btn.setProperty("class", "secondary")
        self.tts_stop_btn.setFixedWidth(68)
        self.tts_stop_btn.setFixedHeight(26)
        self.tts_stop_btn.setEnabled(False)
        self.tts_stop_btn.clicked.connect(self._stop_tts)
        tts_player_row.addWidget(self.tts_stop_btn)
        self.tts_save_btn = QPushButton("Save Audio As...")
        self.tts_save_btn.setProperty("class", "secondary")
        self.tts_save_btn.setFixedWidth(110)
        self.tts_save_btn.setFixedHeight(26)
        self.tts_save_btn.setEnabled(False)
        self.tts_save_btn.clicked.connect(self._save_tts)
        tts_player_row.addWidget(self.tts_save_btn)
        tts_player_row.addStretch()
        self.tts_status = QLabel("")
        self.tts_status.setStyleSheet("color: #8B95A1; font-size: 10px; background: transparent;")
        tts_player_row.addWidget(self.tts_status)
        gt.addLayout(tts_player_row)

        self._tts_path = None
        self._voice_sample_path = None
        self._audio_output = QAudioOutput()
        self._audio_output.setVolume(1.0)
        self._player = QMediaPlayer()
        self._player.setAudioOutput(self._audio_output)

        main.addWidget(grp_tts)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def set_topic(self, topic):
        self._topic_data = topic
        self.title_label.setText(topic.get("title", "-"))
        self.summary_label.setText(topic.get("summary", "-"))
        self.reason_label.setText(topic.get("reason", "-"))
        self.score_badge.set_score(topic.get("viral_score", "C"))
        self.script_edit.clear()

    def _on_generate(self):
        if not self._topic_data:
            QMessageBox.warning(self, "Peringatan", "Pilih topik dari Tahap 1.")
            return
        self.generate_btn.setEnabled(False)
        self.generate_btn.setText("Generating...")
        self._spinner.start()
        self.progress_bar.setVisible(True)

        custom = ""
        if self.style_combo.currentText() == "Custom":
            from PyQt6.QtWidgets import QInputDialog
            custom, ok = QInputDialog.getText(self, "Custom", "Instruksi gaya:")
            if not ok:
                self.generate_btn.setEnabled(True)
                self.generate_btn.setText("Generate Script")
                self._spinner.stop()
                self.progress_bar.setVisible(False)
                return

        template_name = self.template_combo.currentData()
        template = self._template_manager.get_template(template_name)
        if template and template.style_instructions:
            custom = template.style_instructions

        self._worker = Worker(
            self._topic_data.get("title", ""), self._topic_data.get("summary", ""),
            self._topic_data.get("reason", ""), self.style_combo.currentText(), custom,
            self._topic_data.get("video_mode", "shorts"),
            self._topic_data.get("chapters", []),
        )
        self._worker.finished.connect(self._on_done)
        self._worker.error.connect(self._on_err)
        self._worker.start()

    def _on_done(self, script, provider):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("Generate Script")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        self.script_edit.setPlainText(script)
        self.provider_label.setText(f"Provider: {provider}")
        self._update_count()
        tid = self._topic_data.get("id")
        if tid:
            save_script_to_db(tid, self.style_combo.currentText(), script)
        self._notify(provider)
        self._worker = None

    def _on_err(self, msg):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("Generate Script")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "Error", msg)
        self._worker = None

    def _update_count(self):
        text = self.script_edit.toPlainText()
        n = len(text)
        self.char_label.setText(f"{n:,} karakter")

        words = len(text.split())
        total_sec = int(words * 60 / 150)
        minutes = total_sec // 60
        seconds = total_sec % 60
        self.duration_label.setText(f"{minutes}:{seconds:02d}")

        video_mode = self._topic_data.get("video_mode", "shorts")
        if video_mode == "long":
            self.target_label.setText("Target: 8-15+ min")
            if n > 10000:
                self.char_label.setStyleSheet(style_mono(11, 700) + "color: #F5A623;")
            elif n > 5000:
                self.char_label.setStyleSheet(style_mono(11, 500) + "color: #4FBF8B;")
            else:
                self.char_label.setStyleSheet(style_mono(11, 500) + "color: #8B95A1;")
        else:
            self.target_label.setText("Target: 60s")
            if n > 3000:
                self.char_label.setStyleSheet(style_mono(11, 700) + "color: #F5A623;")
            elif n > 2000:
                self.char_label.setStyleSheet(style_mono(11, 500) + "color: #4FBF8B;")
            else:
                self.char_label.setStyleSheet(style_mono(11, 500) + "color: #8B95A1;")

    def _copy(self):
        t = self.script_edit.toPlainText()
        if t:
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText(t)
            self.result_label.setText("✓ Tersalin")

    def _download(self):
        t = self.script_edit.toPlainText()
        if not t:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Simpan", "naskah.txt", "Text (*.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(t)
            self.result_label.setText("✓ Tersimpan")

    def _save_session(self):
        w = self.parent()
        while w:
            if hasattr(w, "save_current_session"):
                w.save_current_session()
                self.result_label.setText("✓ Session saved")
                return
            w = w.parent()

    def _detect_lang(self):
        text = self.script_edit.toPlainText()
        if not text.strip():
            return
        self.detect_btn.setEnabled(False)
        self._tr_spinner.show()
        self.lang_label.setText("Detecting...")

        class DetectWorker(QThread):
            finished = pyqtSignal(str, str)
            error = pyqtSignal(str)
            def __init__(self, t):
                super().__init__()
                self.t = t
            def run(self):
                try:
                    lang, prov, err = detect_language(self.t)
                    if err:
                        self.error.emit(err)
                    else:
                        self.finished.emit(lang, prov or "N/A")
                except Exception as e:
                    self.error.emit(str(e))

        self._detect_worker = DetectWorker(text)
        self._detect_worker.finished.connect(self._on_detect_done)
        self._detect_worker.error.connect(self._on_detect_error)
        self._detect_worker.start()

    def _on_detect_done(self, lang, provider):
        self.detect_btn.setEnabled(True)
        self._tr_spinner.hide()
        lang_name = dict(TARGET_LANGS).get(lang, lang)
        self.lang_label.setText(f"Detected: {lang_name}")

        for i in range(self.lang_combo.count()):
            if self.lang_combo.itemData(i) == lang:
                self.lang_combo.setCurrentIndex(i)
                break
        self._detect_worker = None

    def _on_detect_error(self, msg):
        self.detect_btn.setEnabled(True)
        self._tr_spinner.hide()
        self.lang_label.setText(f"Error: {msg}")
        self._detect_worker = None

    def _translate(self):
        text = self.script_edit.toPlainText()
        if not text.strip():
            return
        target = self.lang_combo.currentData()
        self.translate_btn.setEnabled(False)
        self.translate_btn.setText("Translating...")
        self._tr_spinner.show()

        self._tr_worker = TranslateWorker(text, target)
        self._tr_worker.finished.connect(self._on_translate_done)
        self._tr_worker.error.connect(self._on_translate_err)
        self._tr_worker.start()

    def _on_translate_done(self, result, provider):
        self.translate_btn.setEnabled(True)
        self.translate_btn.setText("Translate")
        self._tr_spinner.hide()
        self.script_edit.setPlainText(result)
        self.result_label.setText(f"✓ Translated ({provider})")
        self._update_count()
        self._tr_worker = None

    def _on_translate_err(self, msg):
        self.translate_btn.setEnabled(True)
        self.translate_btn.setText("Translate")
        self._tr_spinner.hide()
        QMessageBox.critical(self, "Translation Error", msg)
        self._tr_worker = None

    def _load_voices(self):
        from core.tts_engine import get_all_voices
        voices = get_all_voices()
        self.tts_voice_combo.clear()
        for voice_id, label in voices:
            self.tts_voice_combo.addItem(label, voice_id)

    def _load_templates(self):
        self.template_combo.clear()
        templates = self._template_manager.get_templates()
        for t in templates:
            self.template_combo.addItem(t.name, t.name)

    def _on_template_changed(self, index):
        template_name = self.template_combo.currentData()
        template = self._template_manager.get_template(template_name)
        if template:
            self.template_info_label.setText(template.description)

    def _manage_templates(self):
        from ui.template_dialog import TemplateDialog
        dialog = TemplateDialog(self._template_manager, self)
        if dialog.exec():
            self._refresh_templates()

    def _refresh_templates(self):
        self.template_combo.clear()
        templates = self._template_manager.get_templates()
        for t in templates:
            self.template_combo.addItem(t.name, t.name)

    def _on_voice_changed(self, index):
        from core.tts_engine import CHATTERBOX_VOICE_ID
        from core.secure_store import secure_get
        voice_id = self.tts_voice_combo.currentData()
        engine = secure_get("tts_engine") or "edge"
        self._sample_row.setVisible(voice_id == CHATTERBOX_VOICE_ID or engine == "coqui")

    def _load_voice_sample(self):
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Sample Suara", "",
            "Audio (*.wav *.mp3 *.ogg *.flac);;All Files (*)"
        )
        if path:
            self._voice_sample_path = path
            name = path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            self._sample_path_label.setText(f"✓ {name}")
            self._sample_path_label.setStyleSheet("font-size: 10px; color: #4FBF8B; background: transparent;")

    def _generate_tts(self):
        text = self.script_edit.toPlainText()
        if not text.strip():
            QMessageBox.warning(self, "Peringatan", "Tidak ada naskah untuk dijadikan voice over.")
            return
        voice_id = self.tts_voice_combo.currentData()
        if not voice_id:
            return

        self.tts_btn.setEnabled(False)
        self.tts_btn.setText("Generating...")
        self._tts_spinner.show()
        self.tts_status.setText("Generating voice over...")

        self._tts_worker = TTSWorker(text, voice_id, self._voice_sample_path)
        self._tts_worker.finished.connect(self._on_tts_done)
        self._tts_worker.error.connect(self._on_tts_err)
        self._tts_worker.start()

    def _on_tts_done(self, path):
        self.tts_btn.setEnabled(True)
        self.tts_btn.setText("Generate Voice Over")
        self._tts_spinner.hide()
        self._tts_path = path
        self.tts_play_btn.setEnabled(True)
        self.tts_stop_btn.setEnabled(True)
        self.tts_save_btn.setEnabled(True)
        self.tts_status.setText("✓ Voice over generated")
        self._tts_worker = None

    def _on_tts_err(self, msg):
        self.tts_btn.setEnabled(True)
        self.tts_btn.setText("Generate Voice Over")
        self._tts_spinner.hide()
        self.tts_status.setText(f"Error: {msg}")
        self._tts_worker = None

    def _play_tts(self):
        if not self._tts_path:
            return
        self._player.setSource(QUrl.fromLocalFile(self._tts_path))
        self._player.play()

    def _stop_tts(self):
        self._player.stop()

    def _save_tts(self):
        if not self._tts_path:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Audio", "voice_over.mp3", "Audio (*.mp3)")
        if path:
            import shutil
            shutil.copy2(self._tts_path, path)
            self.tts_status.setText(f"✓ Audio saved to {path}")

    def _next(self):
        w = self.parent()
        while w:
            if hasattr(w, "stack"):
                i = w.stack.currentIndex()
                if i < w.stack.count() - 1:
                    w._switch_tab(i + 1)
                break
            w = w.parent()

    def _notify(self, provider):
        if not provider or provider == "N/A":
            return
        w = self.parent()
        while w:
            if hasattr(w, "notify_provider"):
                w.notify_provider(provider)
                break
            w = w.parent()
