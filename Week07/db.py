"""SQLite persistence layer for Polyglot Forum, translation cache, and user vocabulary."""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "forum.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        120_000,
    ).hex()
    return digest, actual_salt


class ForumDatabase:
    """Thin SQLite wrapper managing forum content, auth, cache, and vocab."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = str(db_path)
        self.init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Create tables if they do not exist."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    target_lang TEXT NOT NULL DEFAULT 'vi',
                    default_percent INTEGER NOT NULL DEFAULT 30,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    author_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    src_lang TEXT NOT NULL DEFAULT 'en',
                    detect_confidence REAL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    post_id INTEGER NOT NULL,
                    user_id INTEGER,
                    author_name TEXT NOT NULL,
                    body TEXT NOT NULL,
                    src_lang TEXT NOT NULL DEFAULT 'en',
                    detect_confidence REAL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS translation_cache (
                    source_text TEXT NOT NULL,
                    src_lang TEXT NOT NULL,
                    dest_lang TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    pronunciation TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (source_text, src_lang, dest_lang)
                );

                CREATE TABLE IF NOT EXISTS vocab_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_key TEXT NOT NULL,
                    original_word TEXT NOT NULL,
                    translated_word TEXT NOT NULL,
                    src_lang TEXT NOT NULL,
                    dest_lang TEXT NOT NULL,
                    pronunciation TEXT NOT NULL DEFAULT '',
                    context_sentence TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE (user_key, original_word, src_lang, dest_lang)
                );
                """
            )

    # ---- Auth & Preferences ----

    def register_user(
        self,
        username: str,
        password: str,
        target_lang: str = "vi",
        default_percent: int = 30,
    ) -> dict:
        clean_name = username.strip()
        if len(clean_name) < 2 or len(password) < 4:
            raise ValueError("Username (>=2 chars) and password (>=4 chars) are required.")
        pw_hash, salt = _hash_password(password)
        now = _utc_now()
        with self._connect() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO users (username, password_hash, salt, target_lang, default_percent, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (clean_name, pw_hash, salt, target_lang, max(0, min(100, int(default_percent))), now),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("Username already exists.") from exc
            user_id = cur.lastrowid
            token = secrets.token_urlsafe(32)
            conn.execute(
                "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
                (token, user_id, now),
            )
            return {
                "token": token,
                "user": self._get_user_row(conn, user_id),
            }

    def authenticate_user(self, username: str, password: str) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?",
                (username.strip(),),
            ).fetchone()
            if not row:
                return None
            pw_hash, _ = _hash_password(password, row["salt"])
            if not secrets.compare_digest(pw_hash, row["password_hash"]):
                return None
            token = secrets.token_urlsafe(32)
            conn.execute(
                "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
                (token, row["id"], _utc_now()),
            )
            return {
                "token": token,
                "user": self._serialize_user(row),
            }

    def logout_token(self, token: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))

    def get_user_by_token(self, token: Optional[str]) -> Optional[dict]:
        if not token:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM users u
                JOIN sessions s ON s.user_id = u.id
                WHERE s.token = ?
                """,
                (token,),
            ).fetchone()
            return self._serialize_user(row) if row else None

    def update_user_preferences(
        self,
        user_id: int,
        target_lang: Optional[str] = None,
        default_percent: Optional[int] = None,
    ) -> Optional[dict]:
        with self._connect() as conn:
            current = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not current:
                return None
            new_lang = target_lang if target_lang else current["target_lang"]
            new_pct = (
                max(0, min(100, int(default_percent)))
                if default_percent is not None
                else current["default_percent"]
            )
            conn.execute(
                "UPDATE users SET target_lang = ?, default_percent = ? WHERE id = ?",
                (new_lang, new_pct, user_id),
            )
            return self._get_user_row(conn, user_id)

    def _get_user_row(self, conn: sqlite3.Connection, user_id: int) -> dict:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._serialize_user(row)

    @staticmethod
    def _serialize_user(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "username": row["username"],
            "target_lang": row["target_lang"],
            "default_percent": row["default_percent"],
            "created_at": row["created_at"],
        }

    # ---- Posts & Comments ----

    def count_posts(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM posts").fetchone()
            return int(row["cnt"])

    def list_posts(
        self,
        category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> list[dict]:
        query = """
            SELECT p.*, COUNT(c.id) AS comment_count
            FROM posts p
            LEFT JOIN comments c ON c.post_id = p.id
            WHERE 1=1
        """
        params: list = []
        if category and category != "All":
            query += " AND p.category = ?"
            params.append(category)
        if search and search.strip():
            like = f"%{search.strip()}%"
            query += " AND (p.title LIKE ? OR p.body LIKE ? OR p.author_name LIKE ?)"
            params.extend([like, like, like])
        query += " GROUP BY p.id ORDER BY p.id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_post(self, post_id: int) -> Optional[dict]:
        with self._connect() as conn:
            post_row = conn.execute(
                "SELECT * FROM posts WHERE id = ?", (post_id,)
            ).fetchone()
            if not post_row:
                return None
            comments = conn.execute(
                "SELECT * FROM comments WHERE post_id = ? ORDER BY id ASC",
                (post_id,),
            ).fetchall()
            post = dict(post_row)
            post["comments"] = [dict(c) for c in comments]
            post["comment_count"] = len(post["comments"])
            return post

    def create_post(
        self,
        author_name: str,
        category: str,
        title: str,
        body: str,
        src_lang: str,
        detect_confidence: Optional[float] = None,
        user_id: Optional[int] = None,
        created_at: Optional[str] = None,
    ) -> dict:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO posts (user_id, author_name, category, title, body, src_lang, detect_confidence, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    author_name.strip() or "Anonymous",
                    category.strip() or "General",
                    title.strip(),
                    body.strip(),
                    src_lang,
                    detect_confidence,
                    created_at or _utc_now(),
                ),
            )
            post_id = cur.lastrowid
            row = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
            post = dict(row)
            post["comments"] = []
            post["comment_count"] = 0
            return post

    def get_comment(self, comment_id: int) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM comments WHERE id = ?", (comment_id,)
            ).fetchone()
            return dict(row) if row else None

    def create_comment(
        self,
        post_id: int,
        author_name: str,
        body: str,
        src_lang: str,
        detect_confidence: Optional[float] = None,
        user_id: Optional[int] = None,
        created_at: Optional[str] = None,
    ) -> dict:
        with self._connect() as conn:
            post_exists = conn.execute(
                "SELECT 1 FROM posts WHERE id = ?", (post_id,)
            ).fetchone()
            if not post_exists:
                raise LookupError(f"Post {post_id} not found.")
            cur = conn.execute(
                """
                INSERT INTO comments (post_id, user_id, author_name, body, src_lang, detect_confidence, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post_id,
                    user_id,
                    author_name.strip() or "Anonymous",
                    body.strip(),
                    src_lang,
                    detect_confidence,
                    created_at or _utc_now(),
                ),
            )
            row = conn.execute(
                "SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    # ---- Translation Cache ----

    def get_cached_translation(
        self, source_text: str, src_lang: str, dest_lang: str
    ) -> Optional[tuple[str, str]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT translated_text, pronunciation
                FROM translation_cache
                WHERE source_text = ? AND src_lang = ? AND dest_lang = ?
                """,
                (source_text, src_lang, dest_lang),
            ).fetchone()
            if not row:
                return None
            return (row["translated_text"], row["pronunciation"] or "")

    def set_cached_translation(
        self,
        source_text: str,
        src_lang: str,
        dest_lang: str,
        translated_text: str,
        pronunciation: str = "",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO translation_cache (source_text, src_lang, dest_lang, translated_text, pronunciation, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_text, src_lang, dest_lang) DO UPDATE SET
                    translated_text = excluded.translated_text,
                    pronunciation = excluded.pronunciation,
                    updated_at = excluded.updated_at
                """,
                (source_text, src_lang, dest_lang, translated_text, pronunciation or "", _utc_now()),
            )

    # ---- Vocabulary Bank ----

    def list_vocab(self, user_key: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM vocab_items WHERE user_key = ? ORDER BY id DESC",
                (user_key,),
            ).fetchall()
            return [dict(r) for r in rows]

    def save_vocab(
        self,
        user_key: str,
        original_word: str,
        translated_word: str,
        src_lang: str,
        dest_lang: str,
        pronunciation: str = "",
        context_sentence: str = "",
    ) -> dict:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO vocab_items (
                    user_key, original_word, translated_word, src_lang, dest_lang,
                    pronunciation, context_sentence, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_key, original_word, src_lang, dest_lang) DO UPDATE SET
                    translated_word = excluded.translated_word,
                    pronunciation = excluded.pronunciation,
                    context_sentence = excluded.context_sentence
                """,
                (
                    user_key,
                    original_word.strip(),
                    translated_word.strip(),
                    src_lang,
                    dest_lang,
                    pronunciation or "",
                    context_sentence.strip(),
                    _utc_now(),
                ),
            )
            row = conn.execute(
                """
                SELECT * FROM vocab_items
                WHERE user_key = ? AND original_word = ? AND src_lang = ? AND dest_lang = ?
                """,
                (user_key, original_word.strip(), src_lang, dest_lang),
            ).fetchone()
            return dict(row)

    def delete_vocab(self, user_key: str, item_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM vocab_items WHERE id = ? AND user_key = ?",
                (item_id, user_key),
            )
            return cur.rowcount > 0
