import sys
import pytest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt, QTimer

from ui.components.sidebar import SidebarNav


@pytest.fixture(scope="session")
def app():
    app = QApplication.instance() or QApplication(sys.argv)
    yield app


@pytest.fixture
def sidebar(app):
    return SidebarNav()


def test_sidebar_creates(app):
    s = SidebarNav()
    assert s.width() == 180
    assert s.get_active_step() == 0


def test_set_step_status_in_progress(sidebar):
    sidebar.set_step_status(1, "in_progress")
    assert sidebar._indicators[1].get_status() == "in_progress"


def test_set_step_status_completed(sidebar):
    sidebar.set_step_status(2, "completed")
    assert sidebar._indicators[2].get_status() == "completed"


def test_set_step_status_failed(sidebar):
    sidebar.set_step_status(0, "failed")
    assert sidebar._indicators[0].get_status() == "failed"


def test_set_step_status_out_of_range(sidebar):
    sidebar.set_step_status(99, "completed")
    sidebar.set_step_status(-1, "completed")
    assert True


def test_set_active_step(sidebar):
    sidebar.set_active_step(2)
    assert sidebar.get_active_step() == 2
    assert sidebar._step_items[2].objectName() == "step_item_active"
    assert sidebar._step_items[0].objectName() == "step_item"


def test_set_active_step_out_of_range(sidebar):
    sidebar.set_active_step(0)
    sidebar.set_active_step(99)
    assert sidebar.get_active_step() == 0


def test_get_active_step_default(sidebar):
    assert sidebar.get_active_step() == 0


def test_click_step_emits_signal(app):
    s = SidebarNav()
    received = []
    s.workflow_step_clicked.connect(lambda idx: received.append(idx))
    s._on_step_clicked(3)
    assert received == [3]


def test_click_tool_emits_signal(app):
    s = SidebarNav()
    received = []
    s.tool_clicked.connect(lambda name: received.append(name))
    s._on_tool_clicked("settings")
    assert received == ["settings"]


def test_click_step_changes_active(app):
    s = SidebarNav()
    s._on_step_clicked(2)
    assert s.get_active_step() == 2
    assert s._step_items[2].objectName() == "step_item_active"


def test_step_indicators_created(app):
    s = SidebarNav()
    assert len(s._indicators) == 4
    for ind in s._indicators:
        assert ind.get_status() == "empty"


def test_tool_items_created(app):
    s = SidebarNav()
    assert len(s._tool_items) == 5
    names = [item.property("tool_name") for item in s._tool_items]
    assert "generate" in names
    assert "generate_all" in names
    assert "history" in names
    assert "settings" in names
    assert "analytics" in names


def test_multiple_status_updates(sidebar):
    sidebar.set_step_status(0, "in_progress")
    sidebar.set_step_status(0, "completed")
    assert sidebar._indicators[0].get_status() == "completed"
    sidebar.set_step_status(0, "failed")
    assert sidebar._indicators[0].get_status() == "failed"


def test_active_step_switch_back_and_forth(sidebar):
    sidebar.set_active_step(1)
    assert sidebar.get_active_step() == 1
    sidebar.set_active_step(3)
    assert sidebar.get_active_step() == 3
    assert sidebar._step_items[1].objectName() == "step_item"
    assert sidebar._step_items[3].objectName() == "step_item_active"
