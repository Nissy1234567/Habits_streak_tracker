"""
SQLite persistence layer for the Habit Streak Tracker (PY-037).

Manages habits, daily check-ins, streak-freeze logs, student profile metadata,
and realistic demo seeding for hackathon demonstrations.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "habits.db"

CATEGORIES = [
    "Coding",
    "Reading",
    "Health & Wellness",
    "Mindfulness",
    "Academics",
]

CATEGORY_ICONS = {
    "Coding": "💻",
    "Reading": "📚",
    "Health & Wellness": "🏃",
    "Mindfulness": "🧘",
    "Academics": "🎓",
}


@contextmanager
def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with foreign keys and row dict access enabled."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create tables if they do not exist and initialize default metadata."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT '🔥',
                target_per_week INTEGER NOT NULL DEFAULT 7,
                target_minutes INTEGER NOT NULL DEFAULT 25,
                reminder_time TEXT NOT NULL DEFAULT '20:00',
                why_statement TEXT NOT NULL DEFAULT '',
                tiny_version TEXT NOT NULL DEFAULT '',
                created_date TEXT NOT NULL,
                is_archived INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS check_ins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('done', 'freeze')),
                minutes_spent INTEGER NOT NULL DEFAULT 0,
                mood INTEGER NOT NULL DEFAULT 4 CHECK(mood BETWEEN 1 AND 5),
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE,
                UNIQUE(habit_id, log_date)
            );

            CREATE TABLE IF NOT EXISTS app_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO app_meta (key, value) VALUES ('student_name', 'Team B-02 Student')"
        )


def get_meta(key: str, default: str = "", db_path: Path | str = DEFAULT_DB_PATH) -> str:
    """Fetch a metadata string value by key."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT value FROM app_meta WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default


def set_meta(key: str, value: str, db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Insert or update a metadata key-value pair."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO app_meta (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )


def create_habit(
    name: str,
    category: str,
    target_per_week: int = 7,
    target_minutes: int = 25,
    reminder_time: str = "20:00",
    why_statement: str = "",
    tiny_version: str = "",
    icon: str | None = None,
    created_date: date | str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Create a new habit and return its primary key ID."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Habit name cannot be empty.")

    chosen_icon = icon or CATEGORY_ICONS.get(category, "🔥")
    if created_date is None:
        created_str = date.today().isoformat()
    elif isinstance(created_date, date):
        created_str = created_date.isoformat()
    else:
        created_str = created_date

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO habits (
                name, category, icon, target_per_week, target_minutes,
                reminder_time, why_statement, tiny_version, created_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_name,
                category,
                chosen_icon,
                max(1, min(7, int(target_per_week))),
                max(1, int(target_minutes)),
                reminder_time.strip() or "20:00",
                why_statement.strip(),
                tiny_version.strip(),
                created_str,
            ),
        )
        return int(cursor.lastrowid)


def list_habits(
    include_archived: bool = False,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Return all habits ordered by creation date and ID."""
    query = "SELECT * FROM habits"
    if not include_archived:
        query += " WHERE is_archived = 0"
    query += " ORDER BY id ASC"

    with get_connection(db_path) as conn:
        rows = conn.execute(query).fetchall()
        return [dict(row) for row in rows]


def update_habit(
    habit_id: int,
    name: str,
    category: str,
    target_per_week: int,
    target_minutes: int,
    reminder_time: str,
    why_statement: str,
    tiny_version: str,
    icon: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    """Update editable fields of an existing habit."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Habit name cannot be empty.")

    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE habits
            SET name = ?, category = ?, icon = ?, target_per_week = ?,
                target_minutes = ?, reminder_time = ?, why_statement = ?, tiny_version = ?
            WHERE id = ?
            """,
            (
                clean_name,
                category,
                icon,
                max(1, min(7, int(target_per_week))),
                max(1, int(target_minutes)),
                reminder_time.strip() or "20:00",
                why_statement.strip(),
                tiny_version.strip(),
                habit_id,
            ),
        )


def set_habit_archived(
    habit_id: int,
    archived: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    """Archive or unarchive a habit without losing historical logs."""
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE habits SET is_archived = ? WHERE id = ?",
            (1 if archived else 0, habit_id),
        )


def delete_habit(habit_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Permanently remove a habit and all of its check-ins."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM habits WHERE id = ?", (habit_id,))


def log_check_in(
    habit_id: int,
    log_date: date | str,
    status: str = "done",
    minutes_spent: int = 20,
    mood: int = 4,
    note: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    """Insert or update a check-in ('done' or 'freeze') for a habit on a date."""
    if status not in ("done", "freeze"):
        raise ValueError("status must be 'done' or 'freeze'.")

    date_str = log_date.isoformat() if isinstance(log_date, date) else log_date
    now_str = datetime.now().isoformat(timespec="seconds")
    clamped_mood = max(1, min(5, int(mood)))
    clamped_minutes = max(0, int(minutes_spent))

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO check_ins (
                habit_id, log_date, status, minutes_spent, mood, note, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(habit_id, log_date) DO UPDATE SET
                status = excluded.status,
                minutes_spent = excluded.minutes_spent,
                mood = excluded.mood,
                note = excluded.note,
                created_at = excluded.created_at
            """,
            (habit_id, date_str, status, clamped_minutes, clamped_mood, note.strip(), now_str),
        )


def remove_check_in(
    habit_id: int,
    log_date: date | str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    """Delete a check-in record for a habit on a specific date."""
    date_str = log_date.isoformat() if isinstance(log_date, date) else log_date
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM check_ins WHERE habit_id = ? AND log_date = ?",
            (habit_id, date_str),
        )


def list_check_ins(
    habit_id: int | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Return check-in rows, optionally filtered by habit_id, sorted newest first."""
    with get_connection(db_path) as conn:
        if habit_id is not None:
            rows = conn.execute(
                "SELECT * FROM check_ins WHERE habit_id = ? ORDER BY log_date DESC",
                (habit_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM check_ins ORDER BY log_date DESC, habit_id ASC"
            ).fetchall()
        return [dict(row) for row in rows]


def clear_all_data(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Delete all habits and check-ins while preserving schema."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM check_ins")
        conn.execute("DELETE FROM habits")


def seed_demo_data(
    reference_date: date | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    """
    Populate realistic student habits showing both strong streaks and Week-1
    dropout-risk scenarios for immediate demonstration.
    """
    today = reference_date or date.today()
    clear_all_data(db_path)
    set_meta("student_name", "Team Leader (Batch B-02)", db_path)

    habits_spec = [
        {
            "name": "Daily Python & DSA Coding",
            "category": "Coding",
            "icon": "💻",
            "target_per_week": 7,
            "target_minutes": 30,
            "reminder_time": "19:30",
            "why_statement": "Crack coding interviews and build real projects.",
            "tiny_version": "Solve 1 easy problem or write 15 lines of Python.",
            "created_days_ago": 21,
            # Strong 13-day active streak with a freeze shield used 6 days ago
            "done_offsets": [20, 19, 18, 17, 15, 14, 12, 11, 10, 9, 8, 7, 5, 4, 3, 2, 1],
            "freeze_offsets": [6],
            "mood_base": 4,
            "minutes": 35,
        },
        {
            "name": "Read Tech & Self-Growth Book",
            "category": "Reading",
            "icon": "📚",
            "target_per_week": 7,
            "target_minutes": 20,
            "reminder_time": "21:30",
            "why_statement": "Replace doomscrolling before sleep with focused reading.",
            "tiny_version": "Read just 2 pages before keeping phone aside.",
            "created_days_ago": 5,
            # Day 5 student habit in the classic Week-1 danger zone (missed yesterday!)
            "done_offsets": [5, 4, 3, 2],
            "freeze_offsets": [],
            "mood_base": 4,
            "minutes": 20,
        },
        {
            "name": "Morning Walk & Stretch",
            "category": "Health & Wellness",
            "icon": "🏃",
            "target_per_week": 6,
            "target_minutes": 25,
            "reminder_time": "07:00",
            "why_statement": "Boost focus and energy for morning lectures.",
            "tiny_version": "Walk 5 minutes around the hostel/home.",
            "created_days_ago": 14,
            "done_offsets": [14, 13, 12, 10, 9, 7, 6, 5, 4, 3, 2, 1, 0],
            "freeze_offsets": [],
            "mood_base": 5,
            "minutes": 25,
        },
        {
            "name": "Hydration (2.5L Water)",
            "category": "Health & Wellness",
            "icon": "💧",
            "target_per_week": 7,
            "target_minutes": 10,
            "reminder_time": "14:00",
            "why_statement": "Avoid afternoon fatigue during lab sessions.",
            "tiny_version": "Drink 1 full glass of water right now.",
            "created_days_ago": 4,
            # Brand-new Week-1 habit (3-day streak so far, needs today's check-in)
            "done_offsets": [3, 2, 1],
            "freeze_offsets": [],
            "mood_base": 4,
            "minutes": 10,
        },
        {
            "name": "5-Min Mindful Breathing",
            "category": "Mindfulness",
            "icon": "🧘",
            "target_per_week": 7,
            "target_minutes": 5,
            "reminder_time": "22:15",
            "why_statement": "Calm exam stress and sleep faster.",
            "tiny_version": "Take 5 slow deep breaths with eyes closed.",
            "created_days_ago": 10,
            "done_offsets": [10, 9, 8, 7, 4, 3, 2, 1],
            "freeze_offsets": [],
            "mood_base": 5,
            "minutes": 5,
        },
    ]

    for spec in habits_spec:
        created_dt = today - timedelta(days=spec["created_days_ago"])
        habit_id = create_habit(
            name=spec["name"],
            category=spec["category"],
            icon=spec["icon"],
            target_per_week=spec["target_per_week"],
            target_minutes=spec["target_minutes"],
            reminder_time=spec["reminder_time"],
            why_statement=spec["why_statement"],
            tiny_version=spec["tiny_version"],
            created_date=created_dt,
            db_path=db_path,
        )
        for offset in spec["done_offsets"]:
            log_dt = today - timedelta(days=offset)
            log_check_in(
                habit_id=habit_id,
                log_date=log_dt,
                status="done",
                minutes_spent=spec["minutes"],
                mood=min(5, spec["mood_base"] + (offset % 2)),
                note="Completed session on schedule.",
                db_path=db_path,
            )
        for offset in spec["freeze_offsets"]:
            log_dt = today - timedelta(days=offset)
            log_check_in(
                habit_id=habit_id,
                log_date=log_dt,
                status="freeze",
                minutes_spent=0,
                mood=3,
                note="Used Streak Shield during busy assignment day.",
                db_path=db_path,
            )
