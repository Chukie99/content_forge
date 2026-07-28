from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QComboBox, QLineEdit, QSpinBox, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QCheckBox, QGroupBox,
    QScrollArea, QFrame, QMessageBox, QProgressBar,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from core.db import mark_topic_used
from core.topic_engine import generate_topics
from ui.components.badge import Badge
from ui.components.spinner import Spinner


class GenerateWorker(QThread):
    finished = pyqtSignal(list, str)
    error = pyqtSignal(str)

    def __init__(self, mode, language, categories, target_audience, count):
        super().__init__()
        self.mode = mode
        self.language = language
        self.categories = categories
        self.target_audience = target_audience
        self.count = count

    def run(self):
        try:
            topics, provider = generate_topics(
                self.mode, self.language, self.categories,
                self.target_audience, self.count,
            )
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
        self._init_ui()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(6)

        grp1 = QGroupBox("Parameter Riset")
        g1 = QGridLayout(grp1)
        g1.setSpacing(4)
        g1.setContentsMargins(6, 4, 6, 6)

        g1.addWidget(QLabel("Mode:"), 0, 0)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Trending", "Evergreen"])
        g1.addWidget(self.mode_combo, 0, 1)

        g1.addWidget(QLabel("Bahasa:"), 0, 2)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["Indonesia", "English", "Custom"])
        self.lang_combo.currentTextChanged.connect(
            lambda t: self.custom_lang_input.setVisible(t == "Custom"))
        g1.addWidget(self.lang_combo, 0, 3)

        self.custom_lang_input = QLineEdit()
        self.custom_lang_input.setPlaceholderText("Bahasa custom...")
        self.custom_lang_input.setVisible(False)
        g1.addWidget(self.custom_lang_input, 0, 4)

        g1.addWidget(QLabel("Jumlah:"), 1, 0)
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 20)
        self.count_spin.setValue(5)
        g1.addWidget(self.count_spin, 1, 1)

        g1.addWidget(QLabel("Target Audiens:"), 1, 2)
        self.audience_combo = QComboBox()
        self.audience_combo.addItems([
            "Semua Umur", "Remaja (13-18)", "Dewasa Muda (19-30)",
            "Dewasa (31-45)", "Pria", "Wanita", "Pelajar",
            "Profesional", "Gamer", "Tech Enthusiast",
        ])
        g1.addWidget(self.audience_combo, 1, 3, 1, 2)

        main.addWidget(grp1)

        grp_cat = QGroupBox("Kategori")
        cat_lay = QVBoxLayout(grp_cat)
        cat_lay.setSpacing(4)
        cat_lay.setContentsMargins(6, 2, 6, 6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(100)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        cat_w = QWidget()
        self._cat_lay = QGridLayout(cat_w)
        self._cat_lay.setSpacing(2)
        self._cat_lay.setContentsMargins(2, 2, 2, 2)

        cols = 3
        for i, name in enumerate(self.DEFAULT_CATEGORIES):
            cb = QCheckBox(name)
            self._category_checks.append(cb)
            self._cat_lay.addWidget(cb, i // cols, i % cols)

        scroll.setWidget(cat_w)
        cat_lay.addWidget(scroll)
        main.addWidget(grp_cat)

        add_row = QHBoxLayout()
        add_row.setSpacing(4)
        self.new_cat_input = QLineEdit()
        self.new_cat_input.setPlaceholderText("Kategori baru...")
        add_row.addWidget(self.new_cat_input, 1)
        add_btn = QPushButton("+ Tambah")
        add_btn.setFixedWidth(90)
        add_btn.clicked.connect(self._add_category)
        add_row.addWidget(add_btn)
        main.addLayout(add_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.generate_btn = QPushButton("  Generate Topik")
        self.generate_btn.setProperty("class", "primary")
        self.generate_btn.setFixedWidth(180)
        self.generate_btn.clicked.connect(self._on_generate)
        self._spinner = Spinner(14, "#14181C")
        self._spinner.hide()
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

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Judul", "Ringkasan", "Alasan", "Skor", "Aksi"])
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

        main.addWidget(grp2, 1)

    def _add_category(self):
        name = self.new_cat_input.text().strip()
        if not name:
            return
        for cb in self._category_checks:
            if cb.text() == name:
                return
        cb = QCheckBox(name)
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
        self.generate_btn.setText("  Generating...")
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

        self._worker = GenerateWorker(
            self.mode_combo.currentText(), lang, cats,
            self.audience_combo.currentText(), self.count_spin.value(),
        )
        self._worker.finished.connect(self._on_done)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_done(self, topics, provider):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("  Generate Topik")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        self.provider_label.setText(f"{'Berhasil' if topics else 'Tidak ada topik'} • {provider}")
        self._topics = topics
        self._fill_table(topics)
        self._notify(provider)

    def _on_error(self, msg):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("  Generate Topik")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "Error", msg)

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
            btn.setFixedWidth(80)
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
