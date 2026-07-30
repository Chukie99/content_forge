import json
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextEdit, QGroupBox, QFormLayout, QListWidget,
    QListWidgetItem, QMessageBox, QSplitter, QFrame, QWidget,
)
from PyQt6.QtCore import Qt, pyqtSignal


class NicheTemplateDialog(QDialog):
    template_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Niche Template Manager")
        self.setMinimumSize(660, 460)
        self._templates = []
        self._current_id = None
        self._init_ui()
        self._load_templates()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        left_layout.addWidget(QLabel("Niche Templates"))
        self.template_list = QListWidget()
        self.template_list.currentRowChanged.connect(self._on_select)
        left_layout.addWidget(self.template_list)

        list_btns = QHBoxLayout()
        list_btns.setSpacing(6)
        self.add_btn = QPushButton("+ New")
        self.add_btn.setProperty("class", "secondary")
        self.add_btn.setFixedHeight(24)
        self.add_btn.clicked.connect(self._new_template)
        list_btns.addWidget(self.add_btn)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setProperty("class", "secondary")
        self.delete_btn.setFixedHeight(24)
        self.delete_btn.clicked.connect(self._delete_template)
        list_btns.addWidget(self.delete_btn)
        list_btns.addStretch()
        left_layout.addLayout(list_btns)

        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)

        form = QFormLayout()
        form.setSpacing(6)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nama niche...")
        self.name_input.setFixedHeight(26)
        form.addRow("Nama:", self.name_input)

        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("Deskripsi niche...")
        self.desc_input.setMaximumHeight(52)
        form.addRow("Deskripsi:", self.desc_input)

        self.clusters_input = QTextEdit()
        self.clusters_input.setPlaceholderText("Satu kategori per baris:\nAnomali Manusia\nTradisi & Aturan Gila\n...")
        self.clusters_input.setMaximumHeight(88)
        form.addRow("Kategori/Clusters:", self.clusters_input)

        self.emotions_input = QTextEdit()
        self.emotions_input.setPlaceholderText("Satu emotion trigger per baris:\nKuriositas Ekstrem\nMind-Blowing\n...")
        self.emotions_input.setMaximumHeight(72)
        form.addRow("Emotion Triggers:", self.emotions_input)

        self.hook_input = QTextEdit()
        self.hook_input.setPlaceholderText("Contoh gaya hook...")
        self.hook_input.setMaximumHeight(52)
        form.addRow("Gaya Hook:", self.hook_input)

        right_layout.addLayout(form)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.save_btn = QPushButton("Save Template")
        self.save_btn.setProperty("class", "primary")
        self.save_btn.setFixedWidth(130)
        self.save_btn.setFixedHeight(26)
        self.save_btn.clicked.connect(self._save_template)
        save_row.addWidget(self.save_btn)
        right_layout.addLayout(save_row)
        right_layout.addStretch()

        splitter.addWidget(right)
        splitter.setSizes([230, 430])

        main_layout.addWidget(splitter, 1)

    def _load_templates(self):
        try:
            from core.db import get_niche_templates, seed_default_niche_template
            seed_default_niche_template()
            self._templates = get_niche_templates()
        except Exception as e:
            QMessageBox.critical(self, "Database Error", f"Gagal load template:\n{e}")
            self._templates = []
        self.template_list.clear()
        for t in self._templates:
            label = f"{'★ ' if t.get('is_default') else ''}{t['name']}"
            self.template_list.addItem(label)

    def _on_select(self, row):
        if row < 0 or row >= len(self._templates):
            return
        t = self._templates[row]
        self._current_id = t["id"]
        self.name_input.setText(t["name"])
        self.desc_input.setPlainText(t.get("description", ""))
        try:
            clusters = json.loads(t.get("clusters_json", "[]"))
        except (json.JSONDecodeError, TypeError):
            clusters = []
        self.clusters_input.setPlainText("\n".join(clusters))
        try:
            emotions = json.loads(t.get("emotion_triggers_json", "[]"))
        except (json.JSONDecodeError, TypeError):
            emotions = []
        self.emotions_input.setPlainText("\n".join(emotions))
        self.hook_input.setPlainText(t.get("hook_style", ""))

    def _new_template(self):
        self._current_id = None
        self.name_input.clear()
        self.desc_input.clear()
        self.clusters_input.clear()
        self.emotions_input.clear()
        self.hook_input.clear()
        self.name_input.setFocus()

    def _save_template(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Peringatan", "Nama template harus diisi.")
            return

        clusters = [l.strip() for l in self.clusters_input.toPlainText().split("\n") if l.strip()]
        emotions = [l.strip() for l in self.emotions_input.toPlainText().split("\n") if l.strip()]

        data = {
            "name": name,
            "clusters_json": json.dumps(clusters),
            "emotion_triggers_json": json.dumps(emotions),
            "description": self.desc_input.toPlainText().strip(),
            "hook_style": self.hook_input.toPlainText().strip(),
            "is_default": 0,
        }

        try:
            from core.db import save_niche_template, update_niche_template
            if self._current_id:
                update_niche_template(self._current_id, data)
            else:
                save_niche_template(data)
        except Exception as e:
            QMessageBox.critical(self, "Database Error", f"Gagal save template:\n{e}")
            return

        self._load_templates()
        self.template_changed.emit()
        QMessageBox.information(self, "Berhasil", f"Template '{name}' tersimpan.")

    def _delete_template(self):
        row = self.template_list.currentRow()
        if row < 0 or row >= len(self._templates):
            return
        t = self._templates[row]
        if t.get("is_default"):
            QMessageBox.warning(self, "Peringatan", "Template default tidak bisa dihapus.")
            return
        reply = QMessageBox.question(self, "Hapus", f"Hapus template '{t['name']}'?")
        if reply == QMessageBox.StandardButton.Yes:
            from core.db import delete_niche_template
            delete_niche_template(t["id"])
            self._load_templates()
            self.template_changed.emit()

    def get_selected_template(self) -> dict | None:
        row = self.template_list.currentRow()
        if 0 <= row < len(self._templates):
            return self._templates[row]
        return None
