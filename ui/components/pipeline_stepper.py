from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QRadialGradient


STEPS = ["Riset Topik", "Naskah", "Video", "SEO"]
NODE_SIZE = 28
LINE_HEIGHT = 2
GLOW_RADIUS = 14


class PipelineStepper(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = 0
        self._completed = set()
        self.setMinimumWidth(400)

    def set_active(self, index: int):
        if 0 <= index < len(STEPS):
            if self._active < index:
                for i in range(self._active, index):
                    self._completed.add(i)
            self._active = index
            self.update()

    def set_completed_up_to(self, index: int):
        for i in range(index + 1):
            self._completed.add(i)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        count = len(STEPS)
        spacing = (w - 40) // (count - 1) if count > 1 else 0
        start_x = 20
        cy = h // 2

        for i in range(count):
            x = start_x + i * spacing

            if i < count - 1:
                next_x = start_x + (i + 1) * spacing

                if i in self._completed:
                    pen = QPen(QColor("#4FBF8B"), LINE_HEIGHT)
                elif i == self._active:
                    pen = QPen(QColor("#E8A33D"), LINE_HEIGHT)
                else:
                    pen = QPen(QColor("#2A3138"), LINE_HEIGHT)

                painter.setPen(pen)
                painter.drawLine(x + NODE_SIZE // 2, cy, next_x - NODE_SIZE // 2, cy)

            is_completed = i in self._completed
            is_active = i == self._active

            if is_active:
                gradient = QRadialGradient(x + NODE_SIZE // 2, cy, GLOW_RADIUS)
                gradient.setColorAt(0, QColor(232, 163, 61, 80))
                gradient.setColorAt(1, QColor(232, 163, 61, 0))
                painter.setBrush(gradient)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(
                    x + NODE_SIZE // 2 - GLOW_RADIUS,
                    cy - GLOW_RADIUS,
                    GLOW_RADIUS * 2,
                    GLOW_RADIUS * 2,
                )

            if is_completed:
                painter.setBrush(QColor("#4FBF8B"))
                painter.setPen(QPen(QColor("#4FBF8B"), 1))
            elif is_active:
                painter.setBrush(QColor("#E8A33D"))
                painter.setPen(QPen(QColor("#E8A33D"), 1))
            else:
                painter.setBrush(QColor("#2A3138"))
                painter.setPen(QPen(QColor("#3D4650"), 1))

            painter.drawEllipse(x, cy - NODE_SIZE // 2, NODE_SIZE, NODE_SIZE)

            if is_completed:
                painter.setPen(QColor("#14181C"))
                painter.setFont(self.font())
                text_rect = painter.boundingRect(
                    0, 0, NODE_SIZE, NODE_SIZE,
                    Qt.AlignmentFlag.AlignCenter, "✓"
                )
                painter.drawText(
                    x, cy - NODE_SIZE // 2, NODE_SIZE, NODE_SIZE,
                    Qt.AlignmentFlag.AlignCenter, "✓"
                )
            elif is_active:
                painter.setPen(QColor("#14181C"))
                painter.setFont(self.font())
                painter.drawText(
                    x, cy - NODE_SIZE // 2, NODE_SIZE, NODE_SIZE,
                    Qt.AlignmentFlag.AlignCenter, str(i + 1)
                )
            else:
                painter.setPen(QColor("#5A6370"))
                painter.setFont(self.font())
                painter.drawText(
                    x, cy - NODE_SIZE // 2, NODE_SIZE, NODE_SIZE,
                    Qt.AlignmentFlag.AlignCenter, str(i + 1)
                )

            label_color = "#E8EAED" if is_active else ("#8B95A1" if not is_completed else "#4FBF8B")
            painter.setPen(QColor(label_color))
            painter.drawText(
                x - 20, cy + NODE_SIZE // 2 + 16, 70, 20,
                Qt.AlignmentFlag.AlignCenter, STEPS[i]
            )

        painter.end()
