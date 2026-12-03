
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

import users_db


router = Router()


def get_format_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора формата"""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📄 MP3-файл", callback_data="set_format:mp3")],
            [InlineKeyboardButton(text="🎙 Голосовое сообщение", callback_data="set_format:voice")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_button")],
        ]
    )


@router.callback_query(F.data == "change_format")
async def process_change_format(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.answer(
        "Выбери формат, в котором я буду присылать озвученный текст:",
        reply_markup=get_format_keyboard()
    )


@router.callback_query(F.data.startswith("set_format:"))
async def process_set_format(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    new_format = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id

    await users_db.set_user_format(user_id, new_format)

    format_label = "MP3-файл" if new_format == "mp3" else "Голосовое сообщение"

    await callback.message.answer(
        f"Готово! Теперь я буду отправлять аудио в формате: {format_label}",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Меню 📋", callback_data="menu_button")]]
        )
    )