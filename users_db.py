import aiosqlite
from pathlib import Path

from voices_db import get_voice_info

DB_PATH = Path(__file__).parent / "users.db"

# Дефолтный голос
DEFAULT_VOICE = (
    "ru-RU-SvetlanaNeural",
    "Female",
    ["General"],
    ["Friendly", "Positive"],
)

DEFAULT_FORMAT = "mp3"

# --- INIT USER TABLE

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                voice TEXT NOT NULL
            )
        """)

        try:
            await db.execute("ALTER TABLE user_settings ADD COLUMN format TEXT DEFAULT 'mp3'")
        except aiosqlite.OperationalError:
            # Колонка уже существует, игнорируем ошибку
            pass

        await db.commit()

# --- GET USER FUNCS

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

async def get_user_format(user_id: int) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT format FROM user_settings WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row is None or row[0] is None:
                return DEFAULT_FORMAT
            return row[0]


# --- SET USER FUNCS

async def set_user_voice(user_id: int, voice: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO user_settings (user_id, voice) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET voice = excluded.voice",
            (user_id, voice)
        )
        await db.commit()


async def set_user_format(user_id: int, format_type: str):
    async with aiosqlite.connect(DB_PATH) as db:
        # Если записи нет, создаем её с дефолтным голосом и выбранным форматом
        await db.execute(
            "INSERT INTO user_settings (user_id, voice, format) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET format = excluded.format",
            (user_id, DEFAULT_VOICE[0], format_type)
        )
        await db.commit()