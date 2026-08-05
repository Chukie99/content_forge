"""Analytics dashboard tab for ContentForge."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QGroupBox, QTableWidget, QTableWidgetItem, QPushButton,
    QFileDialog, QMessageBox, QHeaderView,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from core.analytics import AnalyticsManager
from ui.components.icons import Icons


class SyncWorker(QThread):
    finished = pyqtSignal(dict)

    def __init__(self, realtime_analytics, analytics_manager):
        super().__init__()
        self.realtime = realtime_analytics
        self.analytics = analytics_manager

    def run(self):
        try:
            result = self.realtime.sync_all_videos(self.analytics)
            self.finished.emit({"success": True, **result})
        except Exception as e:
            self.finished.emit({"success": False, "error": str(e)})


class TabAnalytics(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.analytics = AnalyticsManager()
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        header = QLabel(f"{Icons.CHART} Analytics Dashboard")
        header.setObjectName("sectionTitle")
        layout.addWidget(header)

        self._create_summary_cards(layout)
        self._create_charts(layout)
        self._create_top_videos_table(layout)
        self._create_export_buttons(layout)

    def _create_summary_cards(self, parent_layout):
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(8)

        self.videos_card = self._create_card("Total Videos", "0")
        self.views_card = self._create_card("Total Views", "0")
        self.likes_card = self._create_card("Total Likes", "0")
        self.engagement_card = self._create_card("Avg Engagement", "0%")

        cards_layout.addWidget(self.videos_card)
        cards_layout.addWidget(self.views_card)
        cards_layout.addWidget(self.likes_card)
        cards_layout.addWidget(self.engagement_card)

        parent_layout.addLayout(cards_layout)

    def _create_card(self, title: str, value: str) -> QFrame:
        card = QFrame()
        card.setObjectName("summaryCard")
        card.setFrameShape(QFrame.Shape.StyledPanel)
        card.setMinimumHeight(80)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")
        layout.addWidget(title_label)

        value_label = QLabel(value)
        value_label.setObjectName("cardValue")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(value_label)

        return card

    def _create_charts(self, parent_layout):
        charts_group = QGroupBox("Performance Charts")
        charts_layout = QVBoxLayout(charts_group)

        self.trend_chart = QLabel(f"{Icons.CHART} Views Trend Chart (Coming Soon)")
        self.trend_chart.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.trend_chart.setMinimumHeight(150)
        self.trend_chart.setStyleSheet("background-color: #12181F; border-radius: 8px;")
        charts_layout.addWidget(self.trend_chart)

        parent_layout.addWidget(charts_group)

    def _create_top_videos_table(self, parent_layout):
        table_group = QGroupBox("Top Performing Videos")
        table_layout = QVBoxLayout(table_group)

        self.top_videos_table = QTableWidget()
        self.top_videos_table.setColumnCount(5)
        self.top_videos_table.setHorizontalHeaderLabels(
            ["Title", "Platform", "Views", "Likes", "Engagement"]
        )
        self.top_videos_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.top_videos_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.top_videos_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table_layout.addWidget(self.top_videos_table)

        parent_layout.addWidget(table_group)

    def _create_export_buttons(self, parent_layout):
        export_layout = QHBoxLayout()
        export_layout.setSpacing(8)

        self.export_json_btn = QPushButton(f"{Icons.FILE_TEXT} Export JSON")
        self.export_json_btn.clicked.connect(lambda: self._export("json"))

        self.export_csv_btn = QPushButton(f"{Icons.FILE_CSV} Export CSV")
        self.export_csv_btn.clicked.connect(lambda: self._export("csv"))

        self.export_text_btn = QPushButton(f"{Icons.FILE_TEXT} Export Text")
        self.export_text_btn.clicked.connect(lambda: self._export("text"))

        self.export_pdf_btn = QPushButton(f"{Icons.FILE_PDF} Export PDF")
        self.export_pdf_btn.clicked.connect(self._export_pdf)

        self.sync_btn = QPushButton(f"{Icons.REFRESH} Sync from YouTube")
        self.sync_btn.clicked.connect(self._sync_youtube)

        export_layout.addWidget(self.export_json_btn)
        export_layout.addWidget(self.export_csv_btn)
        export_layout.addWidget(self.export_text_btn)
        export_layout.addWidget(self.export_pdf_btn)
        export_layout.addWidget(self.sync_btn)
        export_layout.addStretch()

        parent_layout.addLayout(export_layout)

    def _load_data(self):
        dashboard = self.analytics.get_dashboard_data()

        self.videos_card.findChild(QLabel, "cardValue").setText(
            str(dashboard.get("total_videos", 0))
        )
        self.views_card.findChild(QLabel, "cardValue").setText(
            f"{dashboard.get('total_views', 0):,}"
        )
        self.likes_card.findChild(QLabel, "cardValue").setText(
            f"{dashboard.get('total_likes', 0):,}"
        )
        self.engagement_card.findChild(QLabel, "cardValue").setText(
            f"{dashboard.get('avg_engagement_rate', 0):.1f}%"
        )

        top_videos = self.analytics.get_top_performing(metric="views", limit=10)
        self.top_videos_table.setRowCount(len(top_videos))
        for i, video in enumerate(top_videos):
            self.top_videos_table.setItem(i, 0, QTableWidgetItem(video.get("title", "")))
            self.top_videos_table.setItem(i, 1, QTableWidgetItem(video.get("platform", "")))
            self.top_videos_table.setItem(i, 2, QTableWidgetItem(str(video.get("views") or 0)))
            self.top_videos_table.setItem(i, 3, QTableWidgetItem(str(video.get("likes") or 0)))
            self.top_videos_table.setItem(i, 4, QTableWidgetItem(
                f"{video.get('engagement_rate', 0):.1f}%"
            ))

    def _export(self, format: str):
        report = self.analytics.export_report(format)

        file_filter = {
            "json": "JSON Files (*.json)",
            "csv": "CSV Files (*.csv)",
            "text": "Text Files (*.txt)",
        }

        path, _ = QFileDialog.getSaveFileName(
            self, "Export Analytics Report", f"analytics_report.{format}", file_filter[format]
        )

        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(report)
            QMessageBox.information(self, "Export Berhasil", f"Report disimpan ke:\n{path}")

    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export PDF Report", "analytics_report.pdf", "PDF Files (*.pdf)"
        )
        if path:
            success = self.analytics.export_pdf(path)
            if success:
                QMessageBox.information(self, "Export Berhasil", f"PDF report disimpan ke:\n{path}")
            else:
                QMessageBox.critical(self, "Error", "Gagal export PDF. Pastikan reportlab terinstall.")

    def _sync_youtube(self):
        from core.realtime_analytics import RealtimeAnalyticsManager

        realtime = RealtimeAnalyticsManager()
        if not realtime.authenticate():
            QMessageBox.warning(self, "Error", "YouTube authentication failed!")
            return

        self.sync_btn.setEnabled(False)
        self.sync_btn.setText("\u23F3 Syncing...")

        self._sync_worker = SyncWorker(realtime, self.analytics)
        self._sync_worker.finished.connect(self._on_sync_done)
        self._sync_worker.start()

    def _on_sync_done(self, result):
        self.sync_btn.setEnabled(True)
        self.sync_btn.setText(f"{Icons.REFRESH} Sync from YouTube")
        if result.get("success"):
            self._load_data()
            QMessageBox.information(
                self, "Sync Berhasil",
                f"Synced: {result.get('synced', 0)} videos\n"
                f"Errors: {result.get('errors', 0)}"
            )
        else:
            QMessageBox.critical(self, "Error", f"Sync gagal: {result.get('error', 'Unknown')}")

    def refresh(self):
        self._load_data()
