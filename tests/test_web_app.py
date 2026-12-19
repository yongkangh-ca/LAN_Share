"""
Tests for app/web_app.py: the login pages and every API address, used through
Flask's test client (a pretend browser, see conftest.py).
"""

import io

import pytest

import auth
from conftest import TEST_DESKTOP_TOKEN, TEST_LOGIN_VALID_MINUTES, TEST_MAX_UPLOAD_SIZE_MB, TEST_PASSWORD

HTTP_OK = 200
HTTP_REDIRECT = 302
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409
HTTP_TOO_LARGE = 413
SECONDS_PER_MINUTE = 60
BYTES_PER_MEGABYTE = 1024 * 1024
IPHONE_USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"
# A device on the network, not this computer.
OTHER_DEVICE_ENVIRONMENT = {"REMOTE_ADDR": "192.168.1.50"}

PROTECTED_API_ADDRESSES = ["/api/session", "/api/share-info", "/api/board", "/api/files"]


def upload(client, *files):
    form = {"files": [(io.BytesIO(content), name) for name, content in files]}
    return client.post("/api/files", data=form, content_type="multipart/form-data")


# ----- Logging in -----

@pytest.mark.parametrize("address", PROTECTED_API_ADDRESSES)
def test_api_needs_login(client, address):
    assert client.get(address).status_code == HTTP_UNAUTHORIZED


def test_main_page_sends_visitor_to_login(client):
    response = client.get("/")
    assert response.status_code == HTTP_REDIRECT
    assert response.headers["Location"].endswith("/login")


def test_login_page_is_shown(client):
    response = client.get("/login")
    assert response.status_code == HTTP_OK
    assert b"password" in response.data


def test_wrong_password_is_refused(client):
    response = client.post("/login", data={"password": "wrong"})
    assert response.status_code == HTTP_UNAUTHORIZED
    assert b"Wrong password" in response.data
    assert client.get("/api/board").status_code == HTTP_UNAUTHORIZED


def test_right_password_opens_the_app(client):
    response = client.post("/login", data={"password": TEST_PASSWORD})
    assert response.status_code == HTTP_REDIRECT
    assert client.get("/").status_code == HTTP_OK
    assert client.get("/api/board").status_code == HTTP_OK


def test_password_login_reports_time_left(logged_in_client):
    session_info = logged_in_client.get("/api/session").get_json()
    assert session_info["isOwner"] is False
    assert 0 < session_info["secondsLeft"] <= TEST_LOGIN_VALID_MINUTES * SECONDS_PER_MINUTE


def test_password_login_ends_after_the_set_minutes(logged_in_client, monkeypatch):
    real_time = auth.time.time()
    monkeypatch.setattr(auth.time, "time", lambda: real_time + TEST_LOGIN_VALID_MINUTES * SECONDS_PER_MINUTE + 5)
    assert logged_in_client.get("/api/board").status_code == HTTP_UNAUTHORIZED
    assert logged_in_client.get("/").status_code == HTTP_REDIRECT


def test_log_out(logged_in_client):
    logged_in_client.post("/logout")
    assert logged_in_client.get("/api/board").status_code == HTTP_UNAUTHORIZED


def test_desktop_login_with_token(owner_client):
    session_info = owner_client.get("/api/session").get_json()
    assert session_info == {"isOwner": True, "secondsLeft": None}


def test_desktop_login_does_not_end_after_the_set_minutes(owner_client, monkeypatch):
    # The desktop window's cookie is never re-sent, so this also checks that
    # Flask's own cookie age limit is not the short login time.
    one_day_later = auth.time.time() + 24 * 60 * SECONDS_PER_MINUTE
    monkeypatch.setattr(auth.time, "time", lambda: one_day_later)
    assert owner_client.get("/api/board").status_code == HTTP_OK


def test_password_login_still_ends_a_day_later(logged_in_client, monkeypatch):
    one_day_later = auth.time.time() + 24 * 60 * SECONDS_PER_MINUTE
    monkeypatch.setattr(auth.time, "time", lambda: one_day_later)
    assert logged_in_client.get("/api/board").status_code == HTTP_UNAUTHORIZED


def test_desktop_login_with_wrong_token_is_refused(client):
    assert client.get("/desktop-login?token=guess").status_code == HTTP_FORBIDDEN
    assert client.get("/desktop-login").status_code == HTTP_FORBIDDEN


def test_desktop_login_from_another_device_is_refused(client):
    # Even the right token only works from this computer.
    response = client.get(f"/desktop-login?token={TEST_DESKTOP_TOKEN}", environ_base=OTHER_DEVICE_ENVIRONMENT)
    assert response.status_code == HTTP_FORBIDDEN


def test_share_info_has_qr_code(owner_client, monkeypatch):
    monkeypatch.setattr("web_app.find_local_ip_addresses", lambda: ["192.168.1.20", "10.0.0.5"])
    share_info = owner_client.get("/api/share-info").get_json()
    assert share_info["shareUrls"] == ["http://192.168.1.20:8765", "http://10.0.0.5:8765"]
    assert share_info["qrCodeSvg"].startswith("<svg")
    # A viewBox (not a fixed width) lets the page scale the code to fill its box.
    assert "viewBox" in share_info["qrCodeSvg"]
    assert "width=" not in share_info["qrCodeSvg"]


def test_share_info_without_network(owner_client, monkeypatch):
    monkeypatch.setattr("web_app.find_local_ip_addresses", lambda: [])
    share_info = owner_client.get("/api/share-info").get_json()
    assert share_info["shareUrls"] == []
    assert share_info["qrCodeSvg"] == ""


# ----- Shared board -----

def save_board(client, text, base_version, **request_options):
    return client.put("/api/board", json={"text": text, "baseVersion": base_version}, **request_options)


def test_save_and_read_the_board(logged_in_client):
    response = save_board(logged_in_client, "hello", 0, headers={"User-Agent": IPHONE_USER_AGENT})
    assert response.status_code == HTTP_OK
    board = logged_in_client.get("/api/board").get_json()
    assert board["text"] == "hello"
    assert board["version"] == 1
    assert board["updatedBy"] == "iPhone"


def test_owner_saves_as_this_computer(owner_client):
    save_board(owner_client, "from the desktop", 0)
    assert owner_client.get("/api/board").get_json()["updatedBy"] == "This computer"


def test_other_devices_see_the_saved_text(flask_app, logged_in_client, owner_client):
    save_board(owner_client, "for everyone", 0)
    phone = flask_app.test_client()
    phone.post("/login", data={"password": TEST_PASSWORD})
    assert phone.get("/api/board").get_json()["text"] == "for everyone"


def test_save_conflict_keeps_the_newer_text(logged_in_client):
    save_board(logged_in_client, "first save", 0)
    response = save_board(logged_in_client, "made from an old copy", 0)
    assert response.status_code == HTTP_CONFLICT
    answer = response.get_json()
    assert "Save again" in answer["error"]
    # The answer has the current board, so the page can save again on top of it.
    assert answer["board"]["text"] == "first save"
    assert answer["board"]["version"] == 1
    assert save_board(logged_in_client, "made from an old copy", 1).status_code == HTTP_OK


def test_save_without_version_is_refused(logged_in_client):
    response = logged_in_client.put("/api/board", json={"text": "no version"})
    assert response.status_code == HTTP_CONFLICT


def test_clearing_the_board(logged_in_client):
    save_board(logged_in_client, "something", 0)
    assert save_board(logged_in_client, "", 1).status_code == HTTP_OK
    assert logged_in_client.get("/api/board").get_json()["text"] == ""


# ----- Files -----

def test_upload_list_and_download(logged_in_client):
    response = upload(logged_in_client, ("a.txt", b"first"), ("\u6d4b\u8bd5.txt", b"second"))
    assert response.get_json()["savedNames"] == ["a.txt", "\u6d4b\u8bd5.txt"]

    listed_names = {shared_file["name"] for shared_file in logged_in_client.get("/api/files").get_json()["files"]}
    assert listed_names == {"a.txt", "\u6d4b\u8bd5.txt"}

    download = logged_in_client.get("/files/%E6%B5%8B%E8%AF%95.txt")
    assert download.status_code == HTTP_OK
    assert download.data == b"second"
    assert "attachment" in download.headers["Content-Disposition"]


def test_view_opens_file_in_the_browser(logged_in_client):
    upload(logged_in_client, ("photo.png", b"png"))
    response = logged_in_client.get("/files/photo.png?view=1")
    assert "attachment" not in response.headers.get("Content-Disposition", "")


def test_upload_without_files_gets_a_clear_error(logged_in_client):
    response = logged_in_client.post("/api/files", data={}, content_type="multipart/form-data")
    assert response.status_code == HTTP_BAD_REQUEST


def test_too_large_upload_is_refused(logged_in_client):
    too_big_content = b"x" * (TEST_MAX_UPLOAD_SIZE_MB * BYTES_PER_MEGABYTE + 1)
    response = upload(logged_in_client, ("big.bin", too_big_content))
    assert response.status_code == HTTP_TOO_LARGE
    assert "max_upload_size_mb" in response.get_json()["error"]


@pytest.mark.parametrize("sneaky_path", ["..%2Fboard.json", "..%5Cboard.json", "../board.json"])
def test_download_cannot_leave_the_uploads_folder(logged_in_client, sneaky_path):
    save_board(logged_in_client, "private", 0)
    assert logged_in_client.get(f"/files/{sneaky_path}").status_code == HTTP_NOT_FOUND


def test_download_needs_login(client, file_store):
    (file_store.uploads_folder / "secret.txt").write_text("private")
    assert client.get("/files/secret.txt").status_code == HTTP_REDIRECT


def test_delete_file(logged_in_client):
    upload(logged_in_client, ("old.txt", b"old"))
    assert logged_in_client.delete("/api/files/old.txt").status_code == HTTP_OK
    assert logged_in_client.get("/api/files").get_json()["files"] == []
    assert logged_in_client.delete("/api/files/old.txt").status_code == HTTP_NOT_FOUND
