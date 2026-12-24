"""
Starts LAN Share from the code editor: right-click this file and choose
"Run Python File in Terminal". It does the same as start.bat and the Desktop shortcut.

The editor may run this file with any Python on the computer, and that Python
does not have the packages LAN Share needs. So this file imports nothing from the
app. It only starts app/main.py with the Python in this project's ".venv" folder.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent
# pythonw.exe is Python without a console window; the app has its own window.
APP_PYTHON_PATH = PROJECT_FOLDER / ".venv" / "Scripts" / "pythonw.exe"
MAIN_SCRIPT_PATH = PROJECT_FOLDER / "app" / "main.py"


def start_app() -> None:
    if not APP_PYTHON_PATH.is_file():
        sys.exit("LAN Share is not set up yet. Double-click setup.bat first, then run this file again.")
    # Popen does not wait, so the terminal is free again at once.
    # DETACHED_PROCESS keeps LAN Share open when the editor's terminal closes.
    subprocess.Popen(
        [str(APP_PYTHON_PATH), str(MAIN_SCRIPT_PATH)],
        cwd=PROJECT_FOLDER,
        creationflags=subprocess.DETACHED_PROCESS,
    )
    print("LAN Share is starting. Its window opens in a moment. Close that window to stop sharing.")


if __name__ == "__main__":
    start_app()
