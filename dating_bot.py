import logging
import sqlite3
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# ВСТАВ СВІЙ ТОКЕН ТУТ
API_TOKEN = 'ТВІЙ_ТОКЕН_ТУТ'

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# --- ПРАЦЯ З БАЗОЮ ДАНИХ ---
def init_db():
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS profiles 
                      (user_id INTEGER PRIMARY KEY, name TEXT, bio TEXT)''')
    conn.commit()
    conn.close()

def save_profile(user_id, name, bio):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO profiles (user_id, name, bio) VALUES (?, ?, ?)", 
                   (user_id, name, bio))
    conn.commit()
    conn.close()

def get_profile(user_id):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name, bio FROM profiles WHERE user_id = ?", (user_id,))
    data = cursor.fetchone()
    conn.close()
    return data

def get_all_profiles(exclude_id):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name, bio FROM profiles WHERE user_id != ?", (exclude_id,))
    data = cursor.fetchall()
    conn.close()
    return data

# --- КЛАВІАТУРА ---
def main_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Дивитися анкети 🔥")
    builder.button(text="Моя анкета 👤")
    builder.button(text="Створити/Змінити анкету 📝")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

# --- ОБРОБНИКИ ---
@dp.message(Command("start"))
async def start(message: types.Message):
    init_db()
    await message.answer("Вітаємо у Жмеринка Знайомства! ❤️", reply_markup=main_kb())

@dp.message(F.text == "Створити/Змінити анкету 📝")
async def ask_reg(message: types.Message):
    await message.answer("Напиши своє ім'я та інформацію про себе одним повідомленням!")

@dp.message(F.text == "Моя анкета 👤")
async def my_profile(message: types.Message):
    user = get_profile(message.from_user.id)
    if user:
        await message.answer(f"Твоя анкета:\n👤 Ім'я: {user[0]}\nℹ️ Про себе: {user[1]}")
    else:
        await message.answer("У тебе ще немає анкеті. Натисни 'Створити/Змінити анкету 📝'")

@dp.message(F.text == "Дивитися анкети 🔥")
async def view_others(message: types.Message):
    profiles = get_all_profiles(message.from_user.id)
    if not profiles:
        await message.answer("Поки що нікого немає. Будь першим!")
    else:
        for name, bio in profiles:
            await message.answer(f"Анкета:\n👤 {name}\nℹ️ {bio}")

# Збереження анкеті (будь-який текст, крім команд)
@dp.message(lambda m: m.text and not m.text.startswith('/') and m.text not in ["Дивитися анкети 🔥", "Моя анкета 👤", "Створити/Змінити анкету 📝"])
async def handle_reg(message: types.Message):
    save_profile(message.from_user.id, message.from_user.full_name, message.text)
    await message.answer("Анкету збережено в базу даних! ✅", reply_markup=main_kb())

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
