import json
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
    conn.execute("PRAGMA recursive_triggers = ON")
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
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS audit_records (
                id INTEGER PRIMARY KEY,
                event_type TEXT NOT NULL,
                task_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                data_before TEXT,
                data_after TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS audit_no_update
            BEFORE UPDATE ON audit_records
            BEGIN
                SELECT RAISE(ABORT, 'Audit update forbidden');
            END;
            CREATE TRIGGER IF NOT EXISTS audit_no_delete
            BEFORE DELETE ON audit_records
            BEGIN
                SELECT RAISE(ABORT, 'Audit delete forbidden');
            END;
        """)


def health():
    with connection() as conn:
        conn.execute("SELECT id FROM audit_records LIMIT 1").fetchone()


def deserialize(row):
    record = dict(row)
    for field in ("data_before", "data_after"):
        if record[field] is not None:
            record[field] = json.loads(record[field])
    return record


def serialize(data):
    return json.dumps(data, ensure_ascii=False) if data is not None else None


def add(event_type, task_id, user_id, data_before, data_after, created_at):
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO audit_records
               (event_type, task_id, user_id, data_before, data_after, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (event_type, task_id, user_id, serialize(data_before),
             serialize(data_after), created_at),
        )
        row = conn.execute(
            "SELECT * FROM audit_records WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return deserialize(row)


def get_all(task_id, actor):
    with connection() as conn:
        rows = conn.execute(
            """SELECT * FROM audit_records
               WHERE (? IS NULL OR task_id = ?)
                 AND (? IS NULL OR user_id = ?)
               ORDER BY id""",
            (task_id, task_id, actor, actor),
        ).fetchall()
        return [deserialize(row) for row in rows]
