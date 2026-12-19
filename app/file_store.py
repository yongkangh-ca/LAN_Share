"""
The shared files: saves uploads into the uploads folder, lists them and deletes them.

Files keep their own names, also names in other languages. We only remove
characters that Windows does not allow in file names, and we add " (1)", " (2)"
when a name is already taken. web_app.py makes one FileStore and uses it.
"""

import re
import threading
from pathlib import Path

# Windows does not allow these characters in file names; "/" and "\" could also leave the folder.
FORBIDDEN_NAME_CHARACTERS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# Windows keeps these names for devices, so "CON.txt" cannot be a normal file.
RESERVED_WINDOWS_NAMES = {"CON", "PRN", "AUX", "NUL"} | {f"COM{n}" for n in range(1, 10)} | {f"LPT{n}" for n in range(1, 10)}
MAX_FILE_NAME_LENGTH = 200
NAME_FOR_EMPTY_FILE_NAME = "file"
# An upload is saved under this extra ending until it is complete.
PARTIAL_UPLOAD_SUFFIX = ".part"


def make_safe_file_name(original_name: str) -> str:
    # Some browsers send the full path ("C:\Users\me\a.txt"); keep only the last part.
    base_name = re.split(r"[\\/]", original_name)[-1]
    safe_name = FORBIDDEN_NAME_CHARACTERS.sub("_", base_name)
    # Windows removes dots and spaces at the end of a name, which would change the name.
    safe_name = safe_name.strip().rstrip(". ")
    if not safe_name:
        safe_name = NAME_FOR_EMPTY_FILE_NAME
    if safe_name.split(".")[0].upper() in RESERVED_WINDOWS_NAMES:
        safe_name = "_" + safe_name
    if len(safe_name) > MAX_FILE_NAME_LENGTH:
        name_part, dot, extension = safe_name.rpartition(".")
        if dot and len(extension) < 20:
            safe_name = name_part[: MAX_FILE_NAME_LENGTH - len(extension) - 1] + "." + extension
        else:
            safe_name = safe_name[:MAX_FILE_NAME_LENGTH]
    return safe_name


class FileStore:
    def __init__(self, uploads_folder: Path):
        self.uploads_folder = uploads_folder
        self.uploads_folder.mkdir(parents=True, exist_ok=True)
        # Two uploads with the same name at once must not pick the same free name.
        self.lock = threading.Lock()

    def list_files(self) -> list[dict]:
        shared_files = []
        for path in self.uploads_folder.iterdir():
            # ".part" files are uploads that are still arriving.
            if not path.is_file() or path.name.endswith(PARTIAL_UPLOAD_SUFFIX):
                continue
            file_info = path.stat()
            shared_files.append({
                "name": path.name,
                "sizeInBytes": file_info.st_size,
                "modifiedAt": file_info.st_mtime,
            })
        shared_files.sort(key=lambda shared_file: shared_file["modifiedAt"], reverse=True)
        return shared_files

    def save_upload(self, uploaded_file) -> str:
        """Saves one Flask upload and returns the name it got."""
        with self.lock:
            final_path = self._find_free_path(make_safe_file_name(uploaded_file.filename or ""))
            partial_path = self._partial_path_for(final_path)
            # Create the ".part" file at once, so a second upload with the same name picks another name.
            partial_path.touch()
        try:
            uploaded_file.save(partial_path)
            # Only a complete file gets its real name, so nobody downloads half a file.
            partial_path.replace(final_path)
        except Exception:
            partial_path.unlink(missing_ok=True)
            raise
        return final_path.name

    def find_file(self, file_name: str) -> Path | None:
        """Returns the file's path, or None when the name is unknown or points outside the folder."""
        candidate_path = (self.uploads_folder / file_name).resolve()
        is_inside_folder = candidate_path.parent == self.uploads_folder
        is_unfinished_upload = candidate_path.name.endswith(PARTIAL_UPLOAD_SUFFIX)
        if not is_inside_folder or is_unfinished_upload or not candidate_path.is_file():
            return None
        return candidate_path

    def delete_file(self, file_name: str) -> bool:
        file_path = self.find_file(file_name)
        if file_path is None:
            return False
        file_path.unlink()
        return True

    @staticmethod
    def _partial_path_for(final_path: Path) -> Path:
        return final_path.with_name(final_path.name + PARTIAL_UPLOAD_SUFFIX)

    def _find_free_path(self, safe_name: str) -> Path:
        candidate_path = self.uploads_folder / safe_name
        copy_number = 1
        while candidate_path.exists() or self._partial_path_for(candidate_path).exists():
            candidate_path = self.uploads_folder / f"{Path(safe_name).stem} ({copy_number}){Path(safe_name).suffix}"
            copy_number += 1
        return candidate_path
