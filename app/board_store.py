"""
The shared board: one text that every logged-in device can read, edit and save.

It works like a message board on a wall: everyone sees the same text, and a
save replaces it. The text is kept in "data/board.json", so it is still there
after a restart. web_app.py makes one BoardStore and uses it in its routes.

Each save adds 1 to "version". A device sends the version it started editing
from; if someone else saved in the meantime, the versions differ and the save
is refused, so nobody overwrites another person's text without knowing it.
"""

import json
import threading
import time
from pathlib import Path

# The board may hold at most this many characters. It stops one paste from filling the disk.
MAX_TEXT_LENGTH_CHARACTERS = 1_000_000


class SaveConflictError(Exception):
    """Another device saved the board after this device loaded it."""


class BoardStore:
    def __init__(self, board_file_path: Path):
        self.board_file_path = board_file_path
        # The web server answers several devices at the same time; the lock lets only one save at once.
        self.lock = threading.Lock()
        self.board = self._read_board_from_disk()

    def get_board(self) -> dict:
        with self.lock:
            return dict(self.board)

    def save_text(self, text: str, base_version: int, editor_name: str) -> dict:
        """Saves the text and returns the new board. Raises SaveConflictError or ValueError."""
        if len(text) > MAX_TEXT_LENGTH_CHARACTERS:
            raise ValueError("The text is too long. Share it as a file instead.")
        with self.lock:
            if base_version != self.board["version"]:
                raise SaveConflictError()
            self.board = {
                "text": text,
                "version": self.board["version"] + 1,
                "updatedAt": time.time(),
                "updatedBy": editor_name,
            }
            self._write_board_to_disk()
            return dict(self.board)

    def _read_board_from_disk(self) -> dict:
        empty_board = {"text": "", "version": 0, "updatedAt": None, "updatedBy": None}
        if not self.board_file_path.exists():
            return empty_board
        try:
            saved_board = json.loads(self.board_file_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A broken file should not stop the app; we start with an empty board.
            return empty_board
        return {**empty_board, **saved_board}

    def _write_board_to_disk(self) -> None:
        self.board_file_path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a new file first, then swap it in, so a crash never leaves half a file.
        temporary_path = self.board_file_path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(self.board, ensure_ascii=False), encoding="utf-8")
        temporary_path.replace(self.board_file_path)
