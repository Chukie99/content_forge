import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from ui.components.timeline_bar import TimelineBar


SAMPLE_TIMELINE = [
    {
        "start_sec": 0,
        "end_sec": 5,
        "stage": "hook",
        "footage_description": "Shocked person looking at phone",
    },
    {
        "start_sec": 5,
        "end_sec": 12,
        "stage": "setup",
        "footage_description": "Morning routine scenes",
    },
    {
        "start_sec": 12,
        "end_sec": 20,
        "stage": "build",
        "footage_description": "Work examples montage",
    },
    {
        "start_sec": 20,
        "end_sec": 30,
        "stage": "climax",
        "footage_description": "Dramatic reveal moment",
    },
]


class TestCreation:
    def test_creates_widget(self):
        widget = TimelineBar()
        assert widget is not None

    def test_default_empty_segments(self):
        widget = TimelineBar()
        assert widget._segments == []

    def test_default_current_time(self):
        widget = TimelineBar()
        assert widget._current_time == -1.0

    def test_minimum_height(self):
        widget = TimelineBar()
        assert widget.minimumHeight() == 80

    def test_maximum_height(self):
        widget = TimelineBar()
        assert widget.maximumHeight() == 100


class TestSetTimeline:
    def test_sets_segments(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        assert len(widget._segments) == 4

    def test_resets_current_time(self):
        widget = TimelineBar()
        widget.set_current_time(5.0)
        widget.set_timeline(SAMPLE_TIMELINE)
        assert widget._current_time == -1.0

    def test_empty_timeline(self):
        widget = TimelineBar()
        widget.set_timeline([])
        assert widget._segments == []

    def test_none_timeline(self):
        widget = TimelineBar()
        widget.set_timeline(None)
        assert widget._segments == []


class TestSetCurrentTime:
    def test_sets_time(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        widget.set_current_time(15.0)
        assert widget._current_time == 15.0

    def test_negative_time(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        widget.set_current_time(-1.0)
        assert widget._current_time == -1.0


class TestGetSegmentAt:
    def test_returns_correct_index(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        widget.resize(400, 80)

        idx = widget.get_segment_at(0)
        assert idx == 0

    def test_last_segment(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        widget.resize(400, 80)

        idx = widget.get_segment_at(399)
        assert idx == 3

    def test_empty_returns_minus_one(self):
        widget = TimelineBar()
        widget.resize(400, 80)
        assert widget.get_segment_at(100) == -1

    def test_zero_width_returns_minus_one(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        widget.resize(0, 80)
        assert widget.get_segment_at(100) == -1


class TestSegmentClickedSignal:
    def test_signal_emitted_on_click(self):
        widget = TimelineBar()
        widget.set_timeline(SAMPLE_TIMELINE)
        widget.resize(400, 80)

        received = []
        widget.segment_clicked.connect(lambda idx: received.append(idx))

        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QMouseEvent
        from PyQt6.QtCore import QPointF

        event = QMouseEvent(
            QMouseEvent.Type.MouseButtonPress,
            QPointF(50, 40),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        widget.mousePressEvent(event)

        assert len(received) == 1
        assert received[0] == 0
