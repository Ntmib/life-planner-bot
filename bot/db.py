import json

import aiosqlite
from bot.config import DB_PATH

DB_PATH.parent.mkdir(parents=True, exist_ok=True)


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    db = await get_db()
    try:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id BIGINT UNIQUE NOT NULL,
                username TEXT,
                first_name TEXT,
                status TEXT NOT NULL DEFAULT 'new',
                request_reason TEXT,
                goal TEXT,
                timezone_offset INTEGER DEFAULT 0,
                morning_time TEXT DEFAULT '08:00',
                evening_time TEXT DEFAULT '21:00',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                approved_at DATETIME
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                priority INTEGER DEFAULT 2,
                category TEXT DEFAULT 'one-time',
                status TEXT DEFAULT 'pending',
                scheduled_date DATE,
                completed_at DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS daily_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date DATE NOT NULL,
                tasks_total INTEGER DEFAULT 0,
                tasks_done INTEGER DEFAULT 0,
                streak INTEGER DEFAULT 0,
                reflection TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id),
                UNIQUE(user_id, date)
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_user_date
                ON tasks(user_id, scheduled_date);
            CREATE INDEX IF NOT EXISTS idx_tasks_status
                ON tasks(user_id, status);
            CREATE INDEX IF NOT EXISTS idx_users_telegram
                ON users(telegram_id);
        """)
        await db.commit()

        # Migration: add steps columns if missing
        cursor = await db.execute("PRAGMA table_info(tasks)")
        cols = {row[1] for row in await cursor.fetchall()}
        if "steps" not in cols:
            await db.execute("ALTER TABLE tasks ADD COLUMN steps TEXT DEFAULT '[]'")
        if "steps_done" not in cols:
            await db.execute("ALTER TABLE tasks ADD COLUMN steps_done INTEGER DEFAULT 0")
        await db.commit()
    finally:
        await db.close()


async def get_user(telegram_id: int) -> dict | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def create_user(telegram_id: int, username: str | None, first_name: str | None) -> dict:
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO users (telegram_id, username, first_name) VALUES (?, ?, ?)",
            (telegram_id, username, first_name),
        )
        await db.commit()
        return await get_user(telegram_id)
    finally:
        await db.close()


async def update_user(telegram_id: int, **fields) -> None:
    if not fields:
        return
    sets = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [telegram_id]
    db = await get_db()
    try:
        await db.execute(f"UPDATE users SET {sets} WHERE telegram_id = ?", vals)
        await db.commit()
    finally:
        await db.close()


async def count_approved_users() -> int:
    db = await get_db()
    try:
        cursor = await db.execute("SELECT COUNT(*) FROM users WHERE status = 'approved'")
        row = await cursor.fetchone()
        return row[0]
    finally:
        await db.close()


async def get_users_by_status(status: str) -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM users WHERE status = ? ORDER BY created_at DESC", (status,)
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def get_all_approved_users() -> list[dict]:
    return await get_users_by_status("approved")


async def get_user_stats() -> dict:
    db = await get_db()
    try:
        cursor = await db.execute("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) as approved,
                SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status='blocked' THEN 1 ELSE 0 END) as blocked
            FROM users
        """)
        row = await cursor.fetchone()
        return dict(row)
    finally:
        await db.close()


# --- Tasks ---

async def add_task(user_id: int, text: str, priority: int = 2,
                   category: str = "one-time", scheduled_date: str | None = None,
                   steps: list | None = None) -> int:
    steps_json = json.dumps(steps or [], ensure_ascii=False)
    db = await get_db()
    try:
        cursor = await db.execute(
            """INSERT INTO tasks (user_id, text, priority, category, scheduled_date, steps, steps_done)
               VALUES (?, ?, ?, ?, ?, ?, 0)""",
            (user_id, text, priority, category, scheduled_date, steps_json),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def get_task(task_id: int) -> dict | None:
    db = await get_db()
    try:
        cursor = await db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        d = dict(row)
        d["steps"] = json.loads(d.get("steps") or "[]")
        return d
    finally:
        await db.close()


async def advance_task_step(task_id: int) -> dict | None:
    """Increment steps_done. Auto-completes task when all steps done."""
    db = await get_db()
    try:
        await db.execute(
            "UPDATE tasks SET steps_done = steps_done + 1 WHERE id = ?", (task_id,)
        )
        await db.commit()
    finally:
        await db.close()
    task = await get_task(task_id)
    if task:
        total = len(task.get("steps", []))
        if total > 0 and task["steps_done"] >= total and task["status"] != "done":
            await update_task_status(task_id, "done")
            task["status"] = "done"
    return task


async def get_next_pending_task(user_id: int) -> dict | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT * FROM tasks
               WHERE user_id = ? AND status = 'pending'
               ORDER BY priority ASC, created_at ASC LIMIT 1""",
            (user_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        d = dict(row)
        d["steps"] = json.loads(d.get("steps") or "[]")
        return d
    finally:
        await db.close()


async def get_tasks_for_date(user_id: int, date: str) -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT * FROM tasks
               WHERE user_id = ? AND scheduled_date = ? AND status IN ('pending', 'done', 'skipped')
               ORDER BY priority ASC, created_at ASC""",
            (user_id, date),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def get_pending_tasks(user_id: int) -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT * FROM tasks
               WHERE user_id = ? AND status = 'pending'
               ORDER BY priority ASC, scheduled_date ASC, created_at ASC""",
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def update_task_status(task_id: int, status: str) -> None:
    db = await get_db()
    try:
        completed = "CURRENT_TIMESTAMP" if status == "done" else "NULL"
        await db.execute(
            f"UPDATE tasks SET status = ?, completed_at = {completed} WHERE id = ?",
            (status, task_id),
        )
        await db.commit()
    finally:
        await db.close()


async def postpone_task(task_id: int, new_date: str) -> None:
    db = await get_db()
    try:
        await db.execute(
            "UPDATE tasks SET scheduled_date = ?, status = 'pending' WHERE id = ?",
            (new_date, task_id),
        )
        await db.commit()
    finally:
        await db.close()


# --- Daily logs ---

async def get_or_create_daily_log(user_id: int, date: str) -> dict:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM daily_logs WHERE user_id = ? AND date = ?",
            (user_id, date),
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)

        await db.execute(
            "INSERT INTO daily_logs (user_id, date) VALUES (?, ?)",
            (user_id, date),
        )
        await db.commit()
        cursor = await db.execute(
            "SELECT * FROM daily_logs WHERE user_id = ? AND date = ?",
            (user_id, date),
        )
        row = await cursor.fetchone()
        return dict(row)
    finally:
        await db.close()


async def update_daily_log(user_id: int, date: str, **fields) -> None:
    if not fields:
        return
    sets = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [user_id, date]
    db = await get_db()
    try:
        await db.execute(
            f"UPDATE daily_logs SET {sets} WHERE user_id = ? AND date = ?", vals
        )
        await db.commit()
    finally:
        await db.close()


async def get_streak(user_id: int) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT streak FROM daily_logs
               WHERE user_id = ?
               ORDER BY date DESC LIMIT 1""",
            (user_id,),
        )
        row = await cursor.fetchone()
        return row["streak"] if row else 0
    finally:
        await db.close()
