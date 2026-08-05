from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextEdit, QGroupBox, QFormLayout, QListWidget,
    QListWidgetItem, QMessageBox, QSplitter, QFrame, QWidget,
    QComboBox,
)
from PyQt6.QtCore import Qt

from core.script_templates import ScriptTemplateManager, ScriptTemplate


class TemplateDialog(QDialog):
    def __init__(self, manager: ScriptTemplateManager, parent=None):
        super().__init__(parent)
        self._manager = manager
        self._current_name = None
        self.setWindowTitle("Script Template Manager")
        self.setMinimumSize(660, 460)
        self._init_ui()
        self._load_list()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        left_layout.addWidget(QLabel("Templates"))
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
        form.setSpacing(8)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Template name")
        form.addRow("Name:", self.name_edit)

        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("Brief description")
        form.addRow("Description:", self.desc_edit)

        self.tone_combo = QComboBox()
        self.tone_combo.addItems(["neutral", "mysterious", "casual", "dramatic", "informative", "instructional", "inspirational", "humorous"])
        form.addRow("Tone:", self.tone_combo)

        self.duration_combo = QComboBox()
        self.duration_combo.addItems(["both", "short", "long"])
        form.addRow("Duration:", self.duration_combo)

        self.niche_combo = QComboBox()
        self.niche_combo.addItems(["general", "tech", "education", "entertainment", "news", "lifestyle"])
        form.addRow("Niche:", self.niche_combo)

        right_layout.addLayout(form)

        style_group = QGroupBox("Style Instructions")
        style_layout = QVBoxLayout(style_group)
        style_layout.setContentsMargins(8, 8, 8, 8)
        self.style_edit = QTextEdit()
        self.style_edit.setPlaceholderText("Instructions for the AI on how to write in this style...")
        self.style_edit.setMinimumHeight(80)
        style_layout.addWidget(self.style_edit)
        right_layout.addWidget(style_group)

        hook_group = QGroupBox("Hook Patterns (one per line)")
        hook_layout = QVBoxLayout(hook_group)
        hook_layout.setContentsMargins(8, 8, 8, 8)
        self.hook_edit = QTextEdit()
        self.hook_edit.setPlaceholderText("Example hook sentences...\nOne pattern per line")
        self.hook_edit.setMaximumHeight(60)
        hook_layout.addWidget(self.hook_edit)
        right_layout.addWidget(hook_group)

        cta_group = QGroupBox("CTA Patterns (one per line)")
        cta_layout = QVBoxLayout(cta_group)
        cta_layout.setContentsMargins(8, 8, 8, 8)
        self.cta_edit = QTextEdit()
        self.cta_edit.setPlaceholderText("Example CTA sentences...\nOne pattern per line")
        self.cta_edit.setMaximumHeight(60)
        cta_layout.addWidget(self.cta_edit)
        right_layout.addWidget(cta_group)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.save_btn = QPushButton("Save Template")
        self.save_btn.setProperty("class", "primary")
        self.save_btn.setFixedWidth(130)
        self.save_btn.setFixedHeight(28)
        self.save_btn.clicked.connect(self._save_template)
        save_row.addWidget(self.save_btn)
        right_layout.addLayout(save_row)

        splitter.addWidget(right)
        splitter.setSizes([200, 460])

        main_layout.addWidget(splitter, 1)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setProperty("class", "secondary")
        close_btn.setFixedWidth(80)
        close_btn.setFixedHeight(28)
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        main_layout.addLayout(close_row)

    def _load_list(self):
        self.template_list.clear()
        for t in self._manager.get_templates():
            label = f"{t.name}"
            if t.is_builtin:
                label += "  [built-in]"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, t.name)
            self.template_list.addItem(item)

    def _on_select(self, row):
        if row < 0:
            return
        item = self.template_list.item(row)
        name = item.data(Qt.ItemDataRole.UserRole)
        self._current_name = name
        t = self._manager.get_template(name)
        if not t:
            return
        self.name_edit.setText(t.name)
        self.name_edit.setEnabled(not t.is_builtin)
        self.desc_edit.setText(t.description)
        self.style_edit.setPlainText(t.style_instructions)
        self.hook_edit.setPlainText("\n".join(t.hook_patterns))
        self.cta_edit.setPlainText("\n".join(t.cta_patterns))
        self._set_combo_value(self.tone_combo, t.tone)
        self._set_combo_value(self.duration_combo, t.target_duration)
        self._set_combo_value(self.niche_combo, t.niche)

    def _set_combo_value(self, combo, value):
        for i in range(combo.count()):
            if combo.itemText(i) == value:
                combo.setCurrentIndex(i)
                return

    def _new_template(self):
        self._current_name = None
        self.name_edit.clear()
        self.name_edit.setEnabled(True)
        self.desc_edit.clear()
        self.style_edit.clear()
        self.hook_edit.clear()
        self.cta_edit.clear()
        self.tone_combo.setCurrentIndex(0)
        self.duration_combo.setCurrentIndex(0)
        self.niche_combo.setCurrentIndex(0)
        self.name_edit.setFocus()

    def _save_template(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Warning", "Template name is required.")
            return
        if self._current_name and self._current_name != name:
            QMessageBox.warning(self, "Warning", "Cannot rename templates. Create a new one and delete the old.")
            return

        hooks = [line.strip() for line in self.hook_edit.toPlainText().splitlines() if line.strip()]
        ctas = [line.strip() for line in self.cta_edit.toPlainText().splitlines() if line.strip()]

        template = ScriptTemplate(
            name=name,
            description=self.desc_edit.text().strip(),
            style_instructions=self.style_edit.toPlainText().strip(),
            hook_patterns=hooks,
            cta_patterns=ctas,
            tone=self.tone_combo.currentText(),
            target_duration=self.duration_combo.currentText(),
            niche=self.niche_combo.currentText(),
        )
        ok = self._manager.save_template(template)
        if ok:
            self._current_name = name
            self._load_list()
            QMessageBox.information(self, "Saved", f"Template '{name}' saved.")
        else:
            QMessageBox.critical(self, "Error", "Failed to save template.")

    def _delete_template(self):
        item = self.template_list.currentItem()
        if not item:
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        t = self._manager.get_template(name)
        if t and t.is_builtin:
            QMessageBox.warning(self, "Warning", "Cannot delete built-in templates.")
            return
        confirm = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete template '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            ok = self._manager.delete_template(name)
            if ok:
                self._load_list()
                self._new_template()
            else:
                QMessageBox.critical(self, "Error", "Failed to delete template.")
