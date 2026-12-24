"""
Tests for run_app.py, the file to run from the code editor.
Popen is replaced by a recorder, so no test opens a real LAN Share window.
"""

import subprocess

import pytest

import run_app


@pytest.fixture
def started_commands(monkeypatch):
    """Every command that run_app.py tried to start."""
    recorded = []
    monkeypatch.setattr(subprocess, "Popen", lambda command, **options: recorded.append(command))
    return recorded


def test_app_starts_with_the_python_of_this_project(started_commands, monkeypatch, tmp_path):
    project_python = tmp_path / "pythonw.exe"
    project_python.touch()
    monkeypatch.setattr(run_app, "APP_PYTHON_PATH", project_python)
    run_app.start_app()
    assert started_commands == [[str(project_python), str(run_app.MAIN_SCRIPT_PATH)]]


def test_main_script_exists():
    assert run_app.MAIN_SCRIPT_PATH.is_file()


def test_missing_setup_explains_what_to_do(started_commands, monkeypatch, tmp_path):
    monkeypatch.setattr(run_app, "APP_PYTHON_PATH", tmp_path / "missing.exe")
    with pytest.raises(SystemExit) as stop_reason:
        run_app.start_app()
    assert "setup.bat" in str(stop_reason.value)
    assert started_commands == []
