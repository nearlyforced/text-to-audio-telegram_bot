import asyncio
import logging
import sys

import users_db
import voices_db

import edge_tts
from edge_tts.exceptions import NoAudioReceived

from pathlib import Path

from aiogram import Bot, Dispatcher

from aiogram import F
from aiogram.filters import CommandStart, or_f

from aiogram.types import Message
from aiogram.types import FSInputFile

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery

from datetime import datetime


# Загрузка .env с токеном внутри
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")

# Инициализация обработчика
dp = Dispatcher()

class TTSForm(StatesGroup):
    waiting_for_text = State()
    in_menu = State()


def get_main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Меню 📋")]
        ],
        resize_keyboard=True,
        is_persistent=True
    )


async def show_start_screen(message: Message, state: FSMContext, id = None):
    await state.clear()

    user_id = id
    if not id:
        user_id = message.from_user.id

    short_name, gender, categories, personalities, is_default = await users_db.get_user_voice_info(user_id)

    if is_default:
        voice_label = short_name + " (по умолчанию)"
    else:
        voice_label = short_name

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎧 Озвучить текст", callback_data="tts_button")],
            [InlineKeyboardButton(text="🎙 Изменить голос", callback_data="change_voice")],
        ]
    )

    await message.answer(
        f"Привет!\n\n"
        "Я бот для озвучки текста. 🎧\n"
        "Отправь мне любой текст, и я верну его в виде MP3-файла.\n\n"
        f"Выбранный голос: {voice_label}\n"
        f"Атрибуты голоса: {gender}, {' '.join(categories)}, {', '.join(personalities)}\n\n"
        "Нажми на кнопку ниже, чтобы начать или изменить голос. ⬇️",
        reply_markup=keyboard
    )


# Обрабатываем /start и кнопки Меню

@dp.message(or_f(CommandStart(), F.text == "Меню 📋", F.text == "/menu"))
async def command_start_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    await show_start_screen(message, state)

@dp.callback_query(F.data == "menu_button")
async def start_from_callback(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await show_start_screen(callback.message, state, callback.from_user.id)



@dp.callback_query(lambda c: c.data == "tts_button")
async def process_tts_button(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(TTSForm.waiting_for_text)  # задаем состояние ожидения текста для озвучки
    await callback.message.answer(
        "Отправь мне текст, который нужно озвучить.\n",
        reply_markup=get_main_keyboard()
    )

# ------- ПРОЦЕСС СМЕНЫ ГОЛОСА (ФУНКЦИЯ ЗА ФУНКЦИЕЙ) -------

@dp.callback_query(F.data == "change_voice")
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

@dp.callback_query(F.data.startswith("voice_lang:"))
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

# Создаем из названия и атрибутов читабельную подпись для кнопки
def format_voice_button(voice: dict) -> str:

    name = voice["short_name"].split("-")[-1].replace("Neural", "").replace("Multilingual", " (multi)")

    parts = [voice["gender"]]
    if voice["personalities"]:
        parts.extend(voice["personalities"])

    return f"{name} — {', '.join(parts)}"

@dp.callback_query(F.data.startswith("voice_gender:"))
async def process_voice_gender(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    _, lang, gender = callback.data.split(":")

    voices = await voices_db.get_all_voices()

    # Фильтруем
    matching = [
        v for v in voices
        if v["short_name"].startswith(lang + "-") and v["gender"] == gender
    ]

    # Строим кнопки для каждого подходящего голоса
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



@dp.callback_query(F.data.startswith("set_voice:"))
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

# ------- КОНЕЦ ПРОЦЕССА СМЕНЫ ГОЛОСА -------

async def text_to_mp3_converter(text: str, user_id: int) -> Path:
    voice, _, _, _, _ = await users_db.get_user_voice_info(user_id)

    output_file = Path(f"output/{str(user_id)}_{await get_time()}.mp3")
    output_file.parent.mkdir(parents=True, exist_ok=True)

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_file))

    return output_file.resolve()

async def get_time() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


@dp.message(TTSForm.waiting_for_text)
async def handle_text_for_tts(message: Message, state: FSMContext):
    text = message.text
    if not text:
        await message.answer("Пожалуйста, отправь текст.")
        return
    elif len(text) > 2000:

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🎧 Озвучить текст снова", callback_data="tts_button")],
                [InlineKeyboardButton(text="Меню 📋", callback_data="menu_button")]
            ]
        )

        await state.clear()

        await message.answer(
            "Текст слишком длинный. Пожалуйста, отправь текст короче 2000 символов.",
            reply_markup=keyboard)

        return

    await message.answer(
        "Обрабатываю текст 🔄"
    )

    user_id = message.from_user.id


    try:
        output_file_path = await text_to_mp3_converter(text, user_id)
    except NoAudioReceived:

        try:
            await asyncio.sleep(1)
            output_file_path = await text_to_mp3_converter(text, user_id)
        except Exception:
            logging.exception("Ошибка озвучки после повторной попытки из за noAudioReceived")
            await message.answer("Во время озвучки возникла непредвиденная ошибка.\nПопробуйте выбрать другой голос.")
            await state.clear()
            return

    except Exception:
        logging.exception("Ошибка озвучки (Exception)")
        await message.answer("Во время озвучки возникла непредвиденная ошибка.\nПопробуйте выбрать другой голос.")
        await state.clear()
        return

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Меню 📋", callback_data="menu_button")]
        ]
    )

    await message.answer(
        "Ваш файл готов! 🎧\n"
        "Спасибо за использование нашего бота!",
    )


    await message.answer_document(
        document = FSInputFile(output_file_path, filename = f'@ozvucher_bot {await get_time()}.mp3'),
        reply_markup=keyboard
    )

    # VOICE MESSAGE
    # await message.answer_voice(
    #     voice=FSInputFile(output_file_path, filename=f"@ozvucher_bot {await get_time()}.mp3"),
    #     reply_markup=keyboard
    # )

    try:
        output_file_path.unlink()
    except FileNotFoundError:
        pass


    await state.clear()


async def main() -> None:
    await users_db.init_db()
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())

