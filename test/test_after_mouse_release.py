"""call_after_mouse_release defers a call until no mouse button is held.

The section plot uses it so that a dock's window flags are not changed while
Qt is still dragging the dock (that crashed QGIS 4.2 on Windows).
"""

import time
from unittest import mock

import pytest

from qgis.PyQt.QtCore import QCoreApplication, QObject, Qt
from qgis.PyQt import sip

from midvatten.tools.utils import after_mouse_release
from midvatten.tools.utils.after_mouse_release import call_after_mouse_release


def _spin(seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        time.sleep(0.005)


@pytest.fixture(autouse=True)
def fast_poll(monkeypatch):
    monkeypatch.setattr(after_mouse_release, "POLL_MS", 1)


def test_waits_while_a_button_is_held_then_calls_once():
    func = mock.Mock()
    context = QObject()
    with mock.patch.object(
        after_mouse_release.QApplication, "mouseButtons"
    ) as mouse_buttons:
        mouse_buttons.return_value = Qt.MouseButton.LeftButton
        call_after_mouse_release(context, func)
        func.assert_not_called()  # never synchronous, even mid-signal
        _spin(0.05)
        func.assert_not_called()

        mouse_buttons.return_value = Qt.MouseButton.NoButton
        _spin(0.05)
    func.assert_called_once_with()


def test_skips_call_when_context_is_deleted_first():
    func = mock.Mock()
    context = QObject()
    with mock.patch.object(
        after_mouse_release.QApplication, "mouseButtons"
    ) as mouse_buttons:
        mouse_buttons.return_value = Qt.MouseButton.LeftButton
        call_after_mouse_release(context, func)
        sip.delete(context)
        mouse_buttons.return_value = Qt.MouseButton.NoButton
        _spin(0.05)
    func.assert_not_called()
