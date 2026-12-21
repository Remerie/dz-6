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
    conn.execute("PRAGMA foreign_keys = ON")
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
            CREATE TABLE IF NOT EXISTS departments (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT NOT NULL UNIQUE,
                manager_id INTEGER REFERENCES employees(id)
            );
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY,
                full_name TEXT NOT NULL,
                login TEXT NOT NULL UNIQUE,
                password_hash TEXT,
                department_id INTEGER NOT NULL REFERENCES departments(id),
                role TEXT NOT NULL CHECK (role IN ('employee', 'manager')),
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL CHECK (
                    priority IN ('low', 'medium', 'high', 'critical')
                ),
                status TEXT NOT NULL CHECK (
                    status IN ('new', 'in_progress', 'on_review', 'done', 'rejected')
                ),
                author_id INTEGER NOT NULL REFERENCES employees(id),
                initiator_department_id INTEGER NOT NULL REFERENCES departments(id),
                assignee_department_id INTEGER NOT NULL REFERENCES departments(id),
                assignee_id INTEGER REFERENCES employees(id),
                due_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY,
                task_id INTEGER NOT NULL REFERENCES tasks(id),
                author_id INTEGER NOT NULL REFERENCES employees(id),
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)
        # Сначала подразделения, затем сотрудники и связи с руководителями.
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany(
            "INSERT OR IGNORE INTO departments (id, name, code) VALUES (?, ?, ?)",
            [
                (1, "Информационные технологии", "IT"),
                (2, "Информационная безопасность", "IS"),
                (3, "Комплаенс", "COMPLIANCE"),
            ],
        )
        conn.executemany(
            """INSERT OR IGNORE INTO employees
               (id, full_name, login, department_id, role)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (1, "Иванов Иван", "ivanov", 1, "employee"),
                (2, "Петров Пётр", "petrov", 2, "employee"),
                (3, "Сидоров Сергей", "sidorov", 1, "manager"),
                (4, "Кузнецов Андрей", "kuznetsov", 2, "manager"),
            ],
        )
        conn.executemany(
            "UPDATE departments SET manager_id = ? WHERE id = ? AND manager_id IS NULL",
            [(3, 1), (4, 2)],
        )


def health():
    with connection() as conn:
        conn.execute("SELECT id FROM tasks LIMIT 1").fetchone()


class Repository:
    def __init__(self, conn):
        self.conn = conn

    def _one(self, sql, params=()):
        row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def _all(self, sql, params=()):
        return [dict(row) for row in self.conn.execute(sql, params).fetchall()]

    def get_employee(self, employee_id):
        return self._one(
            "SELECT id, department_id, role, is_active FROM employees WHERE id = ?",
            (employee_id,),
        )

    def get_department(self, department_id):
        return self._one("SELECT * FROM departments WHERE id = ?", (department_id,))

    def get_by_id(self, task_id):
        return self._one("SELECT * FROM tasks WHERE id = ?", (task_id,))

    def get_all(self, department, status, priority, assignee_id):
        return self._all(
            """
            SELECT * FROM tasks
            WHERE (? IS NULL OR initiator_department_id = ? OR assignee_department_id = ?)
              AND (? IS NULL OR status = ?)
              AND (? IS NULL OR priority = ?)
              AND (? IS NULL OR assignee_id = ?)
            ORDER BY id
            """,
            (department, department, department, status, status,
             priority, priority, assignee_id, assignee_id),
        )

    def add(self, data):
        cursor = self.conn.execute(
            """
            INSERT INTO tasks (
                title, description, priority, status, author_id,
                initiator_department_id, assignee_department_id, assignee_id,
                due_date, created_at, updated_at
            )
            VALUES (
                :title, :description, :priority, :status, :author_id,
                :initiator_department_id, :assignee_department_id, :assignee_id,
                :due_date, :created_at, :updated_at
            )
            """,
            data,
        )
        return self.get_by_id(cursor.lastrowid)

    def update(self, task_id, changes):
        # Имена столбцов берутся только из явного списка, значения параметризованы.
        allowed = {
            "title", "description", "priority", "assignee_id", "due_date",
            "status", "assignee_department_id", "updated_at",
        }
        if not changes or not changes.keys() <= allowed:
            raise ValueError("Недопустимые поля обновления")
        assignments = ", ".join(f"{key} = ?" for key in changes)
        self.conn.execute(
            f"UPDATE tasks SET {assignments} WHERE id = ?",
            (*changes.values(), task_id),
        )
        return self.get_by_id(task_id)

    def add_comment(self, task_id, author_id, text, created_at):
        cursor = self.conn.execute(
            "INSERT INTO comments (task_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
            (task_id, author_id, text, created_at),
        )
        return self._one("SELECT * FROM comments WHERE id = ?", (cursor.lastrowid,))

    def get_comments(self, task_id):
        return self._all("SELECT * FROM comments WHERE task_id = ? ORDER BY id", (task_id,))


@contextmanager
def transaction(write=False):
    with connection() as conn:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield Repository(conn)
