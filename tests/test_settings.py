"""
Tests for app/settings.py: reading config.toml, default values, and clear errors.
Each test writes its own config file in a temporary folder.
"""

import pytest

import settings

TEMPLATE_PATH = settings.PROJECT_FOLDER / "config.example.toml"


@pytest.fixture
def write_config(tmp_path, monkeypatch):
    """Returns a function that writes a config.toml and points settings.py at it."""
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr(settings, "CONFIG_PATH", config_path)
    monkeypatch.setattr(settings, "PROJECT_FOLDER", tmp_path)

    def write(config_text: str):
        config_path.write_text(config_text, encoding="utf-8")

    return write


def test_all_settings_are_read(write_config, tmp_path):
    write_config(
        'password = "abc"\n'
        "login_valid_minutes = 30\n"
        "port = 9000\n"
        "max_upload_size_mb = 10\n"
        'uploads_folder = "shared"\n'
    )
    loaded = settings.load_settings()
    assert loaded.password == "abc"
    assert loaded.login_valid_minutes == 30
    assert loaded.port == 9000
    assert loaded.max_upload_size_mb == 10
    assert loaded.uploads_folder == (tmp_path / "shared").resolve()


def test_missing_settings_use_defaults(write_config):
    write_config('password = "abc"\n')
    loaded = settings.load_settings()
    assert loaded.login_valid_minutes == settings.DEFAULT_LOGIN_VALID_MINUTES
    assert loaded.port == settings.DEFAULT_PORT


def test_absolute_uploads_folder_is_kept(write_config, tmp_path):
    other_folder = tmp_path / "elsewhere"
    write_config(f'password = "abc"\nuploads_folder = \'{other_folder}\'\n')
    assert settings.load_settings().uploads_folder == other_folder.resolve()


@pytest.mark.parametrize("config_text, expected_words", [
    ('port = 8765\n', "no password"),
    ('password = "   "\n', "no password"),
    ('password = "abc"\nlogin_valid_minutes = 0\n', "login_valid_minutes"),
    ('password = "abc\n', "mistake"),  # The closing quote is missing.
])
def test_bad_config_stops_with_a_clear_message(write_config, config_text, expected_words):
    write_config(config_text)
    with pytest.raises(SystemExit) as stop_reason:
        settings.load_settings()
    assert expected_words in str(stop_reason.value)


def test_missing_config_file_stops_with_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "CONFIG_PATH", tmp_path / "missing.toml")
    with pytest.raises(SystemExit) as stop_reason:
        settings.load_settings()
    assert "Cannot find" in str(stop_reason.value)


def test_config_template_needs_a_new_password(monkeypatch):
    """Everyone can read the password in config.example.toml, so the app must not start with it."""
    monkeypatch.setattr(settings, "CONFIG_PATH", TEMPLATE_PATH)
    with pytest.raises(SystemExit) as stop_reason:
        settings.load_settings()
    assert "Choose your own password" in str(stop_reason.value)


def test_config_template_works_with_a_new_password(write_config):
    """setup.bat copies config.example.toml to config.toml, so the rest of it must be valid."""
    template_text = TEMPLATE_PATH.read_text(encoding="utf-8")
    write_config(template_text.replace(settings.SHIPPED_PASSWORD, "my-own-password"))
    loaded = settings.load_settings()
    assert loaded.password == "my-own-password"
    assert loaded.login_valid_minutes == settings.DEFAULT_LOGIN_VALID_MINUTES
