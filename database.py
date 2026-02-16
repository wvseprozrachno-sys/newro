import aiosqlite
import time
from config import DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id INTEGER UNIQUE NOT NULL,
                channel_title TEXT NOT NULL DEFAULT '',
                enabled INTEGER NOT NULL DEFAULT 1,
                added_at REAL NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id INTEGER NOT NULL,
                post_id INTEGER,
                comment_text TEXT,
                created_at REAL NOT NULL
            )
        """)
        # Default settings
        await db.execute("""
            INSERT OR IGNORE INTO settings (key, value) VALUES ('creativity', '0.7')
        """)
        await db.execute("""
            INSERT OR IGNORE INTO settings (key, value) VALUES ('enabled', '1')
        """)
        await db.execute("""
            INSERT OR IGNORE INTO settings (key, value) VALUES ('delay_min', '30')
        """)
        await db.execute("""
            INSERT OR IGNORE INTO settings (key, value) VALUES ('delay_max', '120')
        """)
        await db.execute("""
            INSERT OR IGNORE INTO settings (key, value) VALUES ('prompt', 'Ты обычный пользователь телеграма. Напиши короткий и естественный комментарий к посту. Не используй эмодзи слишком часто. Пиши на языке поста.')
        """)
        await db.commit()


# --- Channels ---

async def add_channel(channel_id: int, title: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute(
                "INSERT INTO channels (channel_id, channel_title, enabled, added_at) VALUES (?, ?, 1, ?)",
                (channel_id, title, time.time()),
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False


async def remove_channel(channel_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM channels WHERE channel_id = ?", (channel_id,))
        await db.commit()


async def toggle_channel(channel_id: int, enabled: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE channels SET enabled = ? WHERE channel_id = ?",
            (1 if enabled else 0, channel_id),
        )
        await db.commit()


async def get_channels(only_enabled: bool = False):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        query = "SELECT * FROM channels"
        if only_enabled:
            query += " WHERE enabled = 1"
        async with db.execute(query) as cursor:
            return await cursor.fetchall()


async def get_channel(channel_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM channels WHERE channel_id = ?", (channel_id,)
        ) as cursor:
            return await cursor.fetchone()


# --- Settings ---

async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else ""


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )
        await db.commit()


# --- Stats ---

async def add_stat(channel_id: int, post_id: int, comment_text: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO stats (channel_id, post_id, comment_text, created_at) VALUES (?, ?, ?, ?)",
            (channel_id, post_id, comment_text, time.time()),
        )
        await db.commit()


async def get_stats_count(hours: int = 24) -> int:
    since = time.time() - hours * 3600
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM stats WHERE created_at > ?", (since,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0


async def get_stats_by_channel(hours: int = 24):
    since = time.time() - hours * 3600
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT s.channel_id, c.channel_title, COUNT(*) as cnt
               FROM stats s
               LEFT JOIN channels c ON s.channel_id = c.channel_id
               WHERE s.created_at > ?
               GROUP BY s.channel_id
               ORDER BY cnt DESC""",
            (since,),
        ) as cursor:
            return await cursor.fetchall()


async def get_total_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM stats") as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0
