from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal, QRect, QPoint
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QFontMetrics

STAGE_COLORS = {
    "hook": "#7C5CFC",
    "setup": "#5B8DEF",
    "build": "#4ADE80",
    "climax": "#F87171",
    "resolution": "#A78BFA",
    "cta": "#FBBF24",
    "transition": "#9CA3AF",
    "content": "#4ADE80",
}

STAGE_LABELS = {
    "hook": "HOOK",
    "setup": "SETUP",
    "build": "BUILD",
    "climax": "CLIMAX",
    "resolution": "RESOL",
    "cta": "CTA",
    "transition": "TRANS",
    "content": "CONTENT",
}


class TimelineBar(QWidget):
    segment_clicked = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._segments = []
        self._current_time = -1.0
        self._hover_index = -1

        self.setMinimumHeight(80)
        self.setMaximumHeight(100)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_timeline(self, timeline: list):
        self._segments = timeline or []
        self._current_time = -1.0
        self.update()

    def set_current_time(self, time_sec: float):
        self._current_time = time_sec
        self.update()

    def get_segment_at(self, x_pos: int) -> int:
        if not self._segments or self.width() <= 0:
            return -1
        total = self._get_total_duration()
        if total <= 0:
            return -1
        running_x = 0.0
        for i, seg in enumerate(self._segments):
            dur = seg.get("end_sec", 0) - seg.get("start_sec", 0)
            w = (dur / total) * self.width()
            if x_pos < running_x + w:
                return i
            running_x += w
        return len(self._segments) - 1

    def _get_total_duration(self) -> float:
        if not self._segments:
            return 0.0
        last = self._segments[-1]
        return max(last.get("end_sec", 0) - self._segments[0].get("start_sec", 0), 0.01)

    def _get_stage_color(self, stage: str) -> QColor:
        hex_color = STAGE_COLORS.get(stage.lower(), "#6B7280")
        return QColor(hex_color)

    def _get_stage_label(self, stage: str) -> str:
        return STAGE_LABELS.get(stage.lower(), stage.upper()[:8])

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        track_h = h - 20

        painter.fillRect(self.rect(), QColor("#1E1E1E"))

        if not self._segments:
            painter.setPen(QPen(QColor("#6B7280"), 1))
            font = QFont("Segoe UI", 10)
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No timeline data")
            return

        total = self._get_total_duration()
        start_sec = self._segments[0].get("start_sec", 0)
        x = 0.0

        for i, seg in enumerate(self._segments):
            s = seg.get("start_sec", 0)
            e = seg.get("end_sec", 0)
            dur = e - seg.get("start_sec", 0)
            seg_w = (dur / total) * w if total > 0 else 0
            stage = seg.get("stage", "")

            color = self._get_stage_color(stage)
            if i == self._hover_index:
                color = color.lighter(125)

            rect = QRect(int(x), 0, max(int(seg_w) - 1, 1), track_h)
            painter.fillRect(rect, color)

            painter.setPen(QPen(QColor("#FFFFFF"), 1))
            painter.drawRect(rect)

            if seg_w > 36:
                painter.setPen(QColor("#FFFFFF"))
                font = QFont("Segoe UI", 8, QFont.Weight.Bold)
                painter.setFont(font)
                label = self._get_stage_label(stage)
                fm = QFontMetrics(font)
                if fm.horizontalAdvance(label) <= seg_w - 8:
                    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

            x += seg_w

        painter.setPen(QPen(QColor("#4B5563"), 1))
        tick_font = QFont("Consolas", 7)
        painter.setFont(tick_font)
        step = 1 if total <= 15 else (2 if total <= 30 else 5)
        sec = 0
        while sec <= total:
            tx = int((sec / total) * w) if total > 0 else 0
            painter.drawLine(tx, track_h, tx, h)
            painter.drawText(tx - 8, h - 3, f"{int(sec)}s")
            sec += step

        if self._current_time >= 0:
            px = int((self._current_time / total) * w) if total > 0 else 0
            painter.setPen(QPen(QColor("#FF4444"), 2))
            painter.drawLine(px, 0, px, track_h)

            painter.setBrush(QColor("#FF4444"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon([
                QPoint(px - 5, 0),
                QPoint(px + 5, 0),
                QPoint(px, 9),
            ])

            painter.setPen(QColor("#FF4444"))
            time_font = QFont("Consolas", 8, QFont.Weight.Bold)
            painter.setFont(time_font)
            painter.drawText(px + 8, 12, f"{self._current_time:.1f}s")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            x = int(event.position().x())
            idx = self.get_segment_at(x)
            if idx >= 0:
                self.segment_clicked.emit(idx)
                total = self._get_total_duration()
                if total > 0:
                    self._current_time = (x / self.width()) * total
                    self.update()

    def mouseMoveEvent(self, event):
        x = int(event.position().x())
        idx = self.get_segment_at(x)
        if idx != self._hover_index:
            self._hover_index = idx
            self.update()

        if event.buttons() & Qt.MouseButton.LeftButton:
            total = self._get_total_duration()
            if total > 0:
                self._current_time = (x / self.width()) * total
                self.update()

    def leaveEvent(self, event):
        self._hover_index = -1
        self.update()
