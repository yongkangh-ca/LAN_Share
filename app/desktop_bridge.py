"""
Lets the page in the desktop window do things that a web page cannot:
open the uploads folder, open a shared file with its program, and open config.toml.

main.py hands a DesktopBridge to pywebview. pywebview makes every public method
callable from JavaScript as window.pywebview.api.<method_name>(...). Only the
desktop window on this computer has window.pywebview; browsers on other devices do not.
Each method returns a short message for the page, or "" when all went well.
"""

import os
import subprocess
from pathlib import Path

from file_store import FileStore


class DesktopBridge:
    def __init__(self, file_store: FileStore, config_path: Path):
        # Names start with "_" so pywebview does not offer them to JavaScript.
        self._file_store = file_store
        self._config_path = config_path

    def open_uploads_folder(self) -> str:
        os.startfile(self._file_store.uploads_folder)
        return ""

    def open_file(self, file_name: str) -> str:
        file_path = self._file_store.find_file(file_name)
        if file_path is None:
            return "This file is gone. It was probably deleted on another device."
        try:
            # Opens the file with the program Windows uses for this file type.
            os.startfile(file_path)
        except OSError:
            return "Windows has no program for this file type. Use Show in folder instead."
        return ""

    def show_file_in_folder(self, file_name: str) -> str:
        file_path = self._file_store.find_file(file_name)
        if file_path is None:
            return "This file is gone. It was probably deleted on another device."
        # "/select," opens the folder with the file already selected.
        subprocess.Popen(["explorer", "/select,", str(file_path)])
        return ""

    def open_settings_file(self) -> str:
        # Opens config.toml in the program Windows uses for .toml files (often Notepad).
        try:
            os.startfile(self._config_path)
        except OSError:
            subprocess.Popen(["notepad", str(self._config_path)])
        return ""
