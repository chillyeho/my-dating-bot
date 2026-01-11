import asyncio
import sqlite3
import time
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

# ДАНІ БОТА
API_TOKEN = '8209459457:AAHp4gZW4V9CdXgLoQ6ANNgeD-c4wI8B0vE'
ADMIN_ID = 6803529184 

bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class AdminStates(StatesGroup):
    wait_for_broadcast = State()

class Form(StatesGroup):
    name, age, sex, interest, photo, about, confirm = State(), State(), State(), State(), State(), State(), State()

def init_db():
    conn = sqlite3.connect("new_vinchik.db")
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY, name TEXT, age INTEGER, sex TEXT, 
        interest TEXT, photo TEXT, about TEXT, banned INTEGER DEFAULT 0)""")
    cur.execute("CREATE TABLE IF NOT EXISTS likes (from_id INTEGER, to_id INTEGER)")
    cur.execute("CREATE TABLE IF NOT EXISTS cooldowns (user_id INTEGER, target_id INTEGER, expire_time INTEGER)")
    conn.commit()
    conn.close()

def main_kb(user_id):
    kb = ReplyKeyboardBuilder()
    kb.button(text="Дивитися анкети 🔥")
    kb.button(text="Моя анкета 👤")
    kb.button(text="Хто мене лайкнув? ❤️‍🔥")
    if user_id == ADMIN_ID:
        kb.button(text="Адмін-панель 🛠")
    kb.adjust(2)
    return kb.as_markup(resize_keyboard=True)

# --- АДМІН-ПАНЕЛЬ ---
@dp.message(F.text == "Адмін-панель 🛠")
async def admin_panel(msg: types.Message):
    if msg.from_user.id != ADMIN_ID: return
    kb = ReplyKeyboardBuilder()
    kb.button(text="Кількість користувачів 📊")
    kb.button(text="Усі користувачі (ID/Теги) 📋")
    kb.button(text="Список забанених 🚫")
    kb.button(text="Розсилка 📢")
    kb.button(text="Назад у головне меню 🏠")
    kb.adjust(1)
    await msg.answer("Адмін-панель активована:", reply_markup=kb.as_markup(resize_keyboard=True))

@dp.message(F.text == "Кількість користувачів 📊")
async def count_u(msg: types.Message):
    if msg.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users"); count = cur.fetchone()[0]; conn.close()
    await msg.answer(f"У боті зараз: **{count}** користувачів.")

@dp.message(F.text == "Розсилка 📢")
async def br_start(msg: types.Message, state: FSMContext):
    if msg.from_user.id != ADMIN_ID: return
    await msg.answer("Напишіть текст для розсилки або натисніть /cancel:")
    await state.set_state(AdminStates.wait_for_broadcast)

@dp.message(AdminStates.wait_for_broadcast)
async def br_proc(msg: types.Message, state: FSMContext):
    if msg.text == "/cancel": 
        await state.clear(); return await admin_panel(msg)
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT id FROM users"); users = cur.fetchall(); conn.close()
    count = 0
    for u in users:
        try: 
            await bot.send_message(u[0], msg.text)
            count += 1
            await asyncio.sleep(0.05)
        except: pass
    await msg.answer(f"Розсилка завершена! Отримали: {count} осіб."); await state.clear()

# --- СКАРГИ (ОНОВЛЕНО: ТЕПЕР ПРИХОДИТЬ ПОВНИЙ ПРОФІЛЬ) ---
@dp.callback_query(F.data.startswith("report_"))
async def report_user(call: types.CallbackQuery):
    target_id = int(call.data.split("_")[1])
    
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (target_id,))
    target = cur.fetchone(); conn.close()
    
    if target:
        kb = InlineKeyboardBuilder()
        kb.button(text="Забанити порушника 🚫", callback_data=f"admin_ban_{target_id}")
        
        report_text = (
            f"⚠️ **НОВА СКАРГА!**\n"
            f"Від: `{call.from_user.id}`\n\n"
            f"**Анкета порушника:**\n"
            f"Ім'я: {target[1]}, {target[2]} років\n"
            f"Про себе: {target[6]}\n"
            f"ID: `{target[0]}`"
        )
        
        await bot.send_photo(
            ADMIN_ID, 
            photo=target[5], 
            caption=report_text, 
            reply_markup=kb.as_markup(),
            parse_mode="Markdown"
        )
    
    await call.answer("Скаргу надіслано адміну. Дякуємо!", show_alert=True)

# --- ПОШУК ---
async def find_profiles(msg_or_call, user_id):
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("DELETE FROM cooldowns WHERE expire_time <= ?", (int(time.time()),))
    conn.commit()
    cur.execute("SELECT sex, interest, banned FROM users WHERE id = ?", (user_id,))
    me = cur.fetchone()
    if not me or me[2] == 1:
        conn.close()
        return await bot.send_message(user_id, "Створи анкету.")
    
    if me[1] == "both":
        q = "SELECT * FROM users WHERE id != ? AND banned = 0 AND id NOT IN (SELECT target_id FROM cooldowns WHERE user_id = ?) ORDER BY RANDOM() LIMIT 1"
        p = (user_id, user_id)
    else:
        q = "SELECT * FROM users WHERE id != ? AND sex = ? AND banned = 0 AND id NOT IN (SELECT target_id FROM cooldowns WHERE user_id = ?) ORDER BY RANDOM() LIMIT 1"
        p = (user_id, me[1], user_id)

    cur.execute(q, p); res = cur.fetchone(); conn.close()
    if not res:
        txt = "Анкети закінчилися. Спробуй через хвилину! ⏳"
        return await (msg_or_call.answer(txt) if isinstance(msg_or_call, types.Message) else msg_or_call.message.answer(txt))
    
    kb = InlineKeyboardBuilder()
    kb.button(text="❤️", callback_data=f"like_{res[0]}")
    kb.button(text="👎", callback_data=f"next_{res[0]}")
    kb.button(text="Скаржитися 🚩", callback_data=f"report_{res[0]}")
    kb.adjust(2, 1)
    await bot.send_photo(user_id, res[5], caption=f"{res[1]}, {res[2]}\n{res[6]}", reply_markup=kb.as_markup())

# --- РЕЄСТРАЦІЯ ---
@dp.message(Command("start"))
@dp.message(F.text == "Заповнити заново ❌")
async def reg_start(msg: types.Message, state: FSMContext):
    await state.clear(); await msg.answer("Як тебе звати?", reply_markup=types.ReplyKeyboardRemove()); await state.set_state(Form.name)

@dp.message(Form.name)
async def reg_n(msg: types.Message, state: FSMContext):
    await state.update_data(name=msg.text); await msg.answer("Скільки років?"); await state.set_state(Form.age)

@dp.message(Form.age)
async def reg_a(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введи число!")
    await state.update_data(age=int(msg.text))
    kb = ReplyKeyboardBuilder(); kb.button(text="Я хлопець 👨"); kb.button(text="Я дівчина 👩")
    await msg.answer("Твоя стать?", reply_markup=kb.as_markup(resize_keyboard=True)); await state.set_state(Form.sex)

@dp.message(Form.sex)
async def reg_s(msg: types.Message, state: FSMContext):
    if msg.text not in ["Я хлопець 👨", "Я дівчина 👩"]: return await msg.answer("Натисни кнопку!")
    sex = "male" if "хлопець" in msg.text.lower() else "female"; await state.update_data(sex=sex)
    kb = ReplyKeyboardBuilder(); kb.button(text="Хлопці 👨"); kb.button(text="Дівчата 👩"); kb.button(text="Без різниці 🌈")
    await msg.answer("Хто цікавить?", reply_markup=kb.as_markup(resize_keyboard=True)); await state.set_state(Form.interest)

@dp.message(Form.interest)
async def reg_i(msg: types.Message, state: FSMContext):
    if msg.text not in ["Хлопці 👨", "Дівчата 👩", "Без різниці 🌈"]: return await msg.answer("Натисни кнопку!")
    i = "male" if "Хлопці" in msg.text else "female" if "Дівчата" in msg.text else "both"
    await state.update_data(interest=i); await msg.answer("Надішли фото:", reply_markup=types.ReplyKeyboardRemove()); await state.set_state(Form.photo)

@dp.message(F.photo, Form.photo)
async def reg_p(msg: types.Message, state: FSMContext):
    await state.update_data(photo=msg.photo[-1].file_id); await msg.answer("Про себе:"); await state.set_state(Form.about)

@dp.message(Form.about)
async def reg_c(msg: types.Message, state: FSMContext):
    await state.update_data(about=msg.text); d = await state.get_data()
    kb = ReplyKeyboardBuilder(); kb.button(text="Так ✅"); kb.button(text="Заповнити заново ❌")
    await bot.send_photo(msg.chat.id, d['photo'], caption=f"{d['name']}, {d['age']}\n{d['about']}", reply_markup=kb.as_markup(resize_keyboard=True))
    await state.set_state(Form.confirm)

@dp.message(Form.confirm, F.text == "Так ✅")
async def reg_save(msg: types.Message, state: FSMContext):
    d = await state.get_data(); conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO users VALUES (?, ?, ?, ?, ?, ?, ?, 0)", (msg.from_user.id, d['name'], d['age'], d['sex'], d['interest'], d['photo'], d['about']))
    conn.commit(); conn.close(); await msg.answer("Готово!", reply_markup=main_kb(msg.from_user.id)); await state.clear()

# --- КНОПКИ АДМІНА ---
@dp.callback_query(F.data.startswith("admin_ban_"))
async def admin_ban_cb(call: types.CallbackQuery):
    uid = call.data.split("_")[2]
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("UPDATE users SET banned = 1 WHERE id = ?", (uid,)); conn.commit(); conn.close()
    await call.answer("Забанено!"); await call.message.reply(f"Користувач ID {uid} успішно заблокований.")

@dp.callback_query(F.data.startswith("admin_unban_"))
async def admin_unban_cb(call: types.CallbackQuery):
    uid = call.data.split("_")[2]
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("UPDATE users SET banned = 0 WHERE id = ?", (uid,)); conn.commit(); conn.close()
    await call.answer("Розбанено!"); await call.message.reply(f"Користувач ID {uid} розбанений.")

# --- УСІ ІНШІ ОБРОБНИКИ ---
@dp.message(F.text == "Дивитися анкети 🔥")
async def start_searching(msg: types.Message): await find_profiles(msg, msg.from_user.id)

@dp.message(F.text == "Моя анкета 👤")
async def my_p(msg: types.Message):
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (msg.from_user.id,)); u = cur.fetchone(); conn.close()
    if u:
        kb = ReplyKeyboardBuilder(); kb.button(text="Заповнити заново ❌"); kb.button(text="Видалити анкету 🗑")
        kb.button(text="Назад у головне меню 🏠"); kb.adjust(2, 1)
        await bot.send_photo(msg.chat.id, u[5], caption=f"{u[1]}, {u[2]}\n{u[6]}", reply_markup=kb.as_markup(resize_keyboard=True))

@dp.message(F.text == "Видалити анкету 🗑")
async def del_p(msg: types.Message):
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE id = ?", (msg.from_user.id,)); conn.commit(); conn.close()
    await msg.answer("Анкету видалено. Натисніть /start.", reply_markup=types.ReplyKeyboardRemove())

@dp.message(F.text == "Хто мене лайкнув? ❤️‍🔥")
async def liked_m(msg: types.Message):
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT from_id FROM likes WHERE to_id = ? LIMIT 1", (msg.from_user.id,))
    res = cur.fetchone()
    if not res: return await msg.answer("Поки нікого.")
    cur.execute("SELECT * FROM users WHERE id = ?", (res[0],)); u = cur.fetchone()
    cur.execute("DELETE FROM likes WHERE from_id = ? AND to_id = ?", (res[0], msg.from_user.id))
    conn.commit(); conn.close()
    kb = InlineKeyboardBuilder(); kb.button(text="Написати 💌", url=f"tg://user?id={u[0]}"); kb.button(text="Далі ➡️", callback_data="check_likes")
    await bot.send_photo(msg.chat.id, u[5], caption=f"Ти сподобався цій людині!\n\n{u[1]}, {u[2]}", reply_markup=kb.as_markup())

@dp.callback_query(F.data == "check_likes")
async def check_l(call: types.CallbackQuery): await call.message.delete(); await liked_m(call.message)

@dp.callback_query(F.data.startswith("like_"))
async def l_cb(call: types.CallbackQuery):
    tid = int(call.data.split("_")[1])
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("INSERT INTO likes (from_id, to_id) VALUES (?, ?)", (call.from_user.id, tid))
    cur.execute("INSERT INTO cooldowns VALUES (?, ?, ?)", (call.from_user.id, tid, int(time.time()) + 60))
    conn.commit(); conn.close()
    try: await bot.send_message(tid, "Ти комусь сподобався! ❤️‍🔥")
    except: pass
    await call.message.delete(); await find_profiles(call, call.from_user.id)

@dp.callback_query(F.data.startswith("next_"))
async def n_cb(call: types.CallbackQuery):
    tid = int(call.data.split("_")[1])
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("INSERT INTO cooldowns VALUES (?, ?, ?)", (call.from_user.id, tid, int(time.time()) + 60))
    conn.commit(); conn.close()
    await call.message.delete(); await find_profiles(call, call.from_user.id)

@dp.message(F.text == "Усі користувачі (ID/Теги) 📋")
async def list_users(msg: types.Message):
    if msg.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT id, name, banned FROM users LIMIT 50"); users = cur.fetchall(); conn.close()
    for u in users:
        status = "❌" if u[2] == 1 else "✅"
        kb = InlineKeyboardBuilder()
        kb.button(text="Забанити 🚫", callback_data=f"admin_ban_{u[0]}")
        await msg.answer(f"{status} {u[1]} | ID: `{u[0]}`", reply_markup=kb.as_markup())

@dp.message(F.text == "Список забанених 🚫")
async def list_banned(msg: types.Message):
    if msg.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect("new_vinchik.db"); cur = conn.cursor()
    cur.execute("SELECT id, name FROM users WHERE banned = 1"); users = cur.fetchall(); conn.close()
    if not users: return await msg.answer("Немає забанених.")
    for u in users:
        kb = InlineKeyboardBuilder()
        kb.button(text="Розбанити 🔓", callback_data=f"admin_unban_{u[0]}")
        await msg.answer(f"👤 {u[1]} | ID: `{u[0]}`", reply_markup=kb.as_markup())

@dp.message(F.text == "Назад у головне меню 🏠")
async def go_back(msg: types.Message): await msg.answer("Меню:", reply_markup=main_kb(msg.from_user.id))

async def main():
    init_db(); await bot.delete_webhook(drop_pending_updates=True); await dp.start_polling(bot)

if __name__ == "__main__": asyncio.run(main())