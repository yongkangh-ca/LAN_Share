"""
The shared clipboard: a list of texts that any logged-in device can add or delete.

The list is saved in "data/clipboard.json", so it is still there after a restart.
The newest text is first. web_app.py makes one ClipboardStore and uses it in its routes.
"""

import json
import threading
import time
import uuid
from pathlib import Path

# One shared text may be at most this big. It stops one paste from filling the disk.
MAX_TEXT_LENGTH_CHARACTERS = 1_000_000


class ClipboardStore:
    def __init__(self, clipboard_file_path: Path, history_limit: int):
        self.clipboard_file_path = clipboard_file_path
        self.history_limit = history_limit
        # The web server answers several devices at the same time; the lock lets only one change the list at once.
        self.lock = threading.Lock()
        self.entries = self._read_entries_from_disk()

    def list_entries(self) -> list[dict]:
        with self.lock:
            return list(self.entries)

    def add_entry(self, text: str, sender_name: str) -> dict:
        if not text.strip():
            raise ValueError("The text is empty. Type or paste something first.")
        if len(text) > MAX_TEXT_LENGTH_CHARACTERS:
            raise ValueError("The text is too long. Share it as a file instead.")

        new_entry = {
            "id": uuid.uuid4().hex,
            "text": text,
            "createdAt": time.time(),
            "senderName": sender_name,
        }
        with self.lock:
            self.entries.insert(0, new_entry)
            del self.entries[self.history_limit:]
            self._write_entries_to_disk()
        return new_entry

    def delete_entry(self, entry_id: str) -> bool:
        with self.lock:
            remaining_entries = [entry for entry in self.entries if entry["id"] != entry_id]
            was_found = len(remaining_entries) != len(self.entries)
            if was_found:
                self.entries = remaining_entries
                self._write_entries_to_disk()
        return was_found

    def _read_entries_from_disk(self) -> list[dict]:
        if not self.clipboard_file_path.exists():
            return []
        try:
            return json.loads(self.clipboard_file_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A broken file should not stop the app; we start with an empty clipboard.
            return []

    def _write_entries_to_disk(self) -> None:
        self.clipboard_file_path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a new file first, then swap it in, so a crash never leaves half a file.
        temporary_path = self.clipboard_file_path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(self.entries, ensure_ascii=False), encoding="utf-8")
        temporary_path.replace(self.clipboard_file_path)
