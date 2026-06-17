import asyncio
import logging
import os
from dotenv import load_dotenv
from datetime import datetime
from openai import OpenAI
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.keyboard import InlineKeyboardBuilder

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
CHANNEL_ID = os.getenv("CHANNEL_ID")
ADMIN_ID = 1563083959
DATA_FILE = 'bot_state.txt'

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
bot = Bot(token=os.getenv("TELEGRAM_TOKEN"))
dp = Dispatcher()

def save_state(date_str, msg_id, full_text):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        f.write(f"{date_str}\n{msg_id}\n{full_text}")

def load_state():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                if len(lines) >= 3:
                    date_str = lines[0].strip()
                    msg_id = int(lines[1].strip())
                    full_text = "".join(lines[2:]).strip()
                    return date_str, msg_id, full_text
        except (ValueError, IndexError):
            return None, None, ""
    return None, None, ""

async def generate_example(word):
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(None, lambda: client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Create one natural and simple English sentence with the word provided. Return ONLY the sentence text."},
            {"role": "user", "content": word}
        ]
    ))
    return response.choices[0].message.content.strip()


@dp.message(F.text.contains(" - "))
async def handle_proposal(message: Message):
    if message.from_user.id == ADMIN_ID:
        await process_to_channel(message.text)
        await message.reply("✅ Опубліковано!")
    else:
        word_data = message.text.replace(" - ", ":")
        await bot.send_message(
            ADMIN_ID,
            f"📥 Нова пропозиція від @{message.from_user.username or message.from_user.id}:\n`{message.text}`",
            reply_markup=get_approve_kb(message.from_user.id, word_data)
        )
        await message.reply("⏳ Твоя пропозиція відправлена на модерацію.")

# --- ОБРОБКА В КАНАЛ ---
async def process_to_channel(text):
    today = datetime.now().strftime("%Y-%m-%d")
    parts = text.split(" - ")
    if len(parts) < 2: return
    
    eng_word, translation = parts[0].strip(), parts[1].strip()
    sentence = await generate_example(eng_word)
    new_entry = f"• *{eng_word.capitalize()}* — {translation} \n   _{sentence}_"

    saved_date, msg_id, total_text = load_state()

    if saved_date == today and msg_id:
        try:
            updated_text = total_text + f"\n{new_entry}"
            await bot.edit_message_text(chat_id=CHANNEL_ID, message_id=msg_id, text=updated_text, parse_mode="Markdown")
            save_state(today, msg_id, updated_text)
            return
        except TelegramBadRequest:
            pass

    sent_msg = await bot.send_message(chat_id=CHANNEL_ID, text=new_entry, parse_mode="Markdown")
    save_state(today, sent_msg.message_id, new_entry)

async def main():
    print("!!! БОТ ЗАПУСКАЄТЬСЯ (БЕЗ ПРОПУСКІВ) !!!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())