# ContentForge UI Redesign — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign ContentForge UI from tab-based layout to Studio Dashboard with sidebar navigation, visual progress indicator, and workflow efficiency features.

**Architecture:** Replace QStackedWidget + header tabs with SidebarNav (left) + ContentArea (right). Add StatusIndicator component for workflow progress. Update theme.css for new sidebar styling.

**Tech Stack:** Python 3.10+, PyQt6, QSS (Qt Style Sheets)

## Global Constraints

- Python 3.10+
- PyQt6 >= 6.5.0
- Min window size: 960x640
- Dark mode default, light mode optional
- All existing tests must pass
- Follow existing code patterns in `ui/components/`

---

## File Structure

| File | Action | Responsibility |
|------|--------|----------------|
| `ui/components/sidebar.py` | CREATE | SidebarNav widget (workflow + tools navigation) |
| `ui/components/status_indicator.py` | CREATE | StatusIndicator circle widget |
| `main.py` | MODIFY | Replace header tabs with sidebar layout |
| `style/theme.qss` | MODIFY | Add sidebar styling, update global tokens |
| `ui/tab_topic.py` | MODIFY | 2-column layout (params left, results right) |
| `ui/tab_script.py` | MODIFY | Stacked sections layout |
| `ui/tab_video.py` | MODIFY | 2-column layout (timeline left, grid right) |
| `ui/tab_seo.py` | MODIFY | Add "Copy All for YouTube" button |
| `ui/components/pipeline_stepper.py` | REMOVE | Replaced by sidebar |
| `tests/test_sidebar.py` | CREATE | Tests for SidebarNav |
| `tests/test_status_indicator.py` | CREATE | Tests for StatusIndicator |

---

### Task 1: StatusIndicator Component

**Files:**
- Create: `ui/components/status_indicator.py`
- Test: `tests/test_status_indicator.py`

**Interfaces:**
- Produces: `StatusIndicator(state: str, text: str)` — state is "pending", "active", "done", or "generating"

- [ ] **Step 1: Write the failing test**

```python
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication
import pytest

app = QApplication.instance() or QApplication(sys.argv)

from ui.components.status_indicator import StatusIndicator

class TestStatusIndicator:
    def test_pending_state(self):
        w = StatusIndicator("pending", "1. Riset")
        assert w._state == "pending"
        assert w._label.text() == "1. Riset"

    def test_active_state(self):
        w = StatusIndicator("active", "2. Naskah")
        assert w._state == "active"

    def test_done_state(self):
        w = StatusIndicator("done", "✓ Riset")
        assert w._state == "done"

    def test_set_state(self):
        w = StatusIndicator("pending", "Test")
        w.set_state("done", "✓ Done")
        assert w._state == "done"
        assert w._label.text() == "✓ Done"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_status_indicator.py -v`
Expected: FAIL with "ModuleNotFoundError"

- [ ] **Step 3: Write minimal implementation**

```python
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt

PENDING_COLOR = "#4A5561"
ACTIVE_COLOR = "#F5A623"
DONE_COLOR = "#4FBF8B"
GENERATING_COLOR = "#8B95A1"

STATE_COLORS = {
    "pending": PENDING_COLOR,
    "active": ACTIVE_COLOR,
    "done": DONE_COLOR,
    "generating": GENERATING_COLOR,
}

STATE_ICONS = {
    "pending": "○",
    "active": "◉",
    "done": "✓",
    "generating": "●",
}


class StatusIndicator(QWidget):
    def __init__(self, state: str = "pending", text: str = "", parent=None):
        super().__init__(parent)
        self._state = state
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self._icon = QLabel()
        self._icon.setFixedWidth(16)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._icon)

        self._label = QLabel(text)
        self._label.setStyleSheet("font-size: 12px; font-weight: 500;")
        lay.addWidget(self._label)

        lay.addStretch()
        self._update_visual()

    def _update_visual(self):
        color = STATE_COLORS.get(self._state, PENDING_COLOR)
        icon = STATE_ICONS.get(self._state, "○")
        self._icon.setText(icon)
        self._icon.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: bold; background: transparent;")
        text_color = "#E8EAED" if self._state != "pending" else "#8B95A1"
        self._label.setStyleSheet(f"font-size: 12px; font-weight: 500; color: {text_color}; background: transparent;")

    def set_state(self, state: str, text: str = None):
        self._state = state
        if text is not None:
            self._label.setText(text)
        self._update_visual()

    def state(self) -> str:
        return self._state
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_status_indicator.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add ui/components/status_indicator.py tests/test_status_indicator.py
git commit -m "feat(ui): add StatusIndicator component for sidebar workflow states"
```

---

### Task 2: SidebarNav Component

**Files:**
- Create: `ui/components/sidebar.py`
- Test: `tests/test_sidebar.py`

**Interfaces:**
- Consumes: StatusIndicator (from Task 1)
- Produces: `SidebarNav` widget with signals: `step_clicked(int)`, `tool_clicked(str)`

- [ ] **Step 1: Write the failing test**

```python
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication
import pytest

app = QApplication.instance() or QApplication(sys.argv)

from ui.components.sidebar import SidebarNav

class TestSidebarNav:
    def test_initial_state(self):
        s = SidebarNav()
        assert s._current_step == 0
        assert len(s._steps) == 4

    def test_step_labels(self):
        s = SidebarNav()
        labels = [step["label"] for step in s._steps]
        assert "Riset Topik" in labels[0]
        assert "Buat Naskah" in labels[1]
        assert "Cari Video" in labels[2]
        assert "SEO" in labels[3]

    def test_set_step_done(self):
        s = SidebarNav()
        s.set_step_state(0, "done", "✓ 5 topik")
        assert s._steps[0]["indicator"].state() == "done"

    def test_set_step_active(self):
        s = SidebarNav()
        s.set_step_state(1, "active")
        assert s._steps[1]["indicator"].state() == "active"

    def test_tools_exist(self):
        s = SidebarNav()
        tool_labels = [t["label"] for t in s._tools]
        assert "History" in tool_labels
        assert "Batch Mode" in tool_labels
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_sidebar.py -v`
Expected: FAIL with "ModuleNotFoundError"

- [ ] **Step 3: Write minimal implementation**

```python
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QFrame, QScrollArea,
)
from PyQt6.QtCore import Qt, pyqtSignal
from ui.components.status_indicator import StatusIndicator


class SidebarNav(QWidget):
    step_clicked = pyqtSignal(int)
    tool_clicked = pyqtSignal(str)

    WORKFLOW_STEPS = [
        {"label": "1. Riset Topik", "icon": "🎯"},
        {"label": "2. Buat Naskah", "icon": "✍️"},
        {"label": "3. Cari Video", "icon": "🎬"},
        {"label": "4. SEO & Tags", "icon": "🔍"},
    ]

    TOOLS = [
        {"label": "History", "icon": "📋"},
        {"label": "Batch Mode", "icon": "📦"},
        {"label": "Trending", "icon": "📈"},
        {"label": "Competitor", "icon": "🎯"},
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(180)
        self.setStyleSheet("background: #0D1117; border-right: 1px solid #2D2D30;")
        self._current_step = 0
        self._steps = []
        self._tools = []
        self._init_ui()

    def _init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 8, 0, 8)
        outer.setSpacing(0)

        logo = QLabel("◆ ContentForge")
        logo.setStyleSheet("color: #F5A623; font-size: 13px; font-weight: bold; padding: 8px 14px; background: transparent;")
        outer.addWidget(logo)

        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.HLine)
        sep1.setStyleSheet("color: #2D2D30; max-height: 1px; margin: 8px 14px;")
        outer.addWidget(sep1)

        for i, step in enumerate(self.WORKFLOW_STEPS):
            indicator = StatusIndicator("pending", step["label"])
            indicator.setCursor(Qt.CursorShape.PointingHandCursor)
            indicator.mousePressEvent = lambda _, idx=i: self._on_step_click(idx)
            self._steps.append({"indicator": indicator, "label": step["label"]})
            outer.addWidget(indicator)

        outer.addSpacing(16)
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("color: #2D2D30; max-height: 1px; margin: 0 14px;")
        outer.addWidget(sep2)
        outer.addSpacing(8)

        for tool in self.TOOLS:
            lbl = QLabel(f"  {tool['icon']}  {tool['label']}")
            lbl.setStyleSheet("color: #8B95A1; font-size: 12px; padding: 6px 14px; background: transparent;")
            lbl.setCursor(Qt.CursorShape.PointingHandCursor)
            lbl.mousePressEvent = lambda _, name=tool["label"]: self.tool_clicked.emit(name)
            self._tools.append({"label": tool["label"], "widget": lbl})
            outer.addWidget(lbl)

        outer.addStretch()

        settings = QLabel("  ⚙  Settings")
        settings.setStyleSheet("color: #8B95A1; font-size: 12px; padding: 8px 14px; background: transparent; border-top: 1px solid #2D2D30;")
        settings.setCursor(Qt.CursorShape.PointingHandCursor)
        settings.mousePressEvent = lambda: self.tool_clicked.emit("Settings")
        outer.addWidget(settings)

    def _on_step_click(self, index: int):
        self.set_active_step(index)
        self.step_clicked.emit(index)

    def set_active_step(self, index: int):
        self._current_step = index
        for i, step in enumerate(self._steps):
            if i == index and step["indicator"].state() != "done":
                step["indicator"].set_state("active")

    def set_step_state(self, index: int, state: str, text: str = None):
        if 0 <= index < len(self._steps):
            self._steps[index]["indicator"].set_state(state, text)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_sidebar.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add ui/components/sidebar.py tests/test_sidebar.py
git commit -m "feat(ui): add SidebarNav component with workflow steps and tools"
```

---

### Task 3: Update Theme — Sidebar Styling

**Files:**
- Modify: `style/theme.qss`

**Interfaces:**
- Consumes: Sidebar CSS classes

- [ ] **Step 1: Add sidebar styles to theme.qss**

Append to `style/theme.qss`:

```css
/* ── Sidebar ────────────────────────────────────────────── */
SidebarNav {
    background: #0D1117;
    border-right: 1px solid #2D2D30;
}

SidebarNav QLabel {
    background: transparent;
    border: none;
}

/* ── Status Indicator ──────────────────────────────────── */
StatusIndicator {
    padding: 4px 14px;
    border-radius: 4px;
}

StatusIndicator:hover {
    background: #1A2330;
}
```

- [ ] **Step 2: Verify no visual regressions**

Run: `python main.py` — confirm sidebar renders correctly

- [ ] **Step 3: Commit**

```bash
git add style/theme.qss
git commit -m "style(ui): add sidebar and status indicator CSS styles"
```

---

### Task 4: Integrate Sidebar into Main Window

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes: SidebarNav (from Task 2)
- Produces: Updated MainWindow layout with sidebar

- [ ] **Step 1: Read current main.py structure**

Key sections to modify:
- `_create_central()` — replace layout
- `_connect_signals()` — connect sidebar signals
- Remove `PipelineStepper` import and usage

- [ ] **Step 2: Update imports in main.py**

Replace:
```python
from ui.components.pipeline_stepper import PipelineStepper
```

With:
```python
from ui.components.sidebar import SidebarNav
```

- [ ] **Step 3: Rewrite _create_central() method**

```python
def _create_central(self):
    central = QWidget()
    self.setCentralWidget(central)
    layout = QHBoxLayout(central)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)

    # Sidebar
    self.sidebar = SidebarNav()
    layout.addWidget(self.sidebar)

    # Content area
    content_widget = QWidget()
    content_widget.setStyleSheet("background: #12181F;")
    content_layout = QVBoxLayout(content_widget)
    content_layout.setContentsMargins(16, 16, 16, 16)
    content_layout.setSpacing(12)

    self.stack = QStackedWidget()

    self.tab_topic = TabTopic()
    self.stack.addWidget(self.tab_topic)

    self.tab_script = TabScript()
    self.stack.addWidget(self.tab_script)

    self.tab_video = TabVideo()
    self.stack.addWidget(self.tab_video)

    self.tab_seo = TabSeo()
    self.stack.addWidget(self.tab_seo)

    self.tab_history = TabHistory()
    self.stack.addWidget(self.tab_history)

    self.tab_trending = TabTrending()
    self.stack.addWidget(self.tab_trending)

    self.tab_competitor = TabCompetitor()
    self.stack.addWidget(self.tab_competitor)

    self.tab_batch = TabBatch()
    self.stack.addWidget(self.tab_batch)

    content_layout.addWidget(self.stack, 1)
    layout.addWidget(content_widget, 1)
```

- [ ] **Step 4: Update _connect_signals() method**

```python
def _connect_signals(self):
    self.tab_topic.topic_selected.connect(self._on_topic_selected)
    self.provider_changed.connect(self._on_provider_changed)
    self.tab_history.session_loaded.connect(self._on_session_loaded)
    self.sidebar.step_clicked.connect(self._switch_tab)
    self.sidebar.tool_clicked.connect(self._on_tool_clicked)
    self.sidebar.set_active_step(0)
    self.stack.setCurrentIndex(0)
    self._current_session_id = None
```

- [ ] **Step 5: Add _on_tool_clicked handler**

```python
def _on_tool_clicked(self, tool_name: str):
    tool_map = {
        "History": 4,
        "Trending": 5,
        "Competitor": 6,
        "Batch Mode": 7,
        "Settings": -1,
    }
    index = tool_map.get(tool_name, -1)
    if index == -1:
        self._open_settings()
    elif index >= 0:
        self._switch_tab(index)
```

- [ ] **Step 6: Update _switch_tab() to sync sidebar**

```python
def _switch_tab(self, index):
    self.sidebar.set_active_step(index)
    self.stack.setCurrentIndex(index)
    self._on_tab_changed(index)
```

- [ ] **Step 7: Remove PipelineStepper references**

Remove from `_create_central()`:
```python
# Row 2: Pipeline Stepper — DELETE THIS BLOCK
stepper_container = QFrame()
...
self.stepper = PipelineStepper()
```

Remove from imports:
```python
from ui.components.pipeline_stepper import PipelineStepper
```

- [ ] **Step 8: Run existing tests to verify no regressions**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 9: Manual test — run app**

Run: `python main.py`
Verify: sidebar shows, tabs switch correctly, status updates

- [ ] **Step 10: Commit**

```bash
git add main.py
git commit -m "feat(ui): integrate SidebarNav into MainWindow layout"
```

---

### Task 5: Auto-Navigate on Topic Select

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes: `topic_selected` signal from TabTopic

- [ ] **Step 1: Update _on_topic_selected()**

```python
def _on_topic_selected(self, topic):
    self.tab_script.set_topic(topic)
    self.sidebar.set_step_state(0, "done", f"✓ {topic.get('title', '')[:15]}...")
    self._switch_tab(1)
```

- [ ] **Step 2: Add auto-navigate after script generation**

In `main.py`, connect to script generation signal. Modify `_on_tab_changed` to update sidebar when script exists:

```python
def _on_tab_changed(self, index):
    if index == 1:
        script_text = self.tab_script.script_edit.toPlainText()
        if script_text.strip():
            self.sidebar.set_step_state(1, "done", f"✓ {len(script_text)} chars")
    elif index == 2:
        ...existing code...
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat(ui): add auto-navigate and sidebar status updates"
```

---

### Task 6: "Copy All for YouTube" Button

**Files:**
- Modify: `ui/tab_seo.py`

**Interfaces:**
- Consumes: SEO data (titles, description, keywords, hashtags)

- [ ] **Step 1: Add button to export section**

In `TabSeo._init_ui()`, add after existing export buttons:

```python
copy_all_btn = QPushButton("📋 Copy All for YouTube")
copy_all_btn.setProperty("class", "primary")
copy_all_btn.setFixedHeight(28)
copy_all_btn.clicked.connect(self._copy_all_for_youtube)
exp_lay.addWidget(copy_all_btn)
```

- [ ] **Step 2: Implement _copy_all_for_youtube()**

```python
def _copy_all_for_youtube(self):
    title = self._keywords[0] if self._keywords else ""
    for t_row in range(self.titles_lay.count()):
        w = self.titles_lay.itemAt(t_row).widget()
        if w and hasattr(w, 'text'):
            title = w.text()
            break

    desc = self.desc.toPlainText()
    keywords = ", ".join(self._keywords)
    hashtags = " ".join(f"#{h}" for h in self._hashtags)

    parts = []
    if title:
        parts.append(f"Judul: {title}")
    if desc:
        parts.append(f"\nDeskripsi:\n{desc}")
    if keywords:
        parts.append(f"\n{keywords}")
    if hashtags:
        parts.append(f"\n{hashtags}")

    text = "\n".join(parts)
    if text:
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "Copied", "Semua SEO metadata tersalin!\nPaste langsung ke YouTube.")
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add ui/tab_seo.py
git commit -m "feat(ui): add Copy All for YouTube button in SEO tab"
```

---

### Task 7: Empty State Component

**Files:**
- Create: `ui/components/empty_state.py`

**Interfaces:**
- Produces: `EmptyState(icon, title, description, action_text, action_callback)`

- [ ] **Step 1: Write the failing test**

```python
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication
import pytest

app = QApplication.instance() or QApplication(sys.argv)

from ui.components.empty_state import EmptyState

class TestEmptyState:
    def test_creation(self):
        w = EmptyState("📝", "Belum ada naskah", "Pilih topik dari Tahap 1")
        assert w._title.text() == "Belum ada naskah"

    def test_with_action(self):
        callback = lambda: None
        w = EmptyState("📝", "Title", "Desc", "Kembali", callback)
        assert w._action_btn.text() == "Kembali"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_empty_state.py -v`
Expected: FAIL

- [ ] **Step 3: Write implementation**

```python
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt


class EmptyState(QWidget):
    def __init__(self, icon: str, title: str, description: str,
                 action_text: str = None, action_callback=None, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(12)

        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("font-size: 48px; background: transparent;")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(icon_lbl)

        self._title = QLabel(title)
        self._title.setStyleSheet("font-size: 16px; font-weight: 600; color: #E8EAED; background: transparent;")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._title)

        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet("font-size: 12px; color: #8B95A1; background: transparent;")
        desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc_lbl.setWordWrap(True)
        lay.addWidget(desc_lbl)

        self._action_btn = None
        if action_text and action_callback:
            self._action_btn = QPushButton(action_text)
            self._action_btn.setProperty("class", "secondary")
            self._action_btn.setFixedWidth(160)
            self._action_btn.setFixedHeight(28)
            self._action_btn.clicked.connect(action_callback)
            lay.addWidget(self._action_btn, alignment=Qt.AlignmentFlag.AlignCenter)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_empty_state.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add ui/components/empty_state.py tests/test_empty_state.py
git commit -m "feat(ui): add EmptyState component for empty tab views"
```

---

### Task 8: Keyboard Shortcuts

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes: QShortcut

- [ ] **Step 1: Add shortcuts in _create_menu_bar() or _init_ui()**

```python
from PyQt6.QtGui import QShortcut, QKeySequence

# In _init_ui() or _create_central():
QShortcut(QKeySequence("Ctrl+1"), self, lambda: self._switch_tab(0))
QShortcut(QKeySequence("Ctrl+2"), self, lambda: self._switch_tab(1))
QShortcut(QKeySequence("Ctrl+3"), self, lambda: self._switch_tab(2))
QShortcut(QKeySequence("Ctrl+4"), self, lambda: self._switch_tab(3))
QShortcut(QKeySequence("Ctrl+Shift+C"), self, self._copy_all_for_youtube_shortcut)
```

- [ ] **Step 2: Implement _copy_all_for_youtube_shortcut()**

```python
def _copy_all_for_youtube_shortcut(self):
    if self.stack.currentIndex() == 3:
        self.tab_seo._copy_all_for_youtube()
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat(ui): add keyboard shortcuts for tab navigation"
```

---

### Task 9: Update Sidebar Status on Tab Changes

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes: sidebar.set_step_state()

- [ ] **Step 1: Update _on_tab_changed() with sidebar sync**

```python
def _on_tab_changed(self, index):
    if index == 0:
        pass
    elif index == 1:
        script_text = self.tab_script.script_edit.toPlainText()
        if script_text.strip():
            self.sidebar.set_step_state(1, "done", f"✓ {len(script_text)} chars")
        else:
            self.sidebar.set_step_state(1, "active")
    elif index == 2:
        self.sidebar.set_step_state(2, "active")
        if hasattr(self.tab_video, '_timeline_data') and self.tab_video._timeline_data:
            self.sidebar.set_step_state(2, "done", f"✓ {len(self.tab_video._timeline_data)} segmen")
    elif index == 3:
        self.sidebar.set_step_state(3, "active")
```

- [ ] **Step 2: Run tests**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat(ui): sync sidebar status on tab changes"
```

---

### Task 10: Remove PipelineStepper

**Files:**
- Delete: `ui/components/pipeline_stepper.py`
- Modify: `build.py` (remove hidden import)

**Interfaces:**
- None (cleanup)

- [ ] **Step 1: Remove pipeline_stepper.py**

```bash
rm ui/components/pipeline_stepper.py
```

- [ ] **Step 2: Remove from build.py hidden imports**

Remove this line:
```python
"--hidden-import", "ui.components.pipeline_stepper",
```

- [ ] **Step 3: Run all tests**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "chore(ui): remove PipelineStepper (replaced by SidebarNav)"
```

---

### Task 11: Final Integration Test

**Files:**
- None (verification only)

- [ ] **Step 1: Run full test suite**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 2: Manual smoke test**

Run: `python main.py`

Verify:
1. Sidebar renders with 4 workflow steps + 4 tools
2. Click sidebar steps switches tabs
3. Status indicator updates (○ → ◉ → ✓)
4. Topic select auto-navigates to Tab 2
5. Script generation updates sidebar status
6. Copy All for YouTube works in Tab 4
7. Keyboard shortcuts Ctrl+1/2/3/4 work
8. Settings button in header opens dialog

- [ ] **Step 3: Final commit**

```bash
git add -A
git commit -m "feat(ui): complete Studio Dashboard UI redesign

- SidebarNav with workflow progress indicators
- StatusIndicator for visual feedback
- Auto-navigate between workflow steps
- Copy All for YouTube button
- Keyboard shortcuts (Ctrl+1-4, Ctrl+Shift+C)
- Empty state components
- Updated theme with sidebar styles"
```

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-08-05-ui-redesign-implementation.md`.

**Two execution options:**

1. **Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration

2. **Inline Execution** — Execute tasks in this session, batch execution with checkpoints

**Which approach?**
