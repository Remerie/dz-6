import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


DB_PATH = os.environ["DB_PATH"]


@contextmanager
def connection():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY,
                recipient_id INTEGER,
                department_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
                created_at TEXT NOT NULL
            )
        """)


def health():
    with connection() as conn:
        conn.execute("SELECT id FROM notifications LIMIT 1").fetchone()


def add(department_id, recipient_id, text, created_at):
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO notifications (department_id, recipient_id, text, created_at)
               VALUES (?, ?, ?, ?)""",
            (department_id, recipient_id, text, created_at),
        )
        row = conn.execute(
            "SELECT * FROM notifications WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return dict(row)


def get_all(department_id):
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE department_id = ? ORDER BY id",
            (department_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def mark_read(notification_id):
    with connection() as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,)
        )
        row = conn.execute(
            "SELECT * FROM notifications WHERE id = ?", (notification_id,)
        ).fetchone()
        return dict(row) if row is not None else None
