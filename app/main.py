"""
Starts LAN Share. The Desktop shortcut and start.bat run this file with pythonw.exe
(Python without a console window).

It reads config.toml (settings.py), starts the web server in the background
(background_server.py + web_app.py), and opens a desktop window that shows the
app. The window logs in by itself with a secret token, so this computer needs
no password. Closing the window stops sharing.
There is no console, so problems are shown in a message box and written to
data/lan_share.log.
"""

import ctypes
import logging
import sys
import winreg

import webview

import auth
from background_server import BackgroundServer
from clipboard_store import ClipboardStore
from desktop_bridge import DesktopBridge
from file_store import FileStore
from network_addresses import is_port_in_use
from settings import CONFIG_PATH, DATA_FOLDER, PROJECT_FOLDER, load_settings
from web_app import BYTES_PER_MEGABYTE, create_app

WINDOW_TITLE = "LAN Share"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 840
WINDOW_MIN_SIZE = (760, 560)
ICON_PATH = PROJECT_FOLDER / "assets" / "app.ico"
LOG_PATH = DATA_FOLDER / "lan_share.log"
# Windows groups taskbar buttons by this name. Without our own name, the app
# would share Python's taskbar button and show Python's icon.
WINDOWS_APP_ID = "LanShare.App"

# The same as --background in app/static/style.css, so the window does not flash while loading.
LIGHT_BACKGROUND_COLOR = "#f4f5f8"
DARK_BACKGROUND_COLOR = "#0e1015"
# Where Windows stores the "light or dark apps" choice (0 = dark, 1 = light).
THEME_REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
THEME_REGISTRY_VALUE = "AppsUseLightTheme"
# Window settings of the Windows "DWM" (the part of Windows that draws window frames).
DWM_USE_DARK_MODE = 20  # Dark title bar (Windows 10 version 20H1 and newer)
MESSAGE_BOX_ERROR_ICON = 0x10


def show_error_box(message: str) -> None:
    logging.error(message)
    ctypes.windll.user32.MessageBoxW(None, message, WINDOW_TITLE, MESSAGE_BOX_ERROR_ICON)


def is_windows_in_dark_mode() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, THEME_REGISTRY_KEY) as theme_key:
            uses_light_theme, _value_type = winreg.QueryValueEx(theme_key, THEME_REGISTRY_VALUE)
            return uses_light_theme == 0
    except OSError:
        return False


def make_title_bar_dark(window) -> None:
    """The page follows the Windows dark mode; the title bar should match it."""
    try:
        window_handle = window.native.Handle.ToInt32()
        is_dark = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            window_handle, DWM_USE_DARK_MODE, ctypes.byref(is_dark), ctypes.sizeof(is_dark)
        )
    except (AttributeError, OSError):
        pass  # A light title bar is only a matter of looks; the app still works.


def use_own_taskbar_button() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)
    except (AttributeError, OSError):
        pass  # An old Windows: the app still works with Python's button.


def open_window(server_port: int, desktop_token: str, bridge: DesktopBridge) -> None:
    is_dark = is_windows_in_dark_mode()
    window = webview.create_window(
        WINDOW_TITLE,
        url=f"http://127.0.0.1:{server_port}/desktop-login?token={desktop_token}",
        js_api=bridge,
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        min_size=WINDOW_MIN_SIZE,
        background_color=DARK_BACKGROUND_COLOR if is_dark else LIGHT_BACKGROUND_COLOR,
    )
    if is_dark:
        window.events.shown += lambda: make_title_bar_dark(window)
    # webview.start() returns only when the window is closed.
    webview.start(icon=str(ICON_PATH))


def run_app() -> None:
    settings = load_settings()
    if is_port_in_use(settings.port):
        show_error_box(
            f"LAN Share is already running, or another program uses port {settings.port}.\n\n"
            "Look for the LAN Share window in the taskbar. If it is not there, "
            "change port in config.toml and start again."
        )
        return

    clipboard_store = ClipboardStore(DATA_FOLDER / "clipboard.json", settings.clipboard_history_limit)
    file_store = FileStore(settings.uploads_folder)
    desktop_token = auth.create_desktop_token()
    app = create_app(settings, clipboard_store, file_store, desktop_token)

    server = BackgroundServer(app, settings.port, settings.max_upload_size_mb * BYTES_PER_MEGABYTE)
    server.start()
    try:
        open_window(settings.port, desktop_token, DesktopBridge(file_store, CONFIG_PATH))
    finally:
        server.stop()


def main() -> None:
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    use_own_taskbar_button()
    try:
        run_app()
    except SystemExit as stop_reason:
        # settings.py stops with a message that tells the user what to fix.
        if isinstance(stop_reason.code, str):
            show_error_box(stop_reason.code)
        sys.exit(1)
    except Exception:
        logging.exception("LAN Share stopped because of an error")
        show_error_box(f"LAN Share stopped because of an error. Details are in:\n{LOG_PATH}")
        sys.exit(1)


if __name__ == "__main__":
    main()
