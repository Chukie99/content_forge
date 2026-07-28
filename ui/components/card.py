from PyQt6.QtWidgets import QFrame, QVBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ContentCard")
        self.setStyleSheet("""
            QFrame#ContentCard {
                background: #1C2128;
                border: 1px solid #2A3138;
                border-radius: 10px;
            }
        """)
        self._apply_shadow()

    def _apply_shadow(self):
        try:
            from PyQt6.QtWidgets import QGraphicsDropShadowEffect
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(24)
            shadow.setOffset(0, 4)
            shadow.setColor(QColor(0, 0, 0, 80))
            self.setGraphicsEffect(shadow)
        except ImportError:
            pass
