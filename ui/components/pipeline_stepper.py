from PyQt6.QtWidgets import QWidget, QHBoxLayout, QPushButton
from PyQt6.QtCore import Qt, pyqtSignal


STEPS = ["Riset Topik", "Naskah", "Video", "SEO"]
NODE_SIZE = 28


class StepButton(QPushButton):
    clicked_step = pyqtSignal(int)

    def __init__(self, index: int, label: str, parent=None):
        super().__init__(parent)
        self._index = index
        self._label = label
        self._state = "inactive"
        self.setFixedSize(NODE_SIZE + 44, NODE_SIZE + 44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            StepButton {
                background: transparent;
                border: none;
                border-radius: 14px;
                font-size: 11px;
                font-weight: 600;
                padding: 0;
            }
            StepButton:hover {
                background: rgba(232, 163, 61, 0.08);
            }
        """)
        self.clicked.connect(self._emit_click)

    def _emit_click(self):
        self.clicked_step.emit(self._index)

    def set_state(self, state: str):
        self._state = state
        self.update()

    def paintEvent(self, event):
        from PyQt6.QtGui import QColor, QPainter, QPen, QRadialGradient

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        cx = w // 2
        cy = 16 + NODE_SIZE // 2

        node_x = cx - NODE_SIZE // 2
        node_y = cy - NODE_SIZE // 2

        is_completed = self._state == "completed"
        is_active = self._state == "active"

        if is_active:
            gradient = QRadialGradient(cx, cy, 14)
            gradient.setColorAt(0, QColor(232, 163, 61, 80))
            gradient.setColorAt(1, QColor(232, 163, 61, 0))
            painter.setBrush(gradient)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(cx - 14, cy - 14, 28, 28)

        if is_completed:
            painter.setBrush(QColor("#4FBF8B"))
            painter.setPen(QPen(QColor("#4FBF8B"), 1))
        elif is_active:
            painter.setBrush(QColor("#E8A33D"))
            painter.setPen(QPen(QColor("#E8A33D"), 1))
        else:
            painter.setBrush(QColor("#2A3138"))
            painter.setPen(QPen(QColor("#3D4650"), 1))

        painter.drawEllipse(node_x, node_y, NODE_SIZE, NODE_SIZE)

        if is_completed:
            painter.setPen(QColor("#14181C"))
            painter.setFont(self.font())
            painter.drawText(
                node_x, node_y, NODE_SIZE, NODE_SIZE,
                Qt.AlignmentFlag.AlignCenter, "✓"
            )
        elif is_active:
            painter.setPen(QColor("#14181C"))
            painter.setFont(self.font())
            painter.drawText(
                node_x, node_y, NODE_SIZE, NODE_SIZE,
                Qt.AlignmentFlag.AlignCenter, str(self._index + 1)
            )
        else:
            painter.setPen(QColor("#5A6370"))
            painter.setFont(self.font())
            painter.drawText(
                node_x, node_y, NODE_SIZE, NODE_SIZE,
                Qt.AlignmentFlag.AlignCenter, str(self._index + 1)
            )

        label_color = "#E8EAED" if is_active else ("#8B95A1" if not is_completed else "#4FBF8B")
        painter.setPen(QColor(label_color))
        painter.drawText(
            0, cy + NODE_SIZE // 2 + 4, w, 24,
            Qt.AlignmentFlag.AlignCenter, self._label
        )

        painter.end()


class PipelineStepper(QWidget):
    step_clicked = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = 0
        self._completed = set()
        self._buttons = []
        self.setMinimumWidth(400)
        self.setMinimumHeight(75)
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(0)

        for i, label in enumerate(STEPS):
            btn = StepButton(i, label)
            btn.clicked_step.connect(self._on_step_clicked)
            layout.addWidget(btn)
            self._buttons.append(btn)

        self._update_states()

    def _on_step_clicked(self, index: int):
        self.step_clicked.emit(index)

    def set_active(self, index: int):
        if 0 <= index < len(STEPS):
            if self._active < index:
                for i in range(self._active, index):
                    self._completed.add(i)
            self._active = index
            self._update_states()

    def set_completed_up_to(self, index: int):
        for i in range(index + 1):
            self._completed.add(i)
        self._update_states()

    def _update_states(self):
        for i, btn in enumerate(self._buttons):
            if i in self._completed:
                btn.set_state("completed")
            elif i == self._active:
                btn.set_state("active")
            else:
                btn.set_state("inactive")
