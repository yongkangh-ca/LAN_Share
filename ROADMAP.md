# Roadmap

What changed, when, and why. Newest first.

---

### 2026-12-24 18:59 · Get the project ready to be public

- **What:**
  - `LICENSE` (new): MIT.
  - `app/settings.py` refuses to start with the example password from `config.example.toml`.
  - `.gitattributes` (new) gives `.bat` and `.ps1` files Windows line ends, also in GitHub's ZIP download.
  - `README.md` has two pictures and a Security section. `tools/take_screenshots.py` (new) takes the
    pictures with example data; it shares `tools/edge_browser.py` with the phone layout test.
  - `run_app.py` (new) starts LAN Share from a code editor, with the Python in `.venv`.
- **Why:** The user wants to publish the project. Everyone can read the example password, so using it
  is not safe. Left out on purpose: encryption (HTTPS) and locking after many wrong passwords;
  the README says so. `run_app.py` is there because the user wanted to start the app with a right-click.

### 2026-12-22 20:59 · Keep long file names on the phone screen

- **What:** Layout fixes in `app/static/style.css`: a long file name now ends in "...", messages may
  use the full screen width and break long names, and the board's Save button stays inside its box.
  New `tests/test_phone_layout.py` opens the real page in headless Microsoft Edge at phone width and
  measures it (skipped when Edge is not installed).
- **Why:** The user saw a broken page on the phone after uploading a file with a long name. The name
  is a button, and a button is as wide as its text, so it pushed the page to over 1300 pixels wide.
  The Save button problem was found in the screenshot of the fix.

### 2026-12-19 19:25 · Turn the clipboard list into one shared board

- **What:** The clipboard (a list of shared texts with a Share button) is now one shared text board.
  - `app/board_store.py` (new) replaces `app/clipboard_store.py`: one text, saved in `data/board.json`,
    with a version number; `PUT /api/board` refuses a save made from an old version (HTTP 409).
  - `app/static/app.js`, `app/templates/index.html`, `app/static/style.css`: a large editable board
    with Save (Ctrl+S), Copy and Paste; the status shows who saved last, or "Unsaved changes".
    A newer version from another device never replaces unsaved typing; a notice offers to load it.
  - QR code now scales to fill its box and is centered (`svg_inline(omitsize=True)` in `app/web_app.py`).
  - `clipboard_history_limit` was removed from the settings.
  - Tests: `tests/test_board_store.py` (new), board tests in `tests/test_web_app.py`.
- **Why:** The user wanted one board, like a message board, with Save instead of Share; a list
  of separate messages was more than they needed. The QR code sat in the top-left corner of its box
  because the SVG had a fixed size. Old entries in `data/clipboard.json` are no longer shown
  (the file is left on disk).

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
