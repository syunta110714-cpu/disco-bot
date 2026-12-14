import aiosqlite
from datetime import datetime, timezone

class Database:
    def __init__(self, path):
        self.path = path

    async def initialize(self):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    assignee_id INTEGER,
                    due_date TEXT,
                    status TEXT NOT NULL DEFAULT 'todo',
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS reports (
                    report_key TEXT PRIMARY KEY,
                    sent_at TEXT NOT NULL
                )
            """)
            await db.commit()

    async def add_task(self, guild_id, title, assignee_id, due_date):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "INSERT INTO tasks (guild_id,title,assignee_id,due_date,status,created_at) VALUES (?,?,?,?,?,?)",
                (guild_id, title[:200], assignee_id, due_date, "todo", datetime.now(timezone.utc).isoformat())
            )
            await db.commit()
            return cur.lastrowid

    async def list_tasks(self, guild_id, include_done=False):
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            query = "SELECT * FROM tasks WHERE guild_id=?"
            params = [guild_id]
            if not include_done:
                query += " AND status != 'done'"
            query += " ORDER BY CASE status WHEN 'todo' THEN 0 WHEN 'doing' THEN 1 ELSE 2 END, due_date IS NULL, due_date, id"
            cur = await db.execute(query, params)
            return [dict(row) for row in await cur.fetchall()]

    async def set_status(self, guild_id, task_id, status):
        completed = datetime.now(timezone.utc).isoformat() if status == "done" else None
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "UPDATE tasks SET status=?, completed_at=? WHERE guild_id=? AND id=?",
                (status, completed, guild_id, task_id)
            )
            await db.commit()
            return cur.rowcount > 0

    async def assign(self, guild_id, task_id, member_id):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("UPDATE tasks SET assignee_id=? WHERE guild_id=? AND id=?", (member_id, guild_id, task_id))
            await db.commit()
            return cur.rowcount > 0

    async def delete_task(self, guild_id, task_id):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("DELETE FROM tasks WHERE guild_id=? AND id=?", (guild_id, task_id))
            await db.commit()
            return cur.rowcount > 0

    async def edit_title(self, guild_id, task_id, title):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("UPDATE tasks SET title=? WHERE guild_id=? AND id=?", (title[:200], guild_id, task_id))
            await db.commit()
            return cur.rowcount > 0

    async def was_report_sent(self, key):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT 1 FROM reports WHERE report_key=?", (key,))
            return await cur.fetchone() is not None

    async def mark_report_sent(self, key):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("INSERT OR IGNORE INTO reports(report_key,sent_at) VALUES(?,?)", (key, datetime.now(timezone.utc).isoformat()))
            await db.commit()
