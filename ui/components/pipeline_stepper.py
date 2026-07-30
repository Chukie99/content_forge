from PyQt6.QtWidgets import QWidget, QHBoxLayout, QPushButton
from PyQt6.QtCore import Qt, pyqtSignal, QRect
from PyQt6.QtGui import QColor, QPainter, QPen, QRadialGradient, QFont


STEPS = ["Riset", "Naskah & VO", "Footage", "SEO & Export"]
NODE_SIZE = 20
NODE_SPACING = 120


class StepButton(QPushButton):
    clicked_step = pyqtSignal(int)

    def __init__(self, index: int, label: str, parent=None):
        super().__init__(parent)
        self._index = index
        self._label = label
        self._state = "inactive"
        self.setFixedSize(NODE_SPACING, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            StepButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0;
            }
            StepButton:hover {
                background: rgba(245, 166, 35, 0.06);
            }
        """)
        self.clicked.connect(self._emit_click)

    def _emit_click(self):
        self.clicked_step.emit(self._index)

    def set_state(self, state: str):
        self._state = state
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        cx = w // 2
        cy = 14

        is_completed = self._state == "completed"
        is_active = self._state == "active"

        # Glow for active
        if is_active:
            gradient = QRadialGradient(cx, cy, 12)
            gradient.setColorAt(0, QColor(245, 166, 35, 50))
            gradient.setColorAt(1, QColor(245, 166, 35, 0))
            painter.setBrush(gradient)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(cx - 12, cy - 12, 24, 24)

        # Circle fill
        if is_completed:
            painter.setBrush(QColor("#4FBF8B"))
            painter.setPen(QPen(QColor("#4FBF8B"), 1))
        elif is_active:
            painter.setBrush(QColor("#F5A623"))
            painter.setPen(QPen(QColor("#F5A623"), 1))
        else:
            painter.setBrush(QColor("#2D2D30"))
            painter.setPen(QPen(QColor("#3D4E60"), 1))

        node_x = cx - NODE_SIZE // 2
        node_y = cy - NODE_SIZE // 2
        painter.drawEllipse(node_x, node_y, NODE_SIZE, NODE_SIZE)

        # Number / checkmark
        font = QFont("Inter", 9, QFont.Weight.Bold)
        painter.setFont(font)
        if is_completed:
            painter.setPen(QColor("#14181C"))
            painter.drawText(node_x, node_y, NODE_SIZE, NODE_SIZE,
                             Qt.AlignmentFlag.AlignCenter, "✓")
        elif is_active:
            painter.setPen(QColor("#14181C"))
            painter.drawText(node_x, node_y, NODE_SIZE, NODE_SIZE,
                             Qt.AlignmentFlag.AlignCenter, str(self._index + 1))
        else:
            painter.setPen(QColor("#5A6370"))
            painter.drawText(node_x, node_y, NODE_SIZE, NODE_SIZE,
                             Qt.AlignmentFlag.AlignCenter, str(self._index + 1))

        # Step label below
        label_font = QFont("Inter", 9)
        painter.setFont(label_font)
        if is_active:
            painter.setPen(QColor("#E8EAED"))
        elif is_completed:
            painter.setPen(QColor("#4FBF8B"))
        else:
            painter.setPen(QColor("#6B7A8F"))

        painter.drawText(0, cy + NODE_SIZE // 2 + 6, w, 18,
                         Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                         self._label)

        painter.end()


class PipelineStepper(QWidget):
    step_clicked = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = 0
        self._completed = set()
        self._buttons = []
        self.setMinimumWidth(480)
        self.setFixedHeight(48)
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 2, 24, 2)
        layout.setSpacing(0)

        for i, label in enumerate(STEPS):
            btn = StepButton(i, label)
            btn.clicked_step.connect(self._on_step_clicked)
            layout.addWidget(btn)
            self._buttons.append(btn)

        self._update_states()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw connector lines between nodes
        for i in range(len(self._buttons) - 1):
            btn_a = self._buttons[i]
            btn_b = self._buttons[i + 1]

            # Calculate node center positions in this widget's coordinates
            ax = btn_a.x() + btn_a.width() // 2
            ay = btn_a.y() + 14
            bx = btn_b.x() + btn_b.width() // 2

            line_y = ay
            line_start_x = ax + NODE_SIZE // 2 + 4
            line_end_x = bx - NODE_SIZE // 2 - 4

            if line_start_x >= line_end_x:
                continue

            if i < self._active or (i in self._completed):
                painter.setPen(QPen(QColor("#4FBF8B"), 2))
            elif i == self._active:
                painter.setPen(QPen(QColor("#F5A623"), 2))
            else:
                painter.setPen(QPen(QColor("#3D4E60"), 1))

            painter.drawLine(line_start_x, line_y, line_end_x, line_y)

        painter.end()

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
        self.update()
