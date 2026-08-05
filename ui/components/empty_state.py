from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from .fonts import font_sans, style_sans


class EmptyState(QWidget):
    action_clicked = pyqtSignal()

    def __init__(
        self,
        icon: str,
        title: str,
        message: str,
        action_text: str = "",
        parent=None,
    ):
        super().__init__(parent)

        self._layout = QVBoxLayout(self)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.setSpacing(4)

        self._icon_label = QLabel(icon)
        self._icon_label.setObjectName("emptyStateIcon")
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setStyleSheet("font-size: 48px; color: #30363D; background: transparent;")
        self._layout.addWidget(self._icon_label)

        self._layout.addSpacing(8)

        self._title_label = QLabel(title)
        self._title_label.setObjectName("emptyStateTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_label.setStyleSheet(
            style_sans(16, 700).replace("font-weight: normal;", "font-weight: bold;")
            + " color: #8B949E; background: transparent;"
        )
        self._layout.addWidget(self._title_label)

        self._layout.addSpacing(4)

        self._message_label = QLabel(message)
        self._message_label.setObjectName("emptyStateMessage")
        self._message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message_label.setWordWrap(True)
        self._message_label.setStyleSheet(
            style_sans(13, 400) + " color: #6C737D; background: transparent;"
        )
        self._layout.addWidget(self._message_label)

        self._action_button = None
        if action_text:
            self._add_action_button(action_text)

        self._layout.addStretch()

    def _add_action_button(self, text: str):
        self._action_button = QPushButton(text)
        self._action_button.setProperty("class", "primary")
        self._action_button.setStyleSheet(
            "QPushButton {"
            "  background: #F5A623;"
            "  color: #12181F;"
            "  border: none;"
            "  border-radius: 4px;"
            "  padding: 6px 20px;"
            "  font-weight: 600;"
            "  font-size: 13px;"
            "  min-height: 24px;"
            "  max-height: 32px;"
            "}"
            "QPushButton:hover { background: #FFB940; }"
            "QPushButton:pressed { background: #E09520; }"
        )
        self._action_button.clicked.connect(self.action_clicked.emit)
        self._layout.insertWidget(self._layout.count() - 1, self._action_button)
        self._layout.addSpacing(4)

    def set_icon(self, icon: str):
        self._icon_label.setText(icon)

    def set_title(self, title: str):
        self._title_label.setText(title)

    def set_message(self, message: str):
        self._message_label.setText(message)
