import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from ui.components.empty_state import EmptyState


class TestCreationWithAllParams:
    def test_creates_widget(self):
        widget = EmptyState(icon="📝", title="Title", message="Message", action_text="Click")
        assert widget is not None

    def test_icon_text(self):
        widget = EmptyState(icon="📝", title="Title", message="Message", action_text="Click")
        assert widget._icon_label.text() == "📝"

    def test_title_text(self):
        widget = EmptyState(icon="📝", title="My Title", message="Message", action_text="Click")
        assert widget._title_label.text() == "My Title"

    def test_message_text(self):
        widget = EmptyState(icon="📝", title="Title", message="My Message", action_text="Click")
        assert widget._message_label.text() == "My Message"

    def test_action_button_exists(self):
        widget = EmptyState(icon="📝", title="Title", message="Message", action_text="Go")
        assert widget._action_button is not None

    def test_action_button_text(self):
        widget = EmptyState(icon="📝", title="Title", message="Message", action_text="Start")
        assert widget._action_button.text() == "Start"


class TestCreationWithoutAction:
    def test_no_action_button(self):
        widget = EmptyState(icon="📄", title="Empty", message="Nothing here")
        assert widget._action_button is None

    def test_still_has_labels(self):
        widget = EmptyState(icon="📄", title="Title", message="Msg")
        assert widget._icon_label.text() == "📄"
        assert widget._title_label.text() == "Title"
        assert widget._message_label.text() == "Msg"


class TestSetIcon:
    def test_updates_icon(self):
        widget = EmptyState(icon="📝", title="T", message="M")
        widget.set_icon("🎬")
        assert widget._icon_label.text() == "🎬"

    def test_set_empty_icon(self):
        widget = EmptyState(icon="📝", title="T", message="M")
        widget.set_icon("")
        assert widget._icon_label.text() == ""


class TestSetTitle:
    def test_updates_title(self):
        widget = EmptyState(icon="📝", title="Old", message="M")
        widget.set_title("New Title")
        assert widget._title_label.text() == "New Title"


class TestSetMessage:
    def test_updates_message(self):
        widget = EmptyState(icon="📝", title="T", message="Old msg")
        widget.set_message("Updated message")
        assert widget._message_label.text() == "Updated message"


class TestActionSignal:
    def test_signal_emitted_on_click(self):
        widget = EmptyState(icon="📝", title="T", message="M", action_text="Do it")
        received = []
        widget.action_clicked.connect(lambda: received.append(True))
        widget._action_button.click()
        assert len(received) == 1

    def test_signal_not_emitted_without_button(self):
        widget = EmptyState(icon="📝", title="T", message="M")
        received = []
        widget.action_clicked.connect(lambda: received.append(True))
        assert len(received) == 0
