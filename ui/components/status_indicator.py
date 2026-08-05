from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, pyqtProperty


STATUS_CONFIG = {
    "empty": {
        "bg": "#2A313A",
        "text": "#8B95A1",
        "icon": "⋯",
        "label": "Belum ada data",
    },
    "in_progress": {
        "bg": "#F5A623",
        "text": "#14181C",
        "icon": "⟳",
        "label": "Sedang diproses...",
    },
    "completed": {
        "bg": "#4FBF8B",
        "text": "#14181C",
        "icon": "✓",
        "label": "Selesai",
    },
    "failed": {
        "bg": "#E74C3C",
        "text": "#FFFFFF",
        "icon": "✕",
        "label": "Gagal",
    },
    "partial": {
        "bg": "#F5A623",
        "text": "#14181C",
        "icon": "◐",
        "label": "Sebagian selesai",
    },
}


class StatusIndicator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._status = "empty"
        self._opacity = 1.0
        self._anim = None

        self.setFixedHeight(24)
        self.setMinimumWidth(80)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(8, 2, 10, 2)
        self._layout.setSpacing(4)

        self._icon_label = QLabel()
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setFixedWidth(14)

        self._text_label = QLabel()
        self._text_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

        self._layout.addWidget(self._icon_label)
        self._layout.addWidget(self._text_label)

        self._apply_style("empty")
        self._update_labels()

    def _apply_style(self, status: str):
        cfg = STATUS_CONFIG.get(status, STATUS_CONFIG["empty"])
        self.setStyleSheet(f"""
            StatusIndicator {{
                background: {cfg['bg']};
                border-radius: 10px;
            }}
        """)
        self._icon_label.setStyleSheet(f"""
            QLabel {{
                background: transparent;
                color: {cfg['text']};
                font-size: 11px;
                font-weight: bold;
                border: none;
            }}
        """)
        self._text_label.setStyleSheet(f"""
            QLabel {{
                background: transparent;
                color: {cfg['text']};
                font-size: 11px;
                font-weight: 500;
                border: none;
            }}
        """)

    def _update_labels(self):
        cfg = STATUS_CONFIG.get(self._status, STATUS_CONFIG["empty"])
        self._icon_label.setText(cfg["icon"])
        self._text_label.setText(cfg["label"])

    def _start_pulse(self):
        if self._anim is not None:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"pulse_opacity")
        self._anim.setDuration(800)
        self._anim.setStartValue(1.0)
        self._anim.setKeyValueAt(0.5, 0.5)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.setLoopCount(-1)
        self._anim.start()

    def _stop_pulse(self):
        if self._anim is not None:
            self._anim.stop()
            self._anim = None
        self._opacity = 1.0
        self.setWindowOpacity(1.0)

    def _get_pulse_opacity(self):
        return self._opacity

    def _set_pulse_opacity(self, val):
        self._opacity = val
        self.setWindowOpacity(val)

    pulse_opacity = pyqtProperty(float, _get_pulse_opacity, _set_pulse_opacity)

    def set_status(self, status: str, message: str = ""):
        if status not in STATUS_CONFIG:
            return
        self._status = status
        self._stop_pulse()
        self._apply_style(status)

        cfg = STATUS_CONFIG[status]
        if message:
            self._text_label.setText(message)
        else:
            self._text_label.setText(cfg["label"])

        if status == "in_progress":
            self._start_pulse()

    def set_partial(self, current: int, total: int):
        self._status = "partial"
        self._stop_pulse()
        self._apply_style("partial")
        self._icon_label.setText(STATUS_CONFIG["partial"]["icon"])
        self._text_label.setText(f"{current}/{total} selesai")

    def get_status(self) -> str:
        return self._status
