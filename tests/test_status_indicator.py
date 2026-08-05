import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from ui.components.status_indicator import StatusIndicator


class TestStatusIndicatorInitialState:
    def test_initial_status_is_empty(self):
        widget = StatusIndicator()
        assert widget.get_status() == "empty"

    def test_initial_text_is_default(self):
        widget = StatusIndicator()
        assert widget._text_label.text() == "Belum ada data"

    def test_initial_icon_is_dots(self):
        widget = StatusIndicator()
        assert widget._icon_label.text() == "⋯"


class TestSetStatus:
    def test_set_in_progress(self):
        widget = StatusIndicator()
        widget.set_status("in_progress")
        assert widget.get_status() == "in_progress"
        assert widget._text_label.text() == "Sedang diproses..."

    def test_set_completed(self):
        widget = StatusIndicator()
        widget.set_status("completed")
        assert widget.get_status() == "completed"
        assert widget._text_label.text() == "Selesai"

    def test_set_failed(self):
        widget = StatusIndicator()
        widget.set_status("failed")
        assert widget.get_status() == "failed"
        assert widget._text_label.text() == "Gagal"

    def test_set_custom_message(self):
        widget = StatusIndicator()
        widget.set_status("in_progress", message="Loading data...")
        assert widget.get_status() == "in_progress"
        assert widget._text_label.text() == "Loading data..."

    def test_invalid_status_ignored(self):
        widget = StatusIndicator()
        widget.set_status("invalid_status")
        assert widget.get_status() == "empty"


class TestSetPartial:
    def test_partial_2_of_5(self):
        widget = StatusIndicator()
        widget.set_partial(2, 5)
        assert widget.get_status() == "partial"
        assert widget._text_label.text() == "2/5 selesai"

    def test_partial_0_of_10(self):
        widget = StatusIndicator()
        widget.set_partial(0, 10)
        assert widget.get_status() == "partial"
        assert widget._text_label.text() == "0/10 selesai"

    def test_partial_5_of_5(self):
        widget = StatusIndicator()
        widget.set_partial(5, 5)
        assert widget.get_status() == "partial"
        assert widget._text_label.text() == "5/5 selesai"


class TestGetStatus:
    def test_returns_string(self):
        widget = StatusIndicator()
        assert isinstance(widget.get_status(), str)

    def test_reflects_set_status(self):
        widget = StatusIndicator()
        widget.set_status("completed")
        assert widget.get_status() == "completed"

    def test_reflects_set_partial(self):
        widget = StatusIndicator()
        widget.set_partial(3, 7)
        assert widget.get_status() == "partial"
