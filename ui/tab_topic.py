from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QComboBox, QLineEdit, QSpinBox, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QGroupBox,
    QScrollArea, QFrame, QMessageBox, QProgressBar,
    QButtonGroup,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from core.db import mark_topic_used
from core.topic_engine import generate_topics
from ui.components.badge import Badge
from ui.components.icons import Icons
from ui.components.spinner import Spinner

MODE_SHORTS = "shorts"
MODE_LONG = "long"


class GenerateWorker(QThread):
    finished = pyqtSignal(list, str)
    error = pyqtSignal(str)

    def __init__(self, mode, language, categories, target_audience, count, template_id=None, video_mode="shorts"):
        super().__init__()
        self.mode = mode
        self.language = language
        self.categories = categories
        self.target_audience = target_audience
        self.count = count
        self.template_id = template_id
        self.video_mode = video_mode

    def run(self):
        try:
            topics, provider, error = generate_topics(
                self.mode, self.language, self.categories,
                self.target_audience, self.count, self.template_id,
                self.video_mode,
            )
            if error and not topics:
                self.error.emit(error)
                return
            self.finished.emit(topics, provider or "N/A")
        except Exception as e:
            self.error.emit(str(e))


class TabTopic(QWidget):
    topic_selected = pyqtSignal(dict)
    DEFAULT_CATEGORIES = [
        "Fakta Sejarah", "Viral", "Fakta Menarik", "Teknologi", "Olahraga",
        "Kesehatan", "Psikologi", "Makanan & Kuliner", "Travel & Wisata",
        "Finansial & Investasi", "Pop Culture", "Film & Anime",
        "Sains & Alam", "Motivasi", "Horor & Misteri", "Otomotif",
        "Musik", "Gaming", "Fashion & Gaya Hidup", "Hubungan & Cinta",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._topics = []
        self._category_checks = []
        self._niche_templates = []
        self._video_mode = MODE_SHORTS
        self._init_ui()
        self._load_niche_templates()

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

        grp_mode = QGroupBox("Video Mode")
        mode_lay = QHBoxLayout(grp_mode)
        mode_lay.setSpacing(10)
        mode_lay.setContentsMargins(14, 12, 14, 12)

        self._mode_group = QButtonGroup(self)
        self.radio_shorts = QPushButton("Shorts / TikTok (< 1 Menit)")
        self.radio_shorts.setProperty("class", "chip")
        self.radio_shorts.setCheckable(True)
        self.radio_shorts.setChecked(True)
        self.radio_shorts.setCursor(Qt.CursorShape.PointingHandCursor)
        self.radio_shorts.setToolTip("Topik pendek, hook kuat, durasi < 60 detik")
        self._mode_group.addButton(self.radio_shorts, 0)
        mode_lay.addWidget(self.radio_shorts)

        self.radio_long = QPushButton("YouTube Long Video (8-15+ Menit)")
        self.radio_long.setProperty("class", "chip")
        self.radio_long.setCheckable(True)
        self.radio_long.setCursor(Qt.CursorShape.PointingHandCursor)
        self.radio_long.setToolTip("Topik mendalam, multi-chapter, durasi 8-15+ menit")
        self._mode_group.addButton(self.radio_long, 1)
        mode_lay.addWidget(self.radio_long)

        mode_lay.addSpacing(8)

        self._mode_desc = QLabel("Short-form: Hook kuat, single angle, < 60 detik")
        self._mode_desc.setStyleSheet(
            "color: #FFB940; font-size: 10px; font-weight: 600; padding: 6px 10px; "
            "background: #F5A6231A; border: 1px solid #F5A62344; border-radius: 6px;")
        mode_lay.addWidget(self._mode_desc)

        mode_lay.addStretch()

        self.radio_shorts.toggled.connect(self._on_mode_changed)
        self.radio_long.toggled.connect(self._on_mode_changed)

        main.addWidget(grp_mode)

        grp1 = QGroupBox("Parameter Riset")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(8)
        g1.setContentsMargins(14, 12, 14, 12)

        row_niche = QHBoxLayout()
        row_niche.setSpacing(8)
        row_niche.addWidget(QLabel("Niche Template:"))
        self.niche_combo = QComboBox()
        self.niche_combo.setMinimumWidth(200)
        self.niche_combo.setFixedHeight(26)
        self.niche_combo.currentIndexChanged.connect(self._on_niche_changed)
        row_niche.addWidget(self.niche_combo, 1)
        self.manage_niche_btn = QPushButton("Manage")
        self.manage_niche_btn.setProperty("class", "secondary")
        self.manage_niche_btn.setFixedWidth(72)
        self.manage_niche_btn.setFixedHeight(26)
        self.manage_niche_btn.clicked.connect(self._open_niche_manager)
        row_niche.addWidget(self.manage_niche_btn)
        g1.addLayout(row_niche)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Trending", "Evergreen"])
        self.mode_combo.setMinimumWidth(120)
        self.mode_combo.setFixedHeight(26)
        row1.addWidget(self.mode_combo)
        row1.addWidget(QLabel("Jumlah:"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 20)
        self.count_spin.setValue(5)
        self.count_spin.setMinimumWidth(60)
        self.count_spin.setFixedHeight(26)
        row1.addWidget(self.count_spin)
        row1.addStretch()
        g1.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(QLabel("Bahasa:"))
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["Indonesia", "English", "Custom"])
        self.lang_combo.setMinimumWidth(120)
        self.lang_combo.setFixedHeight(26)
        self.lang_combo.currentTextChanged.connect(
            lambda t: self.custom_lang_input.setVisible(t == "Custom"))
        row2.addWidget(self.lang_combo)
        self.custom_lang_input = QLineEdit()
        self.custom_lang_input.setPlaceholderText("Bahasa custom...")
        self.custom_lang_input.setVisible(False)
        self.custom_lang_input.setMinimumWidth(120)
        self.custom_lang_input.setFixedHeight(26)
        row2.addWidget(self.custom_lang_input)
        row2.addStretch()
        g1.addLayout(row2)

        row3 = QHBoxLayout()
        row3.setSpacing(8)
        row3.addWidget(QLabel("Target Audiens:"))
        self.audience_combo = QComboBox()
        self.audience_combo.addItems([
            "Semua Umur", "Remaja (13-18)", "Dewasa Muda (19-30)",
            "Dewasa (31-45)", "Pria", "Wanita", "Pelajar",
            "Profesional", "Gamer", "Tech Enthusiast",
        ])
        self.audience_combo.setMinimumWidth(200)
        self.audience_combo.setFixedHeight(26)
        row3.addWidget(self.audience_combo)
        row3.addStretch()
        g1.addLayout(row3)

        main.addWidget(grp1)

        grp_cat = QGroupBox("Kategori")
        cat_lay = QVBoxLayout(grp_cat)
        cat_lay.setSpacing(8)
        cat_lay.setContentsMargins(14, 12, 14, 12)

        cat_scroll = QScrollArea()
        cat_scroll.setWidgetResizable(True)
        cat_scroll.setFixedHeight(150)
        cat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        cat_w = QWidget()
        self._cat_lay = QGridLayout(cat_w)
        self._cat_lay.setSpacing(4)
        self._cat_lay.setContentsMargins(2, 2, 2, 2)

        cols = 3
        for i, name in enumerate(self.DEFAULT_CATEGORIES):
            cb = self._make_category_chip(name)
            self._category_checks.append(cb)
            self._cat_lay.addWidget(cb, i // cols, i % cols)

        cat_scroll.setWidget(cat_w)
        cat_lay.addWidget(cat_scroll)

        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.new_cat_input = QLineEdit()
        self.new_cat_input.setPlaceholderText("Kategori baru...")
        self.new_cat_input.setFixedHeight(28)
        add_row.addWidget(self.new_cat_input, 1)
        add_btn = QPushButton("+ Tambah")
        add_btn.setProperty("class", "secondary")
        add_btn.setMinimumWidth(90)
        add_btn.setFixedHeight(28)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._add_category)
        add_row.addWidget(add_btn)
        cat_lay.addLayout(add_row)

        main.addWidget(grp_cat)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._spinner = Spinner(12, "#F5A623")
        self._spinner.hide()
        btn_row.addWidget(self._spinner)
        self.generate_btn = QPushButton(f"{Icons.BOLT}  Generate Topik")
        self.generate_btn.setProperty("class", "primary")
        self.generate_btn.setMinimumWidth(180)
        self.generate_btn.setFixedHeight(36)
        self.generate_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.generate_btn.clicked.connect(self._on_generate)
        btn_row.addWidget(self.generate_btn)
        main.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(3)
        main.addWidget(self.progress_bar)

        self.provider_label = QLabel("")
        main.addWidget(self.provider_label)

        grp2 = QGroupBox("Hasil Riset")
        g2 = QVBoxLayout(grp2)
        g2.setSpacing(6)
        g2.setContentsMargins(14, 12, 14, 12)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Judul", "Ringkasan", "Alasan", "Skor", "Aksi"])
        self.table.setMinimumHeight(180)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        g2.addWidget(self.table)

        main.addWidget(grp2)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def _on_mode_changed(self):
        if self.radio_shorts.isChecked():
            self._video_mode = MODE_SHORTS
            self._mode_desc.setText("Short-form: Hook kuat, single angle, < 60 detik")
        else:
            self._video_mode = MODE_LONG
            self._mode_desc.setText("Long-form: Multi-chapter, deep dive, 8-15+ menit")

    def get_video_mode(self):
        return self._video_mode

    def _make_category_chip(self, name):
        cb = QPushButton(name)
        cb.setProperty("class", "chip-cat")
        cb.setCheckable(True)
        cb.setCursor(Qt.CursorShape.PointingHandCursor)
        return cb

    def _add_category(self):
        name = self.new_cat_input.text().strip()
        if not name:
            return
        for cb in self._category_checks:
            if cb.text() == name:
                return
        cb = self._make_category_chip(name)
        cb.setChecked(True)
        self._category_checks.append(cb)
        count = len(self._category_checks) - 1
        cols = 3
        self._cat_lay.addWidget(cb, count // cols, count % cols)
        self.new_cat_input.clear()

    def _on_generate(self):
        cats = [cb.text() for cb in self._category_checks if cb.isChecked()]
        if not cats:
            QMessageBox.warning(self, "Peringatan", "Pilih minimal satu kategori.")
            return

        self.generate_btn.setEnabled(False)
        self.generate_btn.setText("Generating...")
        self._spinner.start()
        self.progress_bar.setVisible(True)
        self.provider_label.setText("Menghubungi AI...")

        lang = self.lang_combo.currentText()
        if lang == "Custom":
            lang = self.custom_lang_input.text().strip() or "Custom"
        elif lang == "Indonesia":
            lang = "id"
        else:
            lang = "en"

        template_id = self.niche_combo.currentData()

        self._worker = GenerateWorker(
            self.mode_combo.currentText(), lang, cats,
            self.audience_combo.currentText(), self.count_spin.value(),
            template_id, self._video_mode,
        )
        self._worker.finished.connect(self._on_done)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_done(self, topics, provider):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText(f"{Icons.BOLT}  Generate Topik")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        self.provider_label.setText(f"{'Berhasil' if topics else 'Tidak ada topik'} • {provider}")
        self._topics = topics
        self._fill_table(topics)
        self._notify(provider)
        self._worker = None
        if topics:
            self.table.selectRow(0)
            self.topic_selected.emit(self._topics[0])

    def _on_error(self, msg):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText(f"{Icons.BOLT}  Generate Topik")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "Error", msg)
        self._worker = None

    def _fill_table(self, topics):
        self.table.setRowCount(len(topics))
        for r, t in enumerate(topics):
            self.table.setItem(r, 0, QTableWidgetItem(t["title"]))
            self.table.setItem(r, 1, QTableWidgetItem(t.get("summary", "")))
            self.table.setItem(r, 2, QTableWidgetItem(t.get("reason", "")))
            badge = Badge(t.get("viral_score", "C"))
            self.table.setCellWidget(r, 3, badge)
            btn = QPushButton("Gunakan")
            btn.setProperty("class", "secondary")
            btn.setFixedWidth(72)
            btn.setFixedHeight(24)
            btn.clicked.connect(lambda _, row=r: self._use(row))
            self.table.setCellWidget(r, 4, btn)

    def _use(self, row):
        if row >= len(self._topics):
            return
        t = self._topics[row]
        tid = t.get("id")
        if tid:
            mark_topic_used(tid)
        self.topic_selected.emit(t)

    def _notify(self, provider):
        if not provider or provider == "N/A":
            return
        w = self.parent()
        while w:
            if hasattr(w, "notify_provider"):
                w.notify_provider(provider)
                break
            w = w.parent()

    def _load_niche_templates(self):
        import json
        from core.db import get_niche_templates, seed_default_niche_template
        seed_default_niche_template()
        self._niche_templates = get_niche_templates()
        self.niche_combo.blockSignals(True)
        self.niche_combo.clear()
        for t in self._niche_templates:
            self.niche_combo.addItem(t["name"], t["id"])
        self.niche_combo.blockSignals(False)

    def _on_niche_changed(self, index):
        if index < 0 or index >= len(self._niche_templates):
            return
        t = self._niche_templates[index]
        try:
            clusters = json.loads(t.get("clusters_json", "[]"))
        except (json.JSONDecodeError, TypeError):
            clusters = []
        try:
            emotions = json.loads(t.get("emotion_triggers_json", "[]"))
        except (json.JSONDecodeError, TypeError):
            emotions = []
        self._update_categories_from_clusters(clusters)

    def _update_categories_from_clusters(self, clusters):
        for cb in self._category_checks:
            cb.setChecked(False)
        for cb in self._category_checks:
            if cb.text() in clusters:
                cb.setChecked(True)

    def _open_niche_manager(self):
        from ui.niche_dialog import NicheTemplateDialog
        dialog = NicheTemplateDialog(self)
        dialog.template_changed.connect(self._load_niche_templates)
        dialog.exec()
