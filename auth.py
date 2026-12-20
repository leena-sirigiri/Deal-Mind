"""Authentication helpers: password hashing and session decorators."""

from functools import wraps
from flask import jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from backend.db import get_db, row_to_dict


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-SHA256."""
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against its stored hash."""
    return check_password_hash(password_hash, password)


def get_current_user() -> dict | None:
    """Fetch the currently authenticated user from the session."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    row = db.execute(
        "SELECT id, full_name, email, company, role, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return row_to_dict(row)


def login_required(view):
    """Protect page and API routes from unauthenticated access."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("pages.login_page"))
        return view(*args, **kwargs)

    return wrapped
