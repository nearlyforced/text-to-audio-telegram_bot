
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

import users_db
import voices_db

router = Router()


def format_voice_button(voice: dict) -> str:
    """Создаем из названия и атрибутов читабельную подпись для кнопки"""
    name = voice["short_name"].split("-")[-1].replace("Neural", "").replace("Multilingual", " (multi)")

    parts = [voice["gender"]]
    if voice["personalities"]:
        parts.extend(voice["personalities"])

    return f"{name} — {', '.join(parts)}"


@router.callback_query(F.data == "change_voice")
async def process_change_voice(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="voice_lang:ru")],
            [InlineKeyboardButton(text="🇬🇧 English", callback_data="voice_lang:en")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_button")],
        ]
    )

    await callback.message.answer(
        "Выбери язык голоса:",
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("voice_lang:"))
async def process_voice_lang(callback: CallbackQuery):
    await callback.answer()

    lang = callback.data.split(":", 1)[1]  # "ru" или "en"

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👨 Мужской", callback_data=f"voice_gender:{lang}:Male")],
            [InlineKeyboardButton(text="👩 Женский", callback_data=f"voice_gender:{lang}:Female")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="change_voice")],
            [InlineKeyboardButton(text="Меню 📋", callback_data="menu_button")],
        ]
    )

    lang_label = "русский" if lang == "ru" else "английский"

    await callback.message.answer(
        f"Выбери {lang_label} голос по полу:",
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("voice_gender:"))
async def process_voice_gender(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    _, lang, gender = callback.data.split(":")

    voices = await voices_db.get_all_voices()

    matching = [
        v for v in voices
        if v["short_name"].startswith(lang + "-") and v["gender"] == gender
    ]

    buttons = []
    for v in matching:
        buttons.append([InlineKeyboardButton(
            text=format_voice_button(v),
            callback_data=f"set_voice:{v['short_name']}"
        )])

    buttons.append([InlineKeyboardButton(
        text="⬅️ Назад",
        callback_data=f"voice_lang:{lang}"
    )])
    buttons.append([InlineKeyboardButton(
        text="Меню 📋",
        callback_data=f"menu_button"
    )])

    gender_label = "мужской" if gender == "Male" else "женский"
    lang_label = "русский" if lang == "ru" else "английский"

    await callback.message.answer(
        f"Выбери {lang_label} {gender_label} голос:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(F.data.startswith("set_voice:"))
async def process_set_voice(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    voice = callback.data.split(":", 1)[1]

    # Сохраняем выбранный голос
    await users_db.set_user_voice(callback.from_user.id, voice)

    # Достаём атрибуты голоса
    info = await voices_db.get_voice_info(voice)

    if info:
        name = voice.split("-")[-1].replace("Neural", "").replace("Multilingual", " (multi)")
        parts = [info["gender"]] + info["personalities"]
        voice_label = f"{name} — {', '.join(parts)}"
    else:
        voice_label = voice

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Меню 📋", callback_data="menu_button")]
        ]
    )

    await callback.message.answer(
        f"Готово! Теперь я буду озвучивать текст голосом:\n{voice_label}",
        reply_markup=keyboard
    )