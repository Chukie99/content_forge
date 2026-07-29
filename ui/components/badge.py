from PyQt6.QtWidgets import QLabel
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QColor, QPainter, QPainterPath, QLinearGradient


SCORE_STYLES = {
    "S+": {
        "bg": "#E8A33D",
        "text": "#14181C",
        "label": "S+",
    },
    "S": {
        "bg": "#E8A33D",
        "text": "#14181C",
        "label": "S",
        "opacity": 0.7,
    },
    "A": {
        "bg": "#6B7A8F",
        "text": "#E8EAED",
        "label": "A",
    },
    "B": {
        "bg": "#4A5561",
        "text": "#8B95A1",
        "label": "B",
    },
    "C": {
        "bg": "#5C3A3A",
        "text": "#E55A5A",
        "label": "C",
    },
}


class Badge(QLabel):
    def __init__(self, score: str = "C", parent=None):
        super().__init__(parent)
        self._score = score.upper().strip()
        if self._score not in SCORE_STYLES:
            self._score = "C"
        self._setup()

    def _setup(self):
        style = SCORE_STYLES[self._score]

        opacity = style.get("opacity", 1.0)
        if opacity < 1.0:
            bg_color = QColor(style["bg"])
            bg_color.setAlphaF(opacity)
            bg_str = f"rgba({bg_color.red()}, {bg_color.green()}, {bg_color.blue()}, {int(opacity * 255)})"
        else:
            bg_str = style["bg"]

        self.setText(style["label"])
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(QSize(36, 24))
        self.setStyleSheet(f"""
            QLabel {{
                background: {bg_str};
                color: {style['text']};
                border-radius: 12px;
                font-family: "JetBrains Mono", "Consolas", monospace;
                font-weight: 700;
                font-size: 11px;
                padding: 2px 8px;
            }}
        """)

    def set_score(self, score: str):
        self._score = score.upper().strip()
        if self._score not in SCORE_STYLES:
            self._score = "C"
        self._setup()
