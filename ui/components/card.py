from PyQt6.QtWidgets import QFrame, QVBoxLayout
from PyQt6.QtCore import Qt


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ContentCard")
        self.setStyleSheet("""
            QFrame#ContentCard {
                background: #1A2330;
                border: 1px solid #2D2D30;
                border-radius: 4px;
            }
        """)
