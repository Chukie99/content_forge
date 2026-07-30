from PyQt6.QtCore import Qt, QTimer, QRect, QRectF
from PyQt6.QtGui import QColor, QPainter, QPen, QConicalGradient
from PyQt6.QtWidgets import QWidget


class Spinner(QWidget):
    def __init__(self, size: int = 16, color: str = "#F5A623", parent=None):
        super().__init__(parent)
        self._size = size
        self._color = QColor(color)
        self._angle = 0
        self.setFixedSize(size, size)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._rotate)
        self._timer.start(30)

    def _rotate(self):
        self._angle = (self._angle + 10) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(self._color, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)

        rect = QRectF(2, 2, self._size - 4, self._size - 4)
        start_angle = self._angle * 16
        span_angle = 90 * 16

        painter.drawArc(rect, start_angle, span_angle)
        painter.end()

    def stop(self):
        self._timer.stop()
        self.hide()

    def start(self):
        self.show()
        self._timer.start(30)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        self._timer.start(30)
        super().showEvent(event)
