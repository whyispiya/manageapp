import hashlib
from functools import wraps
from flask import session, redirect, url_for, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from db import query, execute

def verify_and_upgrade_password(user, password):
    stored = user["password_hash"] or ""
    # Modern Werkzeug hash.
    try:
        if check_password_hash(stored, password):
            return True
    except (ValueError, TypeError):
        pass
    # Backward compatibility with the old app's SHA-256 hashes.
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if stored == legacy:
        execute("UPDATE users SET password_hash=%s WHERE id=%s",
                (generate_password_hash(password), user["id"]))
        return True
    return False

def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = query(
        "SELECT id, username, email FROM users WHERE id=%s",
        (user_id,), one=True
    ) if user_id else None

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def current_user():
    return getattr(g, "user", None)
