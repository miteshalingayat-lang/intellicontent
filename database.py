"""SQLite helpers for IntelliContent (users + content library)."""
import os
import sqlite3
from datetime import datetime
from pathlib import Path


def _default_db_path():
    custom = os.getenv("DATABASE_PATH", "").strip()
    if custom:
        return Path(custom)
    if os.getenv("VERCEL"):  # Vercel's filesystem is read-only except /tmp
        return Path("/tmp/intellicontent.db")
    return Path(__file__).with_name("intellicontent.db")


DB_PATH = _default_db_path()
ENHANCED_TYPE = "Enhanced Content"


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def init_db():
    conn = _connect()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contents (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER,
                title        TEXT NOT NULL,
                content      TEXT NOT NULL,
                content_type TEXT NOT NULL,
                created_at   TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        # Upgrade older databases that were created before login was added.
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(contents)")]
        if "user_id" not in columns:
            conn.execute("ALTER TABLE contents ADD COLUMN user_id INTEGER")
        conn.commit()
    finally:
        conn.close()


# ----------------------------------------------------------------- users
def create_user(name, email, password_hash):
    """Returns the new user id, or None if the email is already registered."""
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (name, email, password_hash, _now()),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user_by_email(email):
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_by_id(user_id):
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# --------------------------------------------------------------- contents
def add_content(user_id, title, content, content_type):
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO contents (user_id, title, content, content_type, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, title, content, content_type, _now()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_contents(user_id, limit=None):
    sql = "SELECT id, title, content, content_type, created_at FROM contents WHERE user_id = ? ORDER BY id DESC"
    params = [user_id]
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    conn = _connect()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def delete_content(user_id, content_id):
    conn = _connect()
    try:
        cur = conn.execute("DELETE FROM contents WHERE id = ? AND user_id = ?", (content_id, user_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_stats(user_id):
    conn = _connect()
    try:
        total = conn.execute("SELECT COUNT(*) FROM contents WHERE user_id = ?", (user_id,)).fetchone()[0]
        enhanced = conn.execute(
            "SELECT COUNT(*) FROM contents WHERE user_id = ? AND content_type = ?", (user_id, ENHANCED_TYPE)
        ).fetchone()[0]
    finally:
        conn.close()
    return {"total": total, "enhanced": enhanced, "generated": total - enhanced}
