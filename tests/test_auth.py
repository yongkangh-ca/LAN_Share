"""
Tests for app/auth.py: the password check and how long a login lasts.
A plain dict stands in for Flask's session; FakeSession adds the "permanent" flag.
"""

import auth

LOGIN_VALID_MINUTES = 15
SECONDS_PER_MINUTE = 60


class FakeSession(dict):
    permanent = False


def test_correct_password_is_accepted():
    assert auth.is_password_correct("secret", "secret") is True


def test_wrong_password_is_refused():
    assert auth.is_password_correct("Secret", "secret") is False
    assert auth.is_password_correct("", "secret") is False


def test_new_login_lasts_the_full_time():
    session = FakeSession()
    auth.mark_logged_in(session)
    seconds_left = auth.get_login_seconds_left(session, LOGIN_VALID_MINUTES)
    assert LOGIN_VALID_MINUTES * SECONDS_PER_MINUTE - 2 < seconds_left <= LOGIN_VALID_MINUTES * SECONDS_PER_MINUTE
    assert session.permanent is True
    assert auth.is_logged_in(session, LOGIN_VALID_MINUTES)


def test_login_ends_after_the_set_minutes(monkeypatch):
    session = FakeSession()
    auth.mark_logged_in(session)
    login_time = session[auth.SESSION_KEY_LOGGED_IN_AT]
    one_second_too_late = login_time + LOGIN_VALID_MINUTES * SECONDS_PER_MINUTE + 1
    monkeypatch.setattr(auth.time, "time", lambda: one_second_too_late)
    assert auth.get_login_seconds_left(session, LOGIN_VALID_MINUTES) == 0
    assert not auth.is_logged_in(session, LOGIN_VALID_MINUTES)


def test_login_time_follows_the_setting(monkeypatch):
    session = FakeSession()
    auth.mark_logged_in(session)
    ten_minutes_later = session[auth.SESSION_KEY_LOGGED_IN_AT] + 10 * SECONDS_PER_MINUTE
    monkeypatch.setattr(auth.time, "time", lambda: ten_minutes_later)
    assert auth.is_logged_in(session, login_valid_minutes=15)
    assert not auth.is_logged_in(session, login_valid_minutes=5)


def test_empty_session_is_not_logged_in():
    assert auth.get_login_seconds_left({}, LOGIN_VALID_MINUTES) == 0
    assert not auth.is_logged_in({}, LOGIN_VALID_MINUTES)


def test_owner_login_does_not_end(monkeypatch):
    session = FakeSession()
    auth.mark_owner_logged_in(session)
    monkeypatch.setattr(auth.time, "time", lambda: 10 ** 12)  # Far in the future.
    assert auth.is_owner(session)
    assert auth.is_logged_in(session, LOGIN_VALID_MINUTES)
    # The owner cookie should end when the desktop window closes.
    assert session.permanent is False


def test_log_out_removes_both_kinds_of_login():
    session = FakeSession()
    auth.mark_logged_in(session)
    auth.mark_owner_logged_in(session)
    auth.log_out(session)
    assert not auth.is_logged_in(session, LOGIN_VALID_MINUTES)


def test_secret_key_is_kept_between_starts(tmp_path):
    key_path = tmp_path / "secret_key.bin"
    first_key = auth.load_or_create_secret_key(key_path)
    second_key = auth.load_or_create_secret_key(key_path)
    assert first_key == second_key
    assert len(first_key) == auth.SECRET_KEY_LENGTH_BYTES


def test_desktop_tokens_are_different_each_time():
    assert auth.create_desktop_token() != auth.create_desktop_token()
