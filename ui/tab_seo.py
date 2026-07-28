from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QGroupBox, QMessageBox, QProgressBar, QFrame,
    QScrollArea,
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
            r, p = generate_seo(self.title, self.summary, self.script)
            if r is None:
                self.err.emit("Tidak ada respons dari AI.")
                return
            self.done.emit(r, p or "N/A")
        except Exception as e:
            self.err.emit(str(e))


class CopyRow(QFrame):
    def __init__(self, text):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("CopyRow { background: #0D1117; border: 1px solid #2A3138; border-radius: 6px; } CopyRow:hover { border-color: #3D4650; }")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 6, 6)
        lay.setSpacing(8)
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(lbl, 1)
        b = QPushButton("Copy")
        b.setProperty("class", "secondary")
        b.setFixedWidth(50)
        b.setFixedHeight(24)
        b.clicked.connect(lambda: __import__("PyQt6.QtWidgets", fromlist=["QApplication"]).QApplication.clipboard().setText(text))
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
            lbl.setStyleSheet("background: #E8A33D15; color: #E8A33D; border: 1px solid #E8A33D33; padding: 4px 10px; border-radius: 12px; font-size: 11px;")
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._lay.insertWidget(self._lay.count() - 1, lbl)


class TabSeo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._topic = {}
        self._script = ""
        self._init_ui()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(6)

        grp1 = QGroupBox("Informasi Video")
        g1 = QVBoxLayout(grp1)
        g1.setSpacing(3)
        g1.setContentsMargins(6, 4, 6, 6)

        row_title = QHBoxLayout()
        row_title.setSpacing(6)
        row_title.addWidget(QLabel("Judul:"))
        self.title_lbl = QLabel("-")
        row_title.addWidget(self.title_lbl, 1)
        g1.addLayout(row_title)

        row_sum = QHBoxLayout()
        row_sum.setSpacing(8)
        row_sum.addWidget(QLabel("Ringkasan:"))
        self.sum_lbl = QLabel("-")
        self.sum_lbl.setWordWrap(True)
        row_sum.addWidget(self.sum_lbl, 1)
        g1.addLayout(row_sum)

        main.addWidget(grp1)

        btn = QHBoxLayout()
        btn.addStretch()
        self._spinner = Spinner(14, "#E8A33D")
        self._spinner.hide()
        btn.addWidget(self._spinner)
        self.gen_btn = QPushButton("  Generate SEO")
        self.gen_btn.setProperty("class", "primary")
        self.gen_btn.setFixedWidth(180)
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

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        rw = QWidget()
        rl = QVBoxLayout(rw)
        rl.setSpacing(6)
        rl.setContentsMargins(0, 0, 0, 0)

        grp2 = QGroupBox("Alternatif Judul")
        self.titles_lay = QVBoxLayout(grp2)
        self.titles_lay.setSpacing(6)
        rl.addWidget(grp2)

        grp3 = QGroupBox("Deskripsi")
        g3 = QVBoxLayout(grp3)
        g3.setSpacing(6)
        self.desc = QTextEdit()
        self.desc.setReadOnly(True)
        self.desc.setMaximumHeight(80)
        g3.addWidget(self.desc)
        db = QPushButton("Copy Deskripsi")
        db.setProperty("class", "secondary")
        db.setFixedWidth(110)
        db.clicked.connect(self._copy_desc)
        g3.addWidget(db, alignment=Qt.AlignmentFlag.AlignRight)
        rl.addWidget(grp3)

        grp4 = QGroupBox("Keywords")
        grp4_lay = QVBoxLayout(grp4)
        self.kw_chips = Chips()
        grp4_lay.addWidget(self.kw_chips)
        rl.addWidget(grp4)

        grp5 = QGroupBox("Hashtag")
        grp5_lay = QVBoxLayout(grp5)
        self.ht_chips = Chips()
        grp5_lay.addWidget(self.ht_chips)
        rl.addWidget(grp5)

        rl.addStretch()
        scroll.setWidget(rw)
        main.addWidget(scroll, 1)

    def set_data(self, topic, script):
        self._topic = topic
        self._script = script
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
        self.gen_btn.setText("  Generating...")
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
        self.gen_btn.setText("  Generate SEO")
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
        self.kw_chips.set(result.get("keywords", []))
        self.ht_chips.set(result.get("hashtags", []), "#")
        self._notify(prov)

    def _on_err(self, msg):
        self.gen_btn.setEnabled(True)
        self.gen_btn.setText("  Generate SEO")
        self._spinner.stop()
        self.progress.setVisible(False)
        QMessageBox.critical(self, "Error", msg)

    def _copy_desc(self):
        t = self.desc.toPlainText()
        if t:
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText(t)

    def _notify(self, prov):
        if not prov or prov == "N/A":
            return
        w = self.parent()
        while w:
            if hasattr(w, "notify_provider"):
                w.notify_provider(prov)
                break
            w = w.parent()
