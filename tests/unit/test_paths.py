"""Frozen builds find the sports folder beside the exe first, then in the
macOS Resources folder, then inside PyInstaller's _internal/ folder."""

import os
import sys

from xkoranate import paths


def _freeze(monkeypatch, exeDir, meipass=None):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exeDir / "xkoranate"))
    if meipass is None:
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    else:
        monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)


def _withSports(root):
    (root / "sports").mkdir(parents=True)
    return root


def test_dev_run_uses_repo_sports():
    repoRoot = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    assert paths.sportsDir() == os.path.join(repoRoot, "sports")


def test_sports_beside_exe_wins(monkeypatch, tmp_path):
    exeDir = _withSports(tmp_path / "xkoranate")
    _withSports(tmp_path / "Resources")
    internal = _withSports(exeDir / "_internal")
    _freeze(monkeypatch, exeDir, internal)
    assert paths.sportsDir() == str(exeDir / "sports")


def test_macos_resources_used_when_nothing_beside_exe(monkeypatch, tmp_path):
    exeDir = tmp_path / "Contents" / "MacOS"
    exeDir.mkdir(parents=True)
    resources = _withSports(tmp_path / "Contents" / "Resources")
    frameworks = _withSports(tmp_path / "Contents" / "Frameworks")
    _freeze(monkeypatch, exeDir, frameworks)
    assert paths.sportsDir() == str(resources / "sports")


def test_internal_folder_used_for_older_layout(monkeypatch, tmp_path):
    exeDir = tmp_path / "xkoranate"
    internal = _withSports(exeDir / "_internal")
    _freeze(monkeypatch, exeDir, internal)
    assert paths.sportsDir() == str(internal / "sports")


def test_falls_back_to_meipass_when_no_sports_anywhere(monkeypatch, tmp_path):
    exeDir = tmp_path / "xkoranate"
    internal = exeDir / "_internal"
    internal.mkdir(parents=True)
    _freeze(monkeypatch, exeDir, internal)
    assert paths.sportsDir() == str(internal / "sports")


def test_falls_back_to_exe_dir_without_meipass(monkeypatch, tmp_path):
    exeDir = tmp_path / "xkoranate"
    exeDir.mkdir()
    _freeze(monkeypatch, exeDir)
    assert paths.sportsDir() == str(exeDir / "sports")
