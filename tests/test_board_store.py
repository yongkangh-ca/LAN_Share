"""
Tests for app/board_store.py: the one shared text, saving it, and save conflicts.
"""

import json

import pytest

from board_store import MAX_TEXT_LENGTH_CHARACTERS, BoardStore, SaveConflictError


def test_new_board_is_empty(board_store):
    board = board_store.get_board()
    assert board["text"] == ""
    assert board["version"] == 0
    assert board["updatedBy"] is None


def test_save_replaces_the_text(board_store):
    board_store.save_text("first", base_version=0, editor_name="iPhone")
    saved_board = board_store.save_text("second", base_version=1, editor_name="Windows PC")
    assert saved_board["text"] == "second"
    assert saved_board["version"] == 2
    assert saved_board["updatedBy"] == "Windows PC"
    assert saved_board["updatedAt"] is not None
    assert board_store.get_board() == saved_board


def test_empty_text_can_be_saved_to_clear_the_board(board_store):
    board_store.save_text("something", base_version=0, editor_name="Mac")
    assert board_store.save_text("", base_version=1, editor_name="Mac")["text"] == ""


def test_save_from_an_old_version_is_refused(board_store):
    board_store.save_text("from the phone", base_version=0, editor_name="iPhone")
    # The computer started editing at version 0, before the phone saved.
    with pytest.raises(SaveConflictError):
        board_store.save_text("from the computer", base_version=0, editor_name="Windows PC")
    assert board_store.get_board()["text"] == "from the phone"


def test_too_long_text_is_refused(board_store):
    with pytest.raises(ValueError):
        board_store.save_text("x" * (MAX_TEXT_LENGTH_CHARACTERS + 1), base_version=0, editor_name="Mac")


def test_board_survives_a_restart(tmp_path):
    board_path = tmp_path / "board.json"
    BoardStore(board_path).save_text("caf\u00e9 \u4f60\u597d", base_version=0, editor_name="iPad")
    reopened_board = BoardStore(board_path).get_board()
    assert reopened_board["text"] == "caf\u00e9 \u4f60\u597d"
    assert reopened_board["version"] == 1


def test_broken_file_starts_an_empty_board(tmp_path):
    board_path = tmp_path / "board.json"
    board_path.write_text("{ this is not json", encoding="utf-8")
    assert BoardStore(board_path).get_board()["text"] == ""


def test_saved_file_is_valid_json(tmp_path):
    board_path = tmp_path / "board.json"
    BoardStore(board_path).save_text("hello", base_version=0, editor_name="Mac")
    assert json.loads(board_path.read_text(encoding="utf-8"))["text"] == "hello"
    assert not board_path.with_suffix(".tmp").exists()
