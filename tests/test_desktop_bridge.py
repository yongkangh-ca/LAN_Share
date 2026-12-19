"""
Tests for app/desktop_bridge.py: the actions the desktop window can ask for.
The real os.startfile and subprocess.Popen would open windows, so tests
replace them with recorders that only remember what was asked.
"""

import pytest

import desktop_bridge
from desktop_bridge import DesktopBridge


@pytest.fixture
def opened_things(monkeypatch):
    """Everything the bridge tried to open: ("startfile", path) or ("command", [...])."""
    recorded = []
    monkeypatch.setattr(desktop_bridge.os, "startfile", lambda path: recorded.append(("startfile", str(path))), raising=False)
    monkeypatch.setattr(desktop_bridge.subprocess, "Popen", lambda command: recorded.append(("command", command)))
    return recorded


@pytest.fixture
def bridge(file_store, tmp_path):
    return DesktopBridge(file_store, tmp_path / "config.toml")


def test_open_uploads_folder(bridge, file_store, opened_things):
    assert bridge.open_uploads_folder() == ""
    assert opened_things == [("startfile", str(file_store.uploads_folder))]


def test_open_existing_file(bridge, file_store, opened_things):
    (file_store.uploads_folder / "song.mp3").write_bytes(b"music")
    assert bridge.open_file("song.mp3") == ""
    assert opened_things == [("startfile", str(file_store.uploads_folder / "song.mp3"))]


def test_open_missing_file_explains_why(bridge, opened_things):
    assert "gone" in bridge.open_file("missing.mp3")
    assert opened_things == []


def test_open_file_cannot_leave_the_uploads_folder(bridge, tmp_path, opened_things):
    (tmp_path / "outside.txt").write_text("private")
    assert bridge.open_file("../outside.txt") != ""
    assert opened_things == []


def test_file_without_program_explains_what_to_do(bridge, file_store, monkeypatch):
    (file_store.uploads_folder / "data.xyz").write_bytes(b"?")

    def refuse_to_open(_path):
        raise OSError("No application is associated")

    monkeypatch.setattr(desktop_bridge.os, "startfile", refuse_to_open, raising=False)
    assert "Show in folder" in bridge.open_file("data.xyz")


def test_show_file_in_folder_selects_it(bridge, file_store, opened_things):
    (file_store.uploads_folder / "photo.jpg").write_bytes(b"jpg")
    assert bridge.show_file_in_folder("photo.jpg") == ""
    assert opened_things == [("command", ["explorer", "/select,", str(file_store.uploads_folder / "photo.jpg")])]


def test_open_settings_file(bridge, tmp_path, opened_things):
    assert bridge.open_settings_file() == ""
    assert opened_things == [("startfile", str(tmp_path / "config.toml"))]
