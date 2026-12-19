# Roadmap

What changed, when, and why. Newest first.

---

### 2026-12-19 19:13 · Share a clipboard and files on the local network

- **What:** First version of LAN Share.
  - `app/main.py` starts a waitress web server in the background (`app/background_server.py`)
    and opens a desktop window with pywebview. No console window; errors go to a message box
    and `data/lan_share.log`.
  - `app/web_app.py`: login page, shared clipboard API, file upload/download/delete API,
    share address with a QR code (segno).
  - `app/auth.py`: other devices log in with the password from `config.toml`; the login lasts
    `login_valid_minutes` (15). The desktop window logs in by itself with a random token that
    only works from this computer.
  - `app/static/`, `app/templates/`: redesigned page that follows light/dark mode and works on phones.
  - `scripts/make_icon.py` draws `assets/app.ico`; `scripts/create-shortcut.ps1` makes the
    Desktop shortcut; `setup.bat` installs everything into `.venv`.
  - `tests/`: 100 pytest tests for every module.
- **Why:** The user wanted to share text and files between their devices on the same network,
  with a password per device that is not needed again for 15 minutes (changeable in the config),
  and with all dependencies in `.venv`. A first version used a console window and a plain page;
  the user found it ugly and wanted a double-click desktop window, so that version was replaced.
  The tests found that Flask's own cookie age limit (then set to the login time) would have logged
  out the desktop window after 15 minutes; it is now 30 days, and `auth.py` alone ends password logins.
  `config.toml` holds the real password, so it is not in Git: `config.example.toml` is the
  template, and `setup.bat` copies it.
