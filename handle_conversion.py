

import asyncio
import logging
from datetime import datetime
from pathlib import Path

import edge_tts
from edge_tts.exceptions import NoAudioReceived

from aiogram import F, Router
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import users_db

router = Router()


# Состояния переносим сюда, так как они используются только в этом модуле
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


@router.callback_query(F.data == "tts_button")
async def process_tts_button(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(TTSForm.waiting_for_text)
    await callback.message.answer(
        "Отправь мне текст, который нужно озвучить.\n",
        reply_markup=get_main_keyboard()
    )


async def get_time() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


async def text_to_mp3_converter(text: str, user_id: int) -> Path:
    voice, _, _, _, _ = await users_db.get_user_voice_info(user_id)

    output_file = Path(f"output/{str(user_id)}_{await get_time()}.mp3")
    output_file.parent.mkdir(parents=True, exist_ok=True)

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_file))

    return output_file.resolve()


@router.message(TTSForm.waiting_for_text)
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

    await message.answer("Обрабатываю текст 🔄")

    user_id = message.from_user.id
    user_format = await users_db.get_user_format(user_id)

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

    ## SENDING THE RESULT TO USER
    if user_format == "voice":
        await message.answer_voice(
            voice=FSInputFile(output_file_path, filename=f"@ozvucher_bot {await get_time()}.mp3"),
            reply_markup=keyboard
        )
    else:
        await message.answer_document(
            document=FSInputFile(output_file_path, filename=f'@ozvucher_bot {await get_time()}.mp3'),
            reply_markup=keyboard
        )

    ## DELETING THE OUTPUT FILE FROM LOCAL STORAGE
    try:
        output_file_path.unlink()
    except FileNotFoundError:
        pass

    await state.clear()