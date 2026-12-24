"""
Reads the app settings from "config.toml" in the project folder.

main.py calls load_settings() once at start. The other files get the
finished Settings object, so only this file knows about the config file.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_FOLDER / "config.toml"
# Files the app writes itself: the shared board and the cookie signing key.
DATA_FOLDER = PROJECT_FOLDER / "data"

DEFAULT_PORT = 8765
DEFAULT_LOGIN_VALID_MINUTES = 15
DEFAULT_MAX_UPLOAD_SIZE_MB = 4096
DEFAULT_UPLOADS_FOLDER = "data/uploads"
# The password in config.example.toml. Everyone can read it there, so the app refuses to start with it.
SHIPPED_PASSWORD = "change-me"


@dataclass(frozen=True)
class Settings:
    password: str
    login_valid_minutes: float
    port: int
    max_upload_size_mb: int
    uploads_folder: Path


def load_settings() -> Settings:
    if not CONFIG_PATH.exists():
        raise SystemExit(
            f"Cannot find {CONFIG_PATH}. Run setup.bat (it makes config.toml from "
            "config.example.toml), or copy config.example.toml to config.toml, then start again."
        )

    try:
        # tomllib needs the file opened in binary mode.
        with open(CONFIG_PATH, "rb") as config_file:
            raw_config = tomllib.load(config_file)
    except tomllib.TOMLDecodeError as error:
        raise SystemExit(f"config.toml has a mistake: {error}. Fix the file, then start again.")

    password = str(raw_config.get("password", "")).strip()
    if not password:
        raise SystemExit('config.toml has no password. Add a line like: password = "my-secret", then start again.')

    if password == SHIPPED_PASSWORD:
        raise SystemExit(
            f"Choose your own password first: open {CONFIG_PATH}, change "
            f'password = "{SHIPPED_PASSWORD}" to a password of your own, save the file, then start LAN Share again.'
        )

    login_valid_minutes = float(raw_config.get("login_valid_minutes", DEFAULT_LOGIN_VALID_MINUTES))
    if login_valid_minutes <= 0:
        raise SystemExit("login_valid_minutes in config.toml must be more than 0. Fix it, then start again.")

    uploads_folder = Path(raw_config.get("uploads_folder", DEFAULT_UPLOADS_FOLDER))
    if not uploads_folder.is_absolute():
        uploads_folder = PROJECT_FOLDER / uploads_folder

    return Settings(
        password=password,
        login_valid_minutes=login_valid_minutes,
        port=int(raw_config.get("port", DEFAULT_PORT)),
        max_upload_size_mb=int(raw_config.get("max_upload_size_mb", DEFAULT_MAX_UPLOAD_SIZE_MB)),
        uploads_folder=uploads_folder.resolve(),
    )
