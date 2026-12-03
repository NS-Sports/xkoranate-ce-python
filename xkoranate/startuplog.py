"""Startup step logging.

Windows users reported xkoranate running in Task Manager with no window on
screen. These lines in app.log show how far startup got. The launch check in
CI (tools/launch_check.*) waits for the "main window on screen" line, so a
build whose window never appears fails there instead of shipping.
"""

import logging

from PySide6.QtCore import QEvent, QObject

_log = logging.getLogger("xkoranate")

ON_SCREEN = "startup: main window on screen"


def _rect(r):
    return f"{r.x()},{r.y()} {r.width()}x{r.height()}"


def logWindowState(step, window):
    frame = window.frameGeometry()
    screen = window.screen()
    available = screen.availableGeometry() if screen is not None else None
    onScreen = available is not None and available.intersects(frame)
    level = logging.INFO if window.isVisible() and onScreen else logging.WARNING
    _log.log(level, "%s: visible=%s onScreen=%s geometry=%s screen=%s", step, window.isVisible(), onScreen,
             _rect(frame), _rect(available) if available is not None else "none")


class _FirstExposeLogger(QObject):
    def __init__(self, window):
        super().__init__(window)
        self._window = window

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Expose and obj.isExposed():
            obj.removeEventFilter(self)
            logWindowState(ON_SCREEN, self._window)
        return False


def watchFirstExpose(window):
    """Log once when the window system first puts window on screen."""
    handle = window.windowHandle()
    if handle is not None:
        handle.installEventFilter(_FirstExposeLogger(window))
