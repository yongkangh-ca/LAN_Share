"""
Takes the two pictures in README.md: the desktop window and the page on a phone.

Run it again after the look of the app changes (it needs Microsoft Edge):
    .venv\\Scripts\\python.exe tools\\take_screenshots.py

It starts the real app on a free port with example texts and files in a
temporary folder, so the pictures never show your own files, password or address.
"""

import sys
import tempfile
import threading
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
# The app's files import each other by name, like when main.py runs.
sys.path.insert(0, str(PROJECT_FOLDER / "app"))

from flask import session
from waitress.server import create_server

import auth
import web_app
from board_store import BoardStore
from edge_browser import find_edge, run_hidden_edge
from file_store import FileStore
from settings import DEFAULT_LOGIN_VALID_MINUTES, DEFAULT_MAX_UPLOAD_SIZE_MB, DEFAULT_PORT, Settings

PICTURES_FOLDER = PROJECT_FOLDER / "docs"
EXAMPLE_ADDRESS = "192.168.1.20"
EXAMPLE_BOARD_TEXT = """Shopping list
- milk
- eggs
- coffee

Train to the airport: Friday 09:40, platform 3
https://example.com/tickets"""
BYTES_PER_KILOBYTE = 1024
EXAMPLE_FILE_SIZES_IN_KILOBYTES = {
    "Travel plan.pdf": 840,
    "Holiday video.mp4": 5200,
    "Road trip songs.zip": 3100,
}
PAGE_TIME_MILLISECONDS = 4000
# 2 screen dots for each page pixel, so the pictures stay sharp.
PICTURE_OPTIONS = ["--hide-scrollbars", "--force-device-scale-factor=2"]

# Edge cannot make its window as narrow as a phone, so the phone picture
# shows the page in a phone-sized frame.
PHONE_PAGE = """<!DOCTYPE html>
<body style="margin:0;height:100vh;display:grid;place-items:center;background:#dfe5f1">
<iframe src="/" style="width:390px;height:800px;border:8px solid #1a1e27;border-radius:36px"></iframe>"""


def create_example_app(example_folder: Path, desktop_token: str):
    # The app keeps its cookie signing key in DATA_FOLDER; do not use the real one.
    web_app.DATA_FOLDER = example_folder
    web_app.find_local_ip_addresses = lambda: [EXAMPLE_ADDRESS]

    settings = Settings(
        password="only-for-pictures",
        login_valid_minutes=DEFAULT_LOGIN_VALID_MINUTES,
        port=DEFAULT_PORT,
        max_upload_size_mb=DEFAULT_MAX_UPLOAD_SIZE_MB,
        uploads_folder=example_folder / "uploads",
    )
    board_store = BoardStore(example_folder / "board.json")
    board_store.save_text(EXAMPLE_BOARD_TEXT, base_version=0, editor_name="iPhone")
    file_store = FileStore(settings.uploads_folder)
    for file_name, size_in_kilobytes in EXAMPLE_FILE_SIZES_IN_KILOBYTES.items():
        (settings.uploads_folder / file_name).write_bytes(bytes(size_in_kilobytes * BYTES_PER_KILOBYTE))

    app = web_app.create_app(settings, board_store, file_store, desktop_token)

    @app.get("/phone-picture")
    def show_phone_page():
        auth.mark_logged_in(session)
        return PHONE_PAGE

    return app


def take_picture(url: str, picture_name: str, window_size: str, profile_folder: Path) -> None:
    picture_path = PICTURES_FOLDER / picture_name
    # Remove the old picture first, so an old one is never mistaken for a new one.
    picture_path.unlink(missing_ok=True)
    options = [*PICTURE_OPTIONS, f"--window-size={window_size}", f"--screenshot={picture_path}"]
    run_hidden_edge(url, profile_folder, PAGE_TIME_MILLISECONDS, options)
    if not picture_path.is_file():
        sys.exit(f"Edge did not make {picture_path}. Close other hidden Edge programs, then try again.")
    print(f"Saved {picture_path}")


def main() -> None:
    if find_edge() is None:
        sys.exit("Microsoft Edge is not installed. Install it, then run this tool again.")
    PICTURES_FOLDER.mkdir(exist_ok=True)
    # Edge may hold its profile files for a moment after it closes; that is no reason to fail.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary_folder:
        example_folder = Path(temporary_folder)
        desktop_token = auth.create_desktop_token()
        app = create_example_app(example_folder, desktop_token)
        # Port 0 asks Windows for any free port, so a running LAN Share is not disturbed.
        server = create_server(app, host="127.0.0.1", port=0)
        threading.Thread(target=server.run, daemon=True).start()
        app_url = f"http://127.0.0.1:{server.effective_port}"
        take_picture(f"{app_url}/desktop-login?token={desktop_token}", "desktop-window.png", "1200,760", example_folder / "edge-desktop")
        take_picture(f"{app_url}/phone-picture", "phone-page.png", "640,860", example_folder / "edge-phone")
        server.close()


if __name__ == "__main__":
    main()
