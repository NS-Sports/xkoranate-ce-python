"""Startup writes the steps the CI launch check waits for to app.log."""

import logging
import sys

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMainWindow

from xkoranate import crashlog, startuplog
from xkoranate import main as xmain


def _messages(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "xkoranate"]


def test_main_logs_sports_loaded_then_exit_code(qapp, monkeypatch, caplog):
    monkeypatch.setattr(xmain, "XkorApplication", lambda argv: qapp)
    exits = []
    monkeypatch.setattr(sys, "exit", exits.append)
    QTimer.singleShot(0, qapp.quit)

    with caplog.at_level(logging.INFO, logger="xkoranate"):
        xmain.main()

    steps = [m for m in _messages(caplog) if not m.startswith(startuplog.ON_SCREEN)]
    assert steps == ["startup: sports loaded", "exiting with code 0"]
    assert exits == [0]


def test_first_expose_is_logged_once(qapp, caplog):
    window = QMainWindow()
    window.winId()  # create the native window so it can be watched before showing
    startuplog.watchFirstExpose(window)
    try:
        with caplog.at_level(logging.INFO, logger="xkoranate"):
            for _ in range(2):
                window.show()
                QTimer.singleShot(50, qapp.quit)
                qapp.exec()
                window.hide()
    finally:
        window.close()
    onScreen = [m for m in _messages(caplog) if m.startswith(startuplog.ON_SCREEN)]
    assert len(onScreen) == 1
    assert "visible=True onScreen=True" in onScreen[0]


def test_window_state_reports_visible_on_screen(qapp, caplog):
    qapp.mainWindow.show()
    with caplog.at_level(logging.INFO, logger="xkoranate"):
        startuplog.logWindowState("check", qapp.mainWindow)
    [record] = caplog.records
    assert record.levelno == logging.INFO
    assert "visible=True onScreen=True" in record.getMessage()


def test_window_off_screen_is_a_warning(qapp, caplog):
    window = QMainWindow()
    window.show()
    window.move(-100_000, -100_000)
    try:
        with caplog.at_level(logging.INFO, logger="xkoranate"):
            startuplog.logWindowState("check", window)
    finally:
        window.close()
    [record] = caplog.records
    assert record.levelno == logging.WARNING
    assert "onScreen=False" in record.getMessage()


@pytest.mark.skipif(sys.platform not in ("win32", "linux"), reason="process age only read on Windows and Linux")
def test_process_age_is_known_and_plausible():
    age = crashlog.processAge()
    assert age is not None and 0 <= age < 24 * 3600
