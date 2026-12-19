"""
Login rules: checks the password and decides if a device is still logged in.

There are two kinds of login:
  - Other devices type the password from config.toml. We save the login time
    in a signed cookie (Flask's "session"). The cookie is signed with a secret
    key, so a device cannot change the time itself. While the login time is less
    than "login_valid_minutes" ago, the device does not need the password again.
  - The desktop window on this computer (main.py) logs in with a secret
    "desktop token" instead. It is the owner, so its login does not end.
web_app.py uses these functions in its routes.
"""

import hmac
import secrets
import time
from pathlib import Path

SESSION_KEY_LOGGED_IN_AT = "logged_in_at"
SESSION_KEY_IS_OWNER = "is_owner"
SECRET_KEY_LENGTH_BYTES = 32
SECONDS_PER_MINUTE = 60
# Waiting a little after a wrong password makes guessing many passwords slow.
WRONG_PASSWORD_DELAY_SECONDS = 1


def load_or_create_secret_key(secret_key_path: Path) -> bytes:
    """Keep the same key between restarts, so devices stay logged in after a restart."""
    if secret_key_path.exists():
        return secret_key_path.read_bytes()
    secret_key_path.parent.mkdir(parents=True, exist_ok=True)
    new_secret_key = secrets.token_bytes(SECRET_KEY_LENGTH_BYTES)
    secret_key_path.write_bytes(new_secret_key)
    return new_secret_key


def create_desktop_token() -> str:
    """A new random token each time the app starts; only the desktop window knows it."""
    return secrets.token_urlsafe(SECRET_KEY_LENGTH_BYTES)


def is_secret_correct(typed_secret: str, expected_secret: str) -> bool:
    # compare_digest takes the same time for every wrong guess, so timing tells nothing.
    return hmac.compare_digest(typed_secret.encode("utf-8"), expected_secret.encode("utf-8"))


def is_password_correct(typed_password: str, expected_password: str) -> bool:
    is_correct = is_secret_correct(typed_password, expected_password)
    if not is_correct:
        time.sleep(WRONG_PASSWORD_DELAY_SECONDS)
    return is_correct


def mark_logged_in(session) -> None:
    session[SESSION_KEY_LOGGED_IN_AT] = time.time()
    # "permanent" keeps the cookie after the browser closes; our own time check still ends it.
    session.permanent = True


def mark_owner_logged_in(session) -> None:
    session[SESSION_KEY_IS_OWNER] = True
    # Not "permanent": the cookie ends when the desktop window closes.
    session.permanent = False


def log_out(session) -> None:
    session.pop(SESSION_KEY_LOGGED_IN_AT, None)
    session.pop(SESSION_KEY_IS_OWNER, None)


def is_owner(session) -> bool:
    return bool(session.get(SESSION_KEY_IS_OWNER))


def get_login_seconds_left(session, login_valid_minutes: float) -> float:
    """Returns 0 when the device is not logged in with the password, or its login is too old."""
    logged_in_at = session.get(SESSION_KEY_LOGGED_IN_AT)
    if logged_in_at is None:
        return 0
    seconds_since_login = time.time() - float(logged_in_at)
    seconds_left = login_valid_minutes * SECONDS_PER_MINUTE - seconds_since_login
    return max(seconds_left, 0)


def is_logged_in(session, login_valid_minutes: float) -> bool:
    return is_owner(session) or get_login_seconds_left(session, login_valid_minutes) > 0
