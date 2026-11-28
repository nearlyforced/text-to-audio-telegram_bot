import aiosqlite
from pathlib import Path

from voices_db import get_voice_info

DB_PATH = Path(__file__).parent / "users.db"

# Дефолтный голос: short_name, gender, categories, personalities
DEFAULT_VOICE = (
    "ru-RU-SvetlanaNeural",
    "Female",
    ["General"],
    ["Friendly", "Positive"],
)


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                voice TEXT NOT NULL
            )
        """)
        await db.commit()


async def get_user_voice_info(user_id: int) -> tuple[str, str, list[str], list[str], bool]:
    """
    Возвращает (short_name, gender, categories, personalities, is_default).
    is_default=True, если записи нет или голос совпадает с дефолтным.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT voice FROM user_settings WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()

            if row is None:
                # Записи нет — возвращаем дефолт
                short_name, gender, categories, personalities = DEFAULT_VOICE
                return short_name, gender, categories, personalities, True

            short_name = row[0]
            is_default = short_name == DEFAULT_VOICE[0]

            # Подтягиваем атрибуты из voices.db
            info = await get_voice_info(short_name)
            if info is None:
                # Голос есть в users.db, но нет в справочнике — отдаём дефолтные атрибуты
                _, gender, categories, personalities = DEFAULT_VOICE
                return short_name, gender, categories, personalities, is_default

            return short_name, info["gender"], info["categories"], info["personalities"], is_default


async def set_user_voice(user_id: int, voice: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO user_settings (user_id, voice) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET voice = excluded.voice",
            (user_id, voice)
        )
        await db.commit()