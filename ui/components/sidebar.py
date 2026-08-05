from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QSizePolicy, QProgressBar
from PyQt6.QtCore import Qt, pyqtSignal
from ui.components.status_indicator import StatusIndicator
from ui.components.icons import Icons


WORKFLOW_STEPS = [
    {"index": 0, "label": "Topik", "number": "1"},
    {"index": 1, "label": "Naskah", "number": "2"},
    {"index": 2, "label": "Video", "number": "3"},
    {"index": 3, "label": "SEO", "number": "4"},
]

TOOLS = [
    {"name": "generate", "icon": Icons.BOLT, "label": "Generate"},
    {"name": "generate_all", "icon": Icons.ROCKET, "label": "Generate All"},
    {"name": "history", "icon": Icons.CLIPBOARD, "label": "History"},
    {"name": "analytics", "icon": Icons.PALETTE, "label": "Analytics"},
    {"name": "settings", "icon": Icons.SETTINGS, "label": "Settings"},
]

STYLE_SHEET = """
SidebarNav {
    background: #191D24;
    border-right: 1px solid #2A313A;
}

#section_header {
    color: #8B95A1;
    font-size: 10px;
    font-weight: bold;
    padding: 8px 12px 4px 12px;
    background: transparent;
}

#step_item {
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    padding: 0;
}

#step_item:hover {
    background: #232830;
}

#step_item_active {
    background: #2B313B;
    border-left: 3px solid #F5A623;
    border-radius: 0;
    padding: 0;
}

#step_item_active:hover {
    background: #2E3540;
}

#step_number {
    color: #8B95A1;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
    border: none;
}

#step_number_active {
    color: #F5A623;
    font-size: 11px;
    font-weight: 700;
    background: transparent;
    border: none;
}

#step_label {
    color: #E6EAF0;
    font-size: 12px;
    background: transparent;
    border: none;
}

#step_label_active {
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
    border: none;
}

#tool_item {
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    padding: 0;
}

#tool_item:hover {
    background: #232830;
}

#tool_icon {
    color: #8B95A1;
    font-size: 13px;
    background: transparent;
    border: none;
}

#tool_label {
    color: #C6CCD6;
    font-size: 12px;
    background: transparent;
    border: none;
}

#tool_item:hover #tool_label {
    color: #F2F5F8;
}

#logo_label {
    color: #F5A623;
    font-size: 13px;
    font-weight: bold;
    background: transparent;
    border: none;
}

#badge_label {
    color: #F5A623;
    font-size: 9px;
    font-weight: bold;
    background: transparent;
    border: none;
}

#progress_bar {
    background-color: #2E3540;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
    color: transparent;
}

#progress_bar::chunk {
    background-color: #F5A623;
    border-radius: 4px;
}
"""


class SidebarNav(QWidget):
    workflow_step_clicked = pyqtSignal(int)
    tool_clicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(180)
        self.setStyleSheet(STYLE_SHEET)

        self._active_step = 0
        self._step_items: list[QFrame] = []
        self._step_numbers: list[QLabel] = []
        self._step_labels: list[QLabel] = []
        self._indicators: list[StatusIndicator] = []

        self._tool_items: list[QFrame] = []

        self._build_ui()
        self.set_active_step(0)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_logo())

        sep1 = QFrame()
        sep1.setFixedHeight(1)
        sep1.setStyleSheet("background: #2A313A;")
        layout.addWidget(sep1)

        layout.addWidget(self._build_section_header("WORKFLOW"))
        layout.addSpacing(2)

        for step in WORKFLOW_STEPS:
            layout.addWidget(self._build_step_item(step))

        layout.addSpacing(8)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("progress_bar")
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        layout.addSpacing(8)

        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet("background: #2A313A;")
        layout.addWidget(sep2)

        layout.addWidget(self._build_section_header("TOOLS"))
        layout.addSpacing(2)

        for tool in TOOLS:
            layout.addWidget(self._build_tool_item(tool))

        layout.addStretch()

    def _build_logo(self):
        container = QWidget()
        container.setFixedHeight(48)
        v = QVBoxLayout(container)
        v.setContentsMargins(12, 10, 12, 6)
        v.setSpacing(0)

        title = QLabel("ContentForge")
        title.setObjectName("logo_label")
        v.addWidget(title)

        badge = QLabel("[Pro]")
        badge.setObjectName("badge_label")
        v.addWidget(badge)

        return container

    def _build_section_header(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("section_header")
        return label

    def _build_step_item(self, step: dict) -> QFrame:
        frame = QFrame()
        frame.setObjectName("step_item")
        frame.setCursor(Qt.CursorShape.PointingHandCursor)
        frame.setFixedHeight(36)
        frame.setProperty("step_index", step["index"])

        h = QHBoxLayout(frame)
        h.setContentsMargins(12, 0, 8, 0)
        h.setSpacing(8)

        num = QLabel(step["number"])
        num.setObjectName("step_number")
        num.setFixedWidth(14)
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h.addWidget(num)

        lbl = QLabel(step["label"])
        lbl.setObjectName("step_label")
        lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        h.addWidget(lbl)

        indicator = StatusIndicator()
        indicator.setFixedHeight(20)
        indicator.setMinimumWidth(60)
        indicator.set_status("empty")
        h.addWidget(indicator)

        frame.mousePressEvent = lambda e, idx=step["index"]: self._on_step_clicked(idx)

        self._step_items.append(frame)
        self._step_numbers.append(num)
        self._step_labels.append(lbl)
        self._indicators.append(indicator)

        return frame

    def _build_tool_item(self, tool: dict) -> QFrame:
        frame = QFrame()
        frame.setObjectName("tool_item")
        frame.setCursor(Qt.CursorShape.PointingHandCursor)
        frame.setFixedHeight(36)
        frame.setProperty("tool_name", tool["name"])

        h = QHBoxLayout(frame)
        h.setContentsMargins(12, 0, 12, 0)
        h.setSpacing(8)

        icon = QLabel(tool["icon"])
        icon.setObjectName("tool_icon")
        icon.setFixedWidth(18)
        h.addWidget(icon)

        lbl = QLabel(tool["label"])
        lbl.setObjectName("tool_label")
        h.addWidget(lbl)

        h.addStretch()

        frame.mousePressEvent = lambda e, name=tool["name"]: self._on_tool_clicked(name)

        self._tool_items.append(frame)

        return frame

    def _on_step_clicked(self, index: int):
        self.set_active_step(index)
        self.workflow_step_clicked.emit(index)

    def _on_tool_clicked(self, name: str):
        self.tool_clicked.emit(name)

    def set_step_status(self, step: int, status: str):
        if 0 <= step < len(self._indicators):
            self._indicators[step].set_status(status)
            self.update_progress_from_steps()

    def set_progress(self, percent: int):
        self.progress_bar.setValue(percent)

    def update_progress_from_steps(self):
        statuses = [self._indicators[i].get_status() for i in range(4)]
        completed = sum(1 for s in statuses if s == 'completed')
        self.set_progress(int(completed / 4 * 100))

    def set_active_step(self, step: int):
        if 0 <= step < len(self._step_items):
            self._active_step = step
            for i, (frame, num, lbl) in enumerate(
                zip(self._step_items, self._step_numbers, self._step_labels)
            ):
                if i == step:
                    frame.setObjectName("step_item_active")
                    num.setObjectName("step_number_active")
                    lbl.setObjectName("step_label_active")
                else:
                    frame.setObjectName("step_item")
                    num.setObjectName("step_number")
                    lbl.setObjectName("step_label")
                frame.style().unpolish(frame)
                frame.style().polish(frame)
                num.style().unpolish(num)
                num.style().polish(num)
                lbl.style().unpolish(lbl)
                lbl.style().polish(lbl)

    def get_active_step(self) -> int:
        return self._active_step
