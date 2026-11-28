import asyncio
import edge_tts

from voices_db import init_voices_db, save_voice, is_voices_db_empty


async def sync_voices():
    """Загружает русские и английские голоса из edge-tts и сохраняет в базу."""
    await init_voices_db()

    if not await is_voices_db_empty():
        print("База голосов уже заполнена. Пропускаю синхронизацию.")
        return

    print("Загружаю голоса из edge-tts...")
    voices = await edge_tts.list_voices()

    count_ru = 0
    count_en = 0

    for voice in voices:
        locale = voice["Locale"]

        # Русские голоса
        if locale.startswith("ru-RU"):
            await save_voice(
                short_name=voice["ShortName"],
                gender=voice["Gender"],
                categories=voice["VoiceTag"]["ContentCategories"],
                personalities=voice["VoiceTag"]["VoicePersonalities"],
            )
            count_ru += 1

        # Английские голоса (США, Великобритания, Австралия и т.д.)
        elif locale.startswith("en-"):
            await save_voice(
                short_name=voice["ShortName"],
                gender=voice["Gender"],
                categories=voice["VoiceTag"]["ContentCategories"],
                personalities=voice["VoiceTag"]["VoicePersonalities"],
            )
            count_en += 1

    print(f"Сохранено {count_ru} русских и {count_en} английских голосов в voices.db")


if __name__ == "__main__":
    asyncio.run(sync_voices())