"""Importing participants from a text file, and what a failed import leaves."""

import pytest
from builders import make_athletes
from PySide6.QtWidgets import QMessageBox

from xkoranate.signuplisteditor.athletewidget import XkorAthleteWidget


@pytest.fixture
def widget(qapp):
    w = XkorAthleteWidget(["name", "nation", "skill"], ["Participant", "Team", "Skill"],
                          ["string", "string", "skill"])
    w.setAthletes(make_athletes(2))
    return w


@pytest.fixture(autouse=True)
def errors(monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda parent, title, text: shown.append(text))
    return shown


def edits_are_saved(widget):
    """Whether an edit to the list still reaches the event."""
    changes = []
    widget.listChanged.connect(lambda: changes.append(True))
    widget.treeWidget.topLevelItem(0).setText(0, "Renamed")
    return bool(changes)


def test_importing_a_file_adds_its_participants(widget, tmp_path):
    f = tmp_path / "signups.txt"
    f.write_text("Alpha;AAA;0.4\nBravo;BBB;0.6\n", encoding="utf-8")

    widget.importAthletes(str(f))

    assert sorted(a.name for a in widget.athletes())[:2] == ["Alpha", "Athlete 1"]
    assert len(widget.athletes()) == 4
    assert edits_are_saved(widget)


def test_a_missing_file_says_so_and_leaves_edits_saved(widget, tmp_path, errors):
    widget.importAthletes(str(tmp_path / "missing.txt"))

    assert len(widget.athletes()) == 2
    assert len(errors) == 1
    assert edits_are_saved(widget)  # was lost: the import left isInUse set


@pytest.mark.parametrize("encoding", ["cp1252", "utf-8-sig"])
def test_files_from_windows_programs_import(widget, tmp_path, errors, encoding):
    f = tmp_path / "signups.txt"
    f.write_bytes("Zoë;AAA;0.4\n".encode(encoding))

    widget.importAthletes(str(f))  # Windows-1252 used to import nothing, silently

    assert "Zoë" in [a.name for a in widget.athletes()]
    assert errors == []


def test_a_file_that_is_not_text_says_so_and_leaves_edits_saved(widget, tmp_path, errors):
    f = tmp_path / "signups.txt"
    f.write_bytes("Zoë;AAA;0.4\n".encode("utf-16"))

    widget.importAthletes(str(f))

    assert len(widget.athletes()) == 2
    assert len(errors) == 1
    assert edits_are_saved(widget)


def test_loading_a_list_reports_one_change(widget):
    """Listeners re-read the whole list, so one report per cell froze the
    window when a big event was opened."""
    changes = []
    widget.listChanged.connect(lambda: changes.append(True))
    widget.setAthletes(make_athletes(20))
    assert len(changes) == 1
    assert edits_are_saved(widget)
