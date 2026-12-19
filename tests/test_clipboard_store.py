"""
Tests for app/clipboard_store.py: adding, listing, deleting and saving shared texts.
"""

import json

import pytest

from clipboard_store import MAX_TEXT_LENGTH_CHARACTERS, ClipboardStore


def test_newest_text_comes_first(clipboard_store):
    clipboard_store.add_entry("first", "iPhone")
    clipboard_store.add_entry("second", "Windows PC")
    texts = [entry["text"] for entry in clipboard_store.list_entries()]
    assert texts == ["second", "first"]


def test_entry_keeps_the_sender_name(clipboard_store):
    new_entry = clipboard_store.add_entry("hello", "Android")
    assert new_entry["senderName"] == "Android"
    assert new_entry["id"]


def test_only_the_newest_entries_are_kept(clipboard_store):
    # The fixture keeps at most 5 entries.
    for number in range(8):
        clipboard_store.add_entry(f"text {number}", "Mac")
    texts = [entry["text"] for entry in clipboard_store.list_entries()]
    assert texts == ["text 7", "text 6", "text 5", "text 4", "text 3"]


@pytest.mark.parametrize("empty_text", ["", "   ", "\n\t"])
def test_empty_text_is_refused(clipboard_store, empty_text):
    with pytest.raises(ValueError):
        clipboard_store.add_entry(empty_text, "Mac")


def test_too_long_text_is_refused(clipboard_store):
    with pytest.raises(ValueError):
        clipboard_store.add_entry("x" * (MAX_TEXT_LENGTH_CHARACTERS + 1), "Mac")


def test_delete_removes_only_that_entry(clipboard_store):
    kept_entry = clipboard_store.add_entry("keep", "Mac")
    deleted_entry = clipboard_store.add_entry("delete", "Mac")
    assert clipboard_store.delete_entry(deleted_entry["id"]) is True
    assert [entry["id"] for entry in clipboard_store.list_entries()] == [kept_entry["id"]]


def test_deleting_unknown_entry_reports_false(clipboard_store):
    assert clipboard_store.delete_entry("no-such-id") is False


def test_entries_survive_a_restart(tmp_path):
    clipboard_path = tmp_path / "clipboard.json"
    ClipboardStore(clipboard_path, history_limit=5).add_entry("caf\u00e9 \u4f60\u597d", "iPad")
    reopened_store = ClipboardStore(clipboard_path, history_limit=5)
    assert reopened_store.list_entries()[0]["text"] == "caf\u00e9 \u4f60\u597d"


def test_broken_file_starts_an_empty_clipboard(tmp_path):
    clipboard_path = tmp_path / "clipboard.json"
    clipboard_path.write_text("{ this is not json", encoding="utf-8")
    assert ClipboardStore(clipboard_path, history_limit=5).list_entries() == []


def test_saved_file_is_valid_json(tmp_path):
    clipboard_path = tmp_path / "clipboard.json"
    ClipboardStore(clipboard_path, history_limit=5).add_entry("hello", "Mac")
    saved_entries = json.loads(clipboard_path.read_text(encoding="utf-8"))
    assert saved_entries[0]["text"] == "hello"
    assert not clipboard_path.with_suffix(".tmp").exists()
