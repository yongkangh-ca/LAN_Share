"""
The web pages and the API (the addresses the page's JavaScript calls).

create_app() builds the Flask app. main.py runs it in the background and
shows it in the desktop window; other devices open it in their browser.
  - /login, /logout, /desktop-login : logging in (rules are in auth.py)
  - /                               : the main page (templates/index.html + static/app.js)
  - /api/session, /api/share-info   : who is logged in, and the address to share
  - /api/board                      : the shared text board (stored by board_store.py)
  - /api/files, /files/...          : shared files (stored by file_store.py)
Every page and API address except the login pages needs a valid login.
"""

from datetime import timedelta
from functools import wraps

import segno
from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, session, url_for

import auth
from board_store import BoardStore, SaveConflictError
from device_names import THIS_COMPUTER_NAME, describe_device
from file_store import FileStore
from network_addresses import find_local_ip_addresses
from settings import DATA_FOLDER, Settings

BYTES_PER_MEGABYTE = 1024 * 1024
COOKIE_SIGNATURE_VALID_DAYS = 30
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409
HTTP_TOO_LARGE = 413
# Only a program on this computer may use the desktop login.
THIS_COMPUTER_ADDRESSES = {"127.0.0.1", "::1"}
# White border around the QR code, in QR squares. Scanners need some; the page's
# white box (style.css: .qr-code padding) adds a little more.
QR_CODE_BORDER_SQUARES = 2


def create_app(settings: Settings, board_store: BoardStore, file_store: FileStore, desktop_token: str) -> Flask:
    app = Flask(__name__)
    app.secret_key = auth.load_or_create_secret_key(DATA_FOLDER / "secret_key.bin")
    app.config["MAX_CONTENT_LENGTH"] = settings.max_upload_size_mb * BYTES_PER_MEGABYTE
    # Flask refuses any login cookie signed longer ago than this, also the desktop window's
    # cookie (which is never re-sent, so it keeps its first signature time). So this must be
    # long; the real time limit for password logins is checked by auth.py.
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=COOKIE_SIGNATURE_VALID_DAYS)
    # "Lax" stops other websites from sending requests with this cookie (protects against CSRF).
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True

    def is_logged_in() -> bool:
        return auth.is_logged_in(session, settings.login_valid_minutes)

    def page_needs_login(view_function):
        @wraps(view_function)
        def checked_view(*args, **kwargs):
            if not is_logged_in():
                return redirect(url_for("show_login_page"))
            return view_function(*args, **kwargs)
        return checked_view

    def api_needs_login(view_function):
        # The page's JavaScript sees the 401 answer and opens the login page.
        @wraps(view_function)
        def checked_view(*args, **kwargs):
            if not is_logged_in():
                return jsonify(error="Your login has ended. Type the password again."), HTTP_UNAUTHORIZED
            return view_function(*args, **kwargs)
        return checked_view

    # ----- Login pages -----

    @app.get("/login")
    def show_login_page():
        if is_logged_in():
            return redirect(url_for("show_main_page"))
        return render_template("login.html", error_message=None)

    @app.post("/login")
    def check_login():
        typed_password = request.form.get("password", "")
        if not auth.is_password_correct(typed_password, settings.password):
            return render_template("login.html", error_message="Wrong password. Try again."), HTTP_UNAUTHORIZED
        auth.mark_logged_in(session)
        return redirect(url_for("show_main_page"))

    @app.get("/desktop-login")
    def log_in_desktop_window():
        is_from_this_computer = request.remote_addr in THIS_COMPUTER_ADDRESSES
        typed_token = request.args.get("token", "")
        if not is_from_this_computer or not auth.is_secret_correct(typed_token, desktop_token):
            abort(HTTP_FORBIDDEN)
        auth.mark_owner_logged_in(session)
        return redirect(url_for("show_main_page"))

    @app.post("/logout")
    def log_out():
        auth.log_out(session)
        return redirect(url_for("show_login_page"))

    # ----- Main page and session -----

    @app.get("/")
    @page_needs_login
    def show_main_page():
        return render_template("index.html")

    @app.get("/api/session")
    @api_needs_login
    def get_session_info():
        is_owner = auth.is_owner(session)
        seconds_left = None if is_owner else auth.get_login_seconds_left(session, settings.login_valid_minutes)
        return jsonify(isOwner=is_owner, secondsLeft=seconds_left)

    @app.get("/api/share-info")
    @api_needs_login
    def get_share_info():
        addresses = find_local_ip_addresses()
        share_urls = [f"http://{address}:{settings.port}" for address in addresses]
        qr_code_svg = ""
        if share_urls:
            # "m" error correction still scans when the screen has a little glare.
            # "omitsize" writes a viewBox instead of a fixed size, so the page can scale
            # the picture to fit its box (a fixed size left it cut off in the corner).
            qr_code = segno.make(share_urls[0], error="m")
            qr_code_svg = qr_code.svg_inline(omitsize=True, border=QR_CODE_BORDER_SQUARES)
        return jsonify(
            shareUrls=share_urls,
            qrCodeSvg=qr_code_svg,
            loginValidMinutes=settings.login_valid_minutes,
            uploadsFolder=str(settings.uploads_folder),
        )

    # ----- Shared board -----

    def describe_this_device() -> str:
        if auth.is_owner(session):
            return THIS_COMPUTER_NAME
        return describe_device(request.headers.get("User-Agent", ""))

    @app.get("/api/board")
    @api_needs_login
    def get_board():
        return jsonify(board_store.get_board())

    @app.put("/api/board")
    @api_needs_login
    def save_board():
        request_body = request.get_json(silent=True) or {}
        try:
            base_version = int(request_body.get("baseVersion", -1))
            saved_board = board_store.save_text(str(request_body.get("text", "")), base_version, describe_this_device())
        except SaveConflictError:
            # The page keeps the user's text and shows what the other device saved.
            message = "Another device saved the board while you were editing. Your text is kept: press Save again to replace theirs."
            return jsonify(error=message, board=board_store.get_board()), HTTP_CONFLICT
        except ValueError as error:
            return jsonify(error=str(error)), HTTP_BAD_REQUEST
        return jsonify(saved_board)

    # ----- Shared files -----

    @app.get("/api/files")
    @api_needs_login
    def list_shared_files():
        return jsonify(files=file_store.list_files())

    @app.post("/api/files")
    @api_needs_login
    def upload_files():
        uploaded_files = [uploaded for uploaded in request.files.getlist("files") if uploaded.filename]
        if not uploaded_files:
            return jsonify(error="No file was sent. Choose a file first."), HTTP_BAD_REQUEST
        saved_names = [file_store.save_upload(uploaded) for uploaded in uploaded_files]
        return jsonify(savedNames=saved_names)

    @app.get("/files/<path:file_name>")
    @page_needs_login
    def download_file(file_name: str):
        file_path = file_store.find_file(file_name)
        if file_path is None:
            abort(HTTP_NOT_FOUND)
        # "?view=1" opens the file in the browser (pictures, PDF); without it the browser downloads it.
        wants_download = request.args.get("view") != "1"
        return send_file(file_path, as_attachment=wants_download, download_name=file_path.name)

    @app.delete("/api/files/<path:file_name>")
    @api_needs_login
    def delete_shared_file(file_name: str):
        if not file_store.delete_file(file_name):
            return jsonify(error="This file was already deleted."), HTTP_NOT_FOUND
        return jsonify(ok=True)

    @app.errorhandler(HTTP_TOO_LARGE)
    def answer_upload_too_large(_error):
        message = f"The upload is larger than {settings.max_upload_size_mb} MB. Change max_upload_size_mb in config.toml to allow it."
        return jsonify(error=message), HTTP_TOO_LARGE

    return app
