from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QComboBox, QPushButton, QTextEdit, QGroupBox, QFileDialog,
    QMessageBox, QProgressBar, QFrame,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from core.script_engine import generate_script, save_script_to_db
from ui.components.badge import Badge
from ui.components.spinner import Spinner
from ui.components.fonts import style_mono


class Worker(QThread):
    finished = pyqtSignal(str, str)
    error = pyqtSignal(str)

    def __init__(self, title, summary, reason, style, custom):
        super().__init__()
        self.title = title
        self.summary = summary
        self.reason = reason
        self.style = style
        self.custom = custom

    def run(self):
        try:
            s, p = generate_script(self.title, self.summary, self.reason, self.style, self.custom)
            if s is None:
                self.error.emit("Tidak ada respons dari AI.")
                return
            self.finished.emit(s, p or "N/A")
        except Exception as e:
            self.error.emit(str(e))


class TabScript(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._topic_data = {}
        self._init_ui()

    def _init_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(6)

        grp1 = QGroupBox("Topik Terpilih")
        g1 = QGridLayout(grp1)
        g1.setSpacing(4)
        g1.setContentsMargins(6, 4, 6, 6)

        g1.addWidget(QLabel("Judul:"), 0, 0)
        self.title_label = QLabel("-")
        g1.addWidget(self.title_label, 0, 1)

        g1.addWidget(QLabel("Ringkasan:"), 1, 0)
        self.summary_label = QLabel("-")
        self.summary_label.setWordWrap(True)
        g1.addWidget(self.summary_label, 1, 1)

        g1.addWidget(QLabel("Alasan:"), 2, 0)
        self.reason_label = QLabel("-")
        self.reason_label.setWordWrap(True)
        g1.addWidget(self.reason_label, 2, 1)

        g1.addWidget(QLabel("Skor Viral:"), 3, 0)
        self.score_badge = Badge("C")
        g1.addWidget(self.score_badge, 3, 1)

        main.addWidget(grp1)

        grp2 = QGroupBox("Gaya Penulisan")
        g2 = QHBoxLayout(grp2)
        g2.setSpacing(6)
        g2.setContentsMargins(6, 4, 6, 6)
        g2.addWidget(QLabel("Gaya:"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["Misteri", "Bersahabat", "Dramatis", "Edukatif", "Custom"])
        g2.addWidget(self.style_combo, 1)
        self._spinner_btn_row = QHBoxLayout()
        self._spinner_btn_row.setSpacing(6)
        self.generate_btn = QPushButton("  Generate Script")
        self.generate_btn.setProperty("class", "primary")
        self.generate_btn.setFixedWidth(180)
        self.generate_btn.clicked.connect(self._on_generate)
        self._spinner = Spinner(14, "#E8A33D")
        self._spinner.hide()
        self._spinner_btn_row.addWidget(self._spinner)
        self._spinner_btn_row.addWidget(self.generate_btn)
        g2.addLayout(self._spinner_btn_row)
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

        self.script_edit = QTextEdit()
        self.script_edit.setPlaceholderText("Naskah akan muncul di sini...")
        self.script_edit.textChanged.connect(self._update_count)
        g3.addWidget(self.script_edit)

        info = QHBoxLayout()
        self.char_label = QLabel("0 karakter")
        self.char_label.setStyleSheet(style_mono(12, 500) + "color: #8B95A1;")
        info.addWidget(self.char_label)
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
            b.clicked.connect(cb)
            btns.addWidget(b)
        nxt = QPushButton("Lanjut Tahap 3  →")
        nxt.setProperty("class", "secondary")
        nxt.clicked.connect(self._next)
        btns.addWidget(nxt)
        main.addLayout(btns)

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
        self.generate_btn.setText("  Generating...")
        self._spinner.start()
        self.progress_bar.setVisible(True)

        custom = ""
        if self.style_combo.currentText() == "Custom":
            from PyQt6.QtWidgets import QInputDialog
            custom, ok = QInputDialog.getText(self, "Custom", "Instruksi gaya:")
            if not ok:
                self.generate_btn.setEnabled(True)
                self.generate_btn.setText("  Generate Script")
                self._spinner.stop()
                self.progress_bar.setVisible(False)
                return

        self._worker = Worker(
            self._topic_data.get("title", ""), self._topic_data.get("summary", ""),
            self._topic_data.get("reason", ""), self.style_combo.currentText(), custom,
        )
        self._worker.finished.connect(self._on_done)
        self._worker.error.connect(self._on_err)
        self._worker.start()

    def _on_done(self, script, provider):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("  Generate Script")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        self.script_edit.setPlainText(script)
        self.provider_label.setText(f"Provider: {provider}")
        self._update_count()
        tid = self._topic_data.get("id")
        if tid:
            save_script_to_db(tid, self.style_combo.currentText(), script)
        self._notify(provider)

    def _on_err(self, msg):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("  Generate Script")
        self._spinner.stop()
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "Error", msg)

    def _update_count(self):
        n = len(self.script_edit.toPlainText())
        self.char_label.setText(f"{n:,} karakter")
        if n > 3000:
            self.char_label.setStyleSheet(style_mono(12, 700) + "color: #E8A33D;")
        elif n > 2000:
            self.char_label.setStyleSheet(style_mono(12, 500) + "color: #4FBF8B;")
        else:
            self.char_label.setStyleSheet(style_mono(12, 500) + "color: #8B95A1;")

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
