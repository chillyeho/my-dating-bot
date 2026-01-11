import logging
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# Налаштування логів
logging.basicConfig(level=logging.INFO)

# ТОКЕН (встав свій)
API_TOKEN = 'ТВІЙ_ТОКЕН_ТУТ'

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# --- РОБОТА З БАЗОЮ ДАНИХ ---
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            name TEXT,
            age INTEGER,
            description TEXT
        )
    ''')
    conn.commit()
    conn.close()

def add_user(user_id, name, age, description):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO users VALUES (?, ?, ?, ?)', (user_id, name, age, description))
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_all_users():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users')
    users = cursor.fetchall()
    conn.close()
    return users

# --- КЛАВІАТУРИ ---
def main_menu_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Дивитися анкети 🔥")
    builder.button(text="Моя анкета 👤")
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

# --- ОБРОБНИКИ ---
@dp.message(Command("start"))
async def start(message: types.Message):
    init_db()
    await message.answer("Привіт! Це бот знайомств Жмеринки. Створи анкету, щоб почати.", reply_markup=main_menu_kb())

@dp.message(F.text == "Моя анкета 👤")
async def my_profile(message: types.Message):
    user = get_user(message.from_user.id)
    if user:
        await message.answer(f"Твоя анкета:\nІм'я: {user[1]}\nВік: {user[2]}\nПро себе: {user[3]}")
    else:
        await message.answer("У тебе ще немає анкети. Напиши /reg, щоб створити її.")

@dp.message(Command("reg"))
async def register(message: types.Message):
    await message.answer("Як тебе звати? (Напиши просто ім'я)")

# Спрощений приклад реєстрації (можна розширити через State)
@dp.message(F.text.regexp(r'^[А-Яа-яЁёA-Za-z]+$'))
async def process_name(message: types.Message):
    add_user(message.from_user.id, message.text, 20, "Цікава людина")
    await message.answer(f"Анкету створено! Тепер натисни 'Моя анкета 👤'.", reply_markup=main_menu_kb())

@dp.message(F.text == "Дивитися анкети 🔥")
async def view_profiles(message: types.Message):
    users = get_all_users()
    if len(users) > 1:
        for u in users:
            if u[0] != message.from_user.id:
                await message.answer(f"Анкета:\nІм'я: {u[1]}\nВік: {u[2]}\nПро себе: {u[3]}")
    else:
        await message.answer("Поки що нікого немає, крім тебе.")

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
