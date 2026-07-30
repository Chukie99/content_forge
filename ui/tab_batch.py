import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QSpinBox, QGroupBox, QProgressBar, QMessageBox, QFrame,
    QCheckBox, QScrollArea,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from core.topic_engine import generate_topics
from core.script_engine import generate_script
from core.db import mark_topic_used, save_topic, save_script, get_script_versions
from ui.components.badge import Badge
from ui.components.spinner import Spinner


class BatchGenerateWorker(QThread):
    topic_done = pyqtSignal(int, dict)
    script_done = pyqtSignal(int, dict)
    item_error = pyqtSignal(int, str)
    finished = pyqtSignal()

    def __init__(self, tasks, mode, language, categories, audience, count, style, video_mode="shorts"):
        super().__init__()
        self.tasks = tasks
        self.mode = mode
        self.language = language
        self.categories = categories
        self.audience = audience
        self.count = count
        self.style = style
        self.video_mode = video_mode
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        for idx, task in enumerate(self.tasks):
            if self._stop:
                break

            if task["type"] == "topic":
                try:
                    topics, provider, error = generate_topics(
                        self.mode, self.language, self.categories,
                        self.audience, 1,
                    )
                    if error and not topics:
                        self.item_error.emit(idx, error)
                        continue
                    if topics:
                        self.topic_done.emit(idx, topics[0])
                except Exception as e:
                    self.item_error.emit(idx, str(e))

            elif task["type"] == "script":
                topic = task.get("topic", {})
                if not topic or not topic.get("title"):
                    self.item_error.emit(idx, "Topic data tidak tersedia")
                    continue
                try:
                    script_text, provider, error = generate_script(
                        topic.get("title", ""),
                        topic.get("summary", ""),
                        topic.get("reason", ""),
                        self.style,
                        video_mode=self.video_mode,
                    )
                    if error and not script_text:
                        self.item_error.emit(idx, error)
                        continue
                    if script_text:
                        tid = topic.get("id")
                        if tid:
                            versions = get_script_versions(tid)
                            next_version = (versions[0]["version"] + 1) if versions else 1
                            save_script({
                                "topic_id": tid,
                                "style": self.style,
                                "content": script_text,
                                "char_count": len(script_text),
                                "version": next_version,
                            })
                        self.script_done.emit(idx, {"script": script_text, "topic": topic})
                except Exception as e:
                    self.item_error.emit(idx, str(e))

        self.finished.emit()


class BatchRow:
    def __init__(self, index, item_type, data=None):
        self.index = index
        self.item_type = item_type
        self.data = data or {}
        self.status = "pending"
        self.result = None
        self.error = None


class TabBatch(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._rows = []
        self._init_ui()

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

        grp_params = QGroupBox("Batch Generation Parameters")
        pg = QVBoxLayout(grp_params)
        pg.setSpacing(6)
        pg.setContentsMargins(14, 12, 14, 12)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        r1.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Trending", "Evergreen"])
        self.mode_combo.setFixedHeight(26)
        r1.addWidget(self.mode_combo)
        r1.addWidget(QLabel("Jumlah Topik:"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 20)
        self.count_spin.setValue(5)
        self.count_spin.setFixedHeight(26)
        r1.addWidget(self.count_spin)
        r1.addWidget(QLabel("Gaya Script:"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["Misteri", "Bersahabat", "Dramatis", "Edukatif"])
        self.style_combo.setFixedHeight(26)
        r1.addWidget(self.style_combo)
        r1.addStretch()
        pg.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(QLabel("Kategori:"))
        self.cat_combo = QComboBox()
        self.cat_combo.setEditable(True)
        self.cat_combo.setMinimumWidth(200)
        self.cat_combo.setFixedHeight(26)
        r2.addWidget(self.cat_combo, 1)
        r2.addWidget(QLabel("Target:"))
        self.audience_combo = QComboBox()
        self.audience_combo.addItems([
            "Semua Umur", "Remaja (13-18)", "Dewasa Muda (19-30)", "Dewasa (31-45)",
        ])
        self.audience_combo.setFixedHeight(26)
        r2.addWidget(self.audience_combo)
        r2.addStretch()
        pg.addLayout(r2)

        self.auto_script_cb = QCheckBox("Auto-generate script untuk setiap topik")
        self.auto_script_cb.setChecked(True)
        pg.addWidget(self.auto_script_cb)

        main.addWidget(grp_params)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        self._spinner = Spinner(12, "#F5A623")
        self._spinner.hide()
        btn_row.addWidget(self._spinner)
        self.start_btn = QPushButton("Start Batch Generation")
        self.start_btn.setProperty("class", "primary")
        self.start_btn.setFixedWidth(200)
        self.start_btn.setFixedHeight(28)
        self.start_btn.clicked.connect(self._start_batch)
        btn_row.addWidget(self.start_btn)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setProperty("class", "secondary")
        self.stop_btn.setFixedWidth(68)
        self.stop_btn.setFixedHeight(28)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_batch)
        btn_row.addWidget(self.stop_btn)
        main.addLayout(btn_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedHeight(3)
        main.addWidget(self.progress)

        self.status_label = QLabel("Siap")
        main.addWidget(self.status_label)

        grp_table = QGroupBox("Batch Results")
        tg = QVBoxLayout(grp_table)
        tg.setSpacing(6)
        tg.setContentsMargins(14, 12, 14, 12)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["#", "Tipe", "Judul/Topik", "Status", "Aksi"])
        self.table.setMinimumHeight(180)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        tg.addWidget(self.table)

        main.addWidget(grp_table, 1)

        main_scroll.setWidget(content)
        outer.addWidget(main_scroll, 1)

    def _load_categories(self):
        from ui.tab_topic import TabTopic
        cats = TabTopic.DEFAULT_CATEGORIES
        self.cat_combo.clear()
        for c in cats:
            self.cat_combo.addItem(c)

    def showEvent(self, event):
        super().showEvent(event)
        self._load_categories()

    def _start_batch(self):
        count = self.count_spin.value()
        style = self.style_combo.currentText()

        tasks = []
        for i in range(count):
            tasks.append({"type": "topic", "data": {"index": i}})
            if self.auto_script_cb.isChecked():
                tasks.append({"type": "script", "data": {"topic_index": i}})

        self._rows = []
        self.table.setRowCount(0)

        for i, task in enumerate(tasks):
            row = BatchRow(i, task["type"])
            self._rows.append(row)

        self._fill_table()

        self.start_btn.setEnabled(False)
        self.start_btn.setText("Generating...")
        self.stop_btn.setEnabled(True)
        self._spinner.show()
        self.progress.setValue(0)
        self.status_label.setText("Generating batch...")

        cats = [self.cat_combo.currentText()]
        lang = "id"
        audience = self.audience_combo.currentText()

        self._worker = BatchGenerateWorker(
            tasks, self.mode_combo.currentText(), lang,
            cats, audience, count, style, "shorts",
        )
        self._worker.topic_done.connect(self._on_topic_done)
        self._worker.script_done.connect(self._on_script_done)
        self._worker.item_error.connect(self._on_item_error)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _stop_batch(self):
        if self._worker:
            self._worker.stop()

    def _on_topic_done(self, idx, topic):
        if idx < len(self._rows):
            self._rows[idx].status = "done"
            self._rows[idx].result = topic
        self._update_progress()
        self._fill_table()

    def _on_script_done(self, idx, data):
        if idx < len(self._rows):
            self._rows[idx].status = "done"
            self._rows[idx].result = data
        self._update_progress()
        self._fill_table()

    def _on_item_error(self, idx, error):
        if idx < len(self._rows):
            self._rows[idx].status = "error"
            self._rows[idx].error = error
        self._update_progress()
        self._fill_table()

    def _on_finished(self):
        self.start_btn.setEnabled(True)
        self.start_btn.setText("Start Batch Generation")
        self.stop_btn.setEnabled(False)
        self._spinner.stop()
        self.progress.setValue(100)
        done = sum(1 for r in self._rows if r.status == "done")
        errors = sum(1 for r in self._rows if r.status == "error")
        self.status_label.setText(f"Selesai: {done} berhasil, {errors} error")

    def _update_progress(self):
        total = len(self._rows)
        if total == 0:
            return
        done = sum(1 for r in self._rows if r.status in ("done", "error"))
        self.progress.setValue(int(done * 100 / total))

    def _fill_table(self):
        self.table.setRowCount(len(self._rows))
        for i, row in enumerate(self._rows):
            self.table.setItem(i, 0, QTableWidgetItem(str(i + 1)))

            type_label = "Topik" if row.item_type == "topic" else "Script"
            self.table.setItem(i, 1, QTableWidgetItem(type_label))

            title = ""
            if row.result:
                if row.item_type == "topic":
                    title = row.result.get("title", "")
                elif row.item_type == "script":
                    topic = row.result.get("topic", {})
                    title = topic.get("title", "")
            self.table.setItem(i, 2, QTableWidgetItem(title[:60]))

            status_lbl = QLabel()
            if row.status == "pending":
                status_lbl.setText("⏳ Pending")
                status_lbl.setStyleSheet("color: #8B95A1; font-size: 10px; background: transparent;")
            elif row.status == "done":
                status_lbl.setText("✓ Done")
                status_lbl.setStyleSheet("color: #4FBF8B; font-size: 10px; background: transparent;")
            elif row.status == "error":
                status_lbl.setText(f"✗ Error")
                status_lbl.setStyleSheet("color: #E55A5A; font-size: 10px; background: transparent;")
            elif row.status == "processing":
                status_lbl.setText("⏳ Processing")
                status_lbl.setStyleSheet("color: #F5A623; font-size: 10px; background: transparent;")
            self.table.setCellWidget(i, 3, status_lbl)

            use_btn = QPushButton("Gunakan")
            use_btn.setProperty("class", "secondary")
            use_btn.setFixedWidth(68)
            use_btn.setFixedHeight(24)
            if row.status == "done" and row.item_type == "topic" and row.result:
                use_btn.setEnabled(True)
                use_btn.clicked.connect(lambda _, r=row: self._use_topic(r))
            else:
                use_btn.setEnabled(False)
            self.table.setCellWidget(i, 4, use_btn)

    def _use_topic(self, row):
        if not row.result:
            return
        topic = row.result
        tid = topic.get("id")
        if tid:
            mark_topic_used(tid)
        w = self.parent()
        while w:
            if hasattr(w, "tab_topic"):
                w.tab_topic.topic_selected.emit(topic)
                w._switch_tab(0)
                break
            w = w.parent()
