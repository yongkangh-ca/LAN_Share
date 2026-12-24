# LAN Share

Share a text board and files between devices on the same network (phones, laptops, tablets).
This computer opens a LAN Share window; other devices only need a web browser.
It runs on Windows 10 and 11.

![The LAN Share window: the address with a QR code, the shared board and the shared files](docs/desktop-window.png)

<img src="docs/phone-page.png" alt="The same board and files on a phone" width="360">

## Start

1. Double-click `setup.bat` once. It installs Python and the packages into `.venv\` in this folder,
   makes `config.toml` from `config.example.toml`, and puts a **LAN Share** shortcut on the Desktop.
2. Open `config.toml` and change `password`. LAN Share does not start with the example password. (`config.toml` is not in Git, so your password stays on this computer.)
3. Double-click the Desktop shortcut (or `start.bat`). The LAN Share window opens.
   In a code editor, you can also right-click `run_app.py` and run it.
4. The first time, Windows Firewall asks if Python may use the network. Allow it for **private networks**.

Close the window to stop sharing.

## Use

- **On this computer**: the window logs in by itself. The top card shows the address and a QR code
  for other devices, and buttons to open the uploads folder and the settings.
- **On another device**: scan the QR code or type the address, then type the password.
  The login lasts `login_valid_minutes` (15 by default); after that the password is needed again.
- **Board**: one shared text, like a message board. Edit it on any device and press *Save* (or Ctrl+S);
  every device sees the new text. If someone else saved while you were typing, your text is kept
  and a notice offers their version; pressing *Save* again replaces theirs.
- **Files**: drop files anywhere in the window, or click the upload box.
- Lists update by themselves every 3 seconds.

## Settings (`config.toml`)

| Setting                   | Meaning                                                          |
|---------------------------|------------------------------------------------------------------|
| `password`                | The password other devices type to log in.                       |
| `login_valid_minutes`     | After a login, no password is needed for this many minutes (15). |
| `port`                    | The network port (8765).                                         |
| `max_upload_size_mb`      | Largest upload in MB.                                            |
| `uploads_folder`          | Where uploaded files are saved (`data/uploads`).                 |

Close and open LAN Share again after a change.

## Security

- The connection is plain HTTP, so it is not encrypted. Use LAN Share only on a network you trust
  (home or office), and never open its port to the internet.
- Use a long password. A wrong password only waits one second; nothing locks after many tries.
- Everyone who logs in can read, change and delete everything that is shared.

## Tests

Run the tests with `uv run pytest` (or `.venv\Scripts\python.exe -m pytest`).
They use temporary folders, so they never touch `data/` or `config.toml`.

## Files

- `run_app.py` - starts LAN Share from a code editor, with the Python in `.venv`.
- `app/main.py` - starts the server in the background and opens the desktop window.
- `app/background_server.py` - runs the web server (waitress) in a background thread.
- `app/web_app.py` - pages and API.
- `app/desktop_bridge.py` - lets the desktop window open files, folders and the settings.
- `app/settings.py` - reads `config.toml`.
- `app/auth.py` - password check, login time, and the desktop window's own login.
- `app/board_store.py`, `app/file_store.py` - keep the shared board text and the shared files.
- `app/network_addresses.py`, `app/device_names.py` - this computer's addresses, and names for devices.
- `app/templates/`, `app/static/` - the web pages (`icons.js` draws the icons, `app.js` runs the page).
- `assets/app.ico` - the app icon, drawn by `scripts/make_icon.py` (also makes `app/static/favicon.png`).
- `tests/` - the tests (pytest); `conftest.py` has the shared test helpers.
- `scripts/create-shortcut.ps1` - makes the Desktop shortcut again, for example after moving this folder.
- `data/` - the shared board (`board.json`), uploaded files, the key that signs login cookies, and `lan_share.log`
  (errors are written there, because the app has no console window).
- `tools/take_screenshots.py` - takes the pictures in `docs/` again, with example data:
  `.venv\Scripts\python.exe tools\take_screenshots.py`. `tools/edge_browser.py` helps it and the phone test.

## License

[MIT](LICENSE)
