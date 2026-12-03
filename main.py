import asyncio
import logging
import sys
import os
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, or_f
from aiogram.types import Message, CallbackQuery
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

import users_db

from aiogram.enums import ParseMode

# -- router imports
from handle_conversion import router as tts_router
from handle_change_format import router as format_router
from handle_change_voice import router as voice_router

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# -- dispatcher init
dp = Dispatcher()

dp.include_router(tts_router)
dp.include_router(format_router)
dp.include_router(voice_router)


# -- MENU

async def show_start_screen(message: Message, state: FSMContext, id=None):
    await state.clear()

    user_id = id or message.from_user.id

    # getting user's voice info
    short_name, gender, categories, personalities, is_default = await users_db.get_user_voice_info(user_id)
    voice_label = short_name + (" (по умолчанию)" if is_default else "")

    # getting user's format info
    current_format = await users_db.get_user_format(user_id)
    format_label = "MP3-файл" if current_format == "mp3" else "Голосовое сообщение"

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎧 Озвучить текст", callback_data="tts_button")],
            [InlineKeyboardButton(text="🎙 Изменить голос", callback_data="change_voice")],
            [InlineKeyboardButton(text="📁 Изменить формат", callback_data="change_format")]
        ]
    )


    await message.answer(
        f"<b>Привет!</b>\n\n"
        "Я бот для озвучки текста. 🎧\n"
        "Отправь мне любой текст, и я верну его в виде аудио.\n\n"
        f"<b>Выбранный голос:</b> <code>{voice_label}</code>\n"  # <--- Просто жирный заголовок
        f"<b>Атрибуты:</b> <code>{gender}, {' '.join(categories)}, {', '.join(personalities)}</code>\n\n"
        f"<b>Формат аудио:</b> <code>{format_label}</code>\n\n"
        "Нажми на кнопку ниже, чтобы начать или изменить настройки. ⬇️",
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML
    )


# -- HANDLE /START AND MENU BUTTON AND /MENU

@dp.message(or_f(CommandStart(), lambda m: m.text == "Меню 📋", lambda m: m.text == "/menu"))
async def command_start_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    await show_start_screen(message, state)


@dp.callback_query(lambda c: c.data == "menu_button")
async def start_from_callback(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await show_start_screen(callback.message, state, callback.from_user.id)


# -- START BOT

async def main() -> None:
    await users_db.init_db()
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())