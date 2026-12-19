"""
Shared test helpers ("fixtures") for all test files in tests/.

pytest finds this file by its name. A test asks for a fixture by naming it as
a parameter, for example "def test_x(client):". Every fixture here works in a
new temporary folder, so tests never touch the real data/ folder or config.toml.
"""

from pathlib import Path

import pytest

import auth
import web_app
from clipboard_store import ClipboardStore
from file_store import FileStore
from settings import Settings

TEST_PASSWORD = "test-password"
TEST_DESKTOP_TOKEN = "test-desktop-token"
TEST_LOGIN_VALID_MINUTES = 15
TEST_MAX_UPLOAD_SIZE_MB = 1


@pytest.fixture(autouse=True)
def no_wrong_password_delay(monkeypatch):
    """A wrong password waits 1 second in the real app; tests should not wait."""
    monkeypatch.setattr(auth, "WRONG_PASSWORD_DELAY_SECONDS", 0)


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        password=TEST_PASSWORD,
        login_valid_minutes=TEST_LOGIN_VALID_MINUTES,
        port=8765,
        max_upload_size_mb=TEST_MAX_UPLOAD_SIZE_MB,
        clipboard_history_limit=5,
        uploads_folder=tmp_path / "uploads",
    )


@pytest.fixture
def clipboard_store(tmp_path: Path) -> ClipboardStore:
    return ClipboardStore(tmp_path / "clipboard.json", history_limit=5)


@pytest.fixture
def file_store(test_settings: Settings) -> FileStore:
    return FileStore(test_settings.uploads_folder)


@pytest.fixture
def flask_app(tmp_path, monkeypatch, test_settings, clipboard_store, file_store):
    # The app keeps its cookie signing key in DATA_FOLDER; use the temporary folder instead.
    monkeypatch.setattr(web_app, "DATA_FOLDER", tmp_path)
    app = web_app.create_app(test_settings, clipboard_store, file_store, TEST_DESKTOP_TOKEN)
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(flask_app):
    """A pretend browser that is not logged in."""
    return flask_app.test_client()


@pytest.fixture
def logged_in_client(client):
    """A pretend browser on another device, logged in with the password."""
    client.post("/login", data={"password": TEST_PASSWORD})
    return client


@pytest.fixture
def owner_client(client):
    """The desktop window on the sharing computer, logged in with the desktop token."""
    client.get(f"/desktop-login?token={TEST_DESKTOP_TOKEN}")
    return client
