"""Run a callable once no mouse button is held, e.g. after a dock drag ends."""

from typing import Callable

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QObject, Qt, QTimer
from qgis.PyQt.QtWidgets import QApplication

POLL_MS = 50


def call_after_mouse_release(context: QObject, func: Callable[[], None]) -> None:
    """Call func, from the event loop, once no mouse button is pressed.

    Changing a QDockWidget's window flags while Qt is still dragging it
    crashes QGIS on Windows, so such changes are deferred to here. Nothing
    is called if context has been deleted by then. The poll uses static
    QTimer.singleShot calls, which hold their callable strongly, so no
    connection on a widget can be cleared by garbage collection meanwhile.
    """

    def poll() -> None:
        if sip.isdeleted(context):
            return
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            QTimer.singleShot(POLL_MS, poll)
            return
        func()

    QTimer.singleShot(POLL_MS, poll)
