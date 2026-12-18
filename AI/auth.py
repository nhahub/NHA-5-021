import base64
import hashlib
import hmac
import secrets
import uuid

from .database import get_connection, is_integrity_error, uses_app_identity, app_cursor
from .web_accounts import authenticate, api_profile


class DuplicateEmailError(Exception):
    pass


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        600_000,
    )
    salt_text = base64.b64encode(salt).decode("ascii")
    digest_text = base64.b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256$600000${salt_text}${digest_text}"


def verify_password(password, encoded_hash):
    if not isinstance(password, str) or not isinstance(encoded_hash, str):
        return False

    try:
        algorithm, rounds, salt_text, digest_text = encoded_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False

        rounds = int(rounds)
        if not 100_000 <= rounds <= 1_000_000:
            return False

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            rounds,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeEncodeError):
        return False


def register_user(full_name, email, password):
    if not all(isinstance(value, str) for value in (full_name, email, password)):
        raise ValueError("Name, email, and password must be text.")

    full_name = " ".join(full_name.split())
    email = email.strip().casefold()

    if not full_name or len(full_name) > 200:
        raise ValueError("Enter a valid name.")
    if (
        len(email) > 254
        or email.count("@") != 1
        or any(ch.isspace() for ch in email)
    ):
        raise ValueError("Enter a valid email address.")
    if len(password) < 12 or len(password) > 128:
        raise ValueError("Password must be between 12 and 128 characters.")

    if uses_app_identity():
        try:
            with app_cursor() as cursor:
                _, payload, _ = authenticate(cursor, {"name": full_name, "email": email, "password": password, "role": "explorer"}, True, browser=False)
                return payload["user"]
        except Exception as exc:
            if is_integrity_error(exc) and any(f"({code})" in str(exc) for code in (2601, 2627)):
                raise DuplicateEmailError from exc
            raise

    user_id = str(uuid.uuid4())
    password_hash = hash_password(password)
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO auth.Users
                (user_id, full_name, email, password_hash, role, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            user_id,
            full_name,
            email,
            password_hash,
            "Explorer",
        )
        connection.commit()
        return {
            "user_id": user_id,
            "full_name": full_name,
            "email": email,
            "role": "Explorer",
        }
    except Exception as exc:
        connection.rollback()
        if is_integrity_error(exc):
            raise DuplicateEmailError from exc
        raise
    finally:
        connection.close()


def login_user(email, password, code=None):
    if not isinstance(email, str) or not isinstance(password, str):
        return None

    email = email.strip().casefold()
    if not email or not password or len(password) > 128:
        return None

    if uses_app_identity():
        with app_cursor() as cursor:
            status, result, _ = authenticate(cursor, {"email": email, "password": password, "code": code}, False, browser=False)
            return result if status == 200 else None

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT user_id, full_name, email, password_hash, role, is_active
            FROM auth.Users
            WHERE email = ?
            """,
            email,
        )
        row = cursor.fetchone()

        if row is None or not row.is_active:
            return None
        if not verify_password(password, row.password_hash):
            return None

        session_id = str(uuid.uuid4())
        session_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()

        cursor.execute(
            """
            INSERT INTO auth.UserSessions
                (session_id, user_id, token_hash, created_at, expires_at, revoked_at)
            VALUES (?, ?, ?, SYSUTCDATETIME(),
                    DATEADD(HOUR, 12, SYSUTCDATETIME()), NULL)
            """,
            session_id,
            row.user_id,
            token_hash,
        )
        cursor.execute(
            """
            UPDATE auth.Users
            SET last_login_at = SYSUTCDATETIME()
            WHERE user_id = ?
            """,
            row.user_id,
        )
        connection.commit()

        return {
            "user": {
                "user_id": str(row.user_id),
                "full_name": row.full_name,
                "email": row.email,
                "role": row.role,
            },
            "session_token": session_token,
            "expires_in_seconds": 43200,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_user_for_token(session_token):
    if not isinstance(session_token, str) or not session_token:
        return None

    token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()
    if uses_app_identity():
        with app_cursor() as cursor:
            row = cursor.execute("EXEC auth.WebSession ?", token_hash).fetchone()
            return api_profile(row) if row else None
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT u.user_id, u.full_name, u.email, u.role
            FROM auth.UserSessions AS s
            JOIN auth.Users AS u ON u.user_id = s.user_id
            WHERE s.token_hash = ?
              AND s.revoked_at IS NULL
              AND s.expires_at > SYSUTCDATETIME()
              AND u.is_active = 1
            """,
            token_hash,
        )
        row = cursor.fetchone()
        if row is None:
            return None

        return {
            "user_id": str(row.user_id),
            "full_name": row.full_name,
            "email": row.email,
            "role": row.role,
        }
    finally:
        connection.close()


def logout_user(session_token):
    if not isinstance(session_token, str) or not session_token:
        return False

    token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()
    if uses_app_identity():
        with app_cursor() as cursor:
            return bool(cursor.execute("EXEC auth.CloseWebSession ?", token_hash).fetchval())
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE auth.UserSessions
            SET revoked_at = SYSUTCDATETIME()
            WHERE token_hash = ? AND revoked_at IS NULL
            """,
            token_hash,
        )
        connection.commit()
        return cursor.rowcount > 0
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

DEFAULT_PREFERENCES = {
    "audio_muted": False,
    "audio_volume": 70,
    "high_contrast": False,
    "reduced_motion": False,
    "color_palette": "default",
    "text_scale": 1.0,
}


def _preferences_dict(row):
    if row is None:
        return {**DEFAULT_PREFERENCES, "updated_at": None}

    return {
        "audio_muted": bool(row.audio_muted),
        "audio_volume": int(row.audio_volume),
        "high_contrast": bool(row.high_contrast),
        "reduced_motion": bool(row.reduced_motion),
        "color_palette": row.color_palette,
        "text_scale": float(row.text_scale),
        "updated_at": row.updated_at.isoformat() + "Z"
        if row.updated_at
        else None,
    }


def get_user_preferences(user_id):
    if uses_app_identity():
        with app_cursor() as cursor:
            return _preferences_dict(cursor.execute("EXEC auth.WebPreferences ?", user_id).fetchone())
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT audio_muted, audio_volume, high_contrast,
                   reduced_motion, color_palette, text_scale, updated_at
            FROM auth.UserPreferences
            WHERE user_id = ?
            """,
            user_id,
        )
        return _preferences_dict(cursor.fetchone())
    finally:
        connection.close()


def update_user_preferences(user_id, updates):
    if not isinstance(updates, dict) or not updates:
        raise ValueError("Provide at least one preference to update.")

    allowed = {
        "audio_muted",
        "audio_volume",
        "high_contrast",
        "reduced_motion",
        "color_palette",
        "text_scale",
    }
    unknown = set(updates) - allowed
    if unknown:
        raise ValueError("Unknown preference field.")

    for field in ("audio_muted", "high_contrast", "reduced_motion"):
        if field in updates and type(updates[field]) is not bool:
            raise ValueError(f"{field} must be true or false.")

    if "audio_volume" in updates:
        value = updates["audio_volume"]
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError("audio_volume must be an integer from 0 to 100.")

    if "color_palette" in updates:
        value = updates["color_palette"]
        if not isinstance(value, str) or not value.strip() or len(value) > 50:
            raise ValueError("Enter a valid color_palette.")

    if "text_scale" in updates:
        value = updates["text_scale"]
        if (
            type(value) not in (int, float)
            or not 0.50 <= value <= 3.00
        ):
            raise ValueError("text_scale must be between 0.50 and 3.00.")

    if uses_app_identity():
        with app_cursor() as cursor:
            values = [updates.get(key) for key in DEFAULT_PREFERENCES]
            return _preferences_dict(cursor.execute("EXEC auth.WebPreferences ?,1,?,?,?,?,?,?", user_id, *values).fetchone())
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT audio_muted, audio_volume, high_contrast,
                   reduced_motion, color_palette, text_scale, updated_at
            FROM auth.UserPreferences WITH (UPDLOCK, HOLDLOCK)
            WHERE user_id = ?
            """,
            user_id,
        )
        row = cursor.fetchone()

        preferences = _preferences_dict(row)
        preferences.update(updates)

        if row is None:
            cursor.execute(
                """
                INSERT INTO auth.UserPreferences
                    (user_id, audio_muted, audio_volume, high_contrast,
                     reduced_motion, color_palette, text_scale, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME())
                """,
                user_id,
                preferences["audio_muted"],
                preferences["audio_volume"],
                preferences["high_contrast"],
                preferences["reduced_motion"],
                preferences["color_palette"],
                preferences["text_scale"],
            )
        else:
            cursor.execute(
                """
                UPDATE auth.UserPreferences
                SET audio_muted = ?,
                    audio_volume = ?,
                    high_contrast = ?,
                    reduced_motion = ?,
                    color_palette = ?,
                    text_scale = ?,
                    updated_at = SYSUTCDATETIME()
                WHERE user_id = ?
                """,
                preferences["audio_muted"],
                preferences["audio_volume"],
                preferences["high_contrast"],
                preferences["reduced_motion"],
                preferences["color_palette"],
                preferences["text_scale"],
                user_id,
            )

        cursor.execute(
            """
            SELECT audio_muted, audio_volume, high_contrast,
                   reduced_motion, color_palette, text_scale, updated_at
            FROM auth.UserPreferences
            WHERE user_id = ?
            """,
            user_id,
        )
        saved = _preferences_dict(cursor.fetchone())
        connection.commit()
        return saved
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
