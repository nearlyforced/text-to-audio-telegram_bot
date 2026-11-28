import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).parent / "voices.db"


async def init_voices_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS voices (
                short_name TEXT PRIMARY KEY,
                gender TEXT,
                categories TEXT,
                personalities TEXT
            )
        """)
        await db.commit()


async def save_voice(short_name: str, gender: str, categories: list[str], personalities: list[str]):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO voices (short_name, gender, categories, personalities) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(short_name) DO UPDATE SET "
            "gender = excluded.gender, "
            "categories = excluded.categories, "
            "personalities = excluded.personalities",
            (short_name, gender, ",".join(categories), ",".join(personalities))
        )
        await db.commit()


async def get_voice_info(short_name: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT gender, categories, personalities FROM voices WHERE short_name = ?",
            (short_name,)
        ) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            return {
                "gender": row[0],
                "categories": row[1].split(",") if row[1] else [],
                "personalities": row[2].split(",") if row[2] else [],
            }

async def get_all_voices() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT short_name, gender, categories, personalities FROM voices"
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                {
                    "short_name": row[0],
                    "gender": row[1],
                    "categories": row[2].split(",") if row[2] else [],
                    "personalities": row[3].split(",") if row[3] else [],
                }
                for row in rows
            ]

async def is_voices_db_empty() -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM voices") as cursor:
            row = await cursor.fetchone()
            return row[0] == 0