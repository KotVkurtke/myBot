import telebot
from telebot import types
import sqlite3
from datetime import datetime, timedelta
import threading
import time
import os

# --- НАСТРОЙКИ ---
TOKEN = '9121264306:AAGPL5a5gFbIP8W0az4Gy511ypA3DqlW0oA'  # Вставь токен от BotFather
bot = telebot.TeleBot(TOKEN)

# --- БАЗА ДАННЫХ ---
def init_db():
    conn = sqlite3.connect('physics.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, streak INTEGER, last_date TEXT, current_lesson INTEGER)''')
    conn.commit()
    conn.close()

init_db()

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---
def get_lessons():
    with open('lessons.txt', 'r', encoding='utf-8') as f:
        return [line.strip() for line in f.readlines()]

def get_user(user_id):
    conn = sqlite3.connect('physics.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = c.fetchone()
    conn.close()
    if not user:
        conn = sqlite3.connect('physics.db')
        c = conn.cursor()
        c.execute("INSERT INTO users VALUES (?, 0, ?, 0)", (user_id, datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        conn.close()
        return (user_id, 0, datetime.now().strftime("%Y-%m-%d"), 0)
    return user

def update_user(user_id, streak, current_lesson):
    conn = sqlite3.connect('physics.db')
    c = conn.cursor()
    c.execute("UPDATE users SET streak=?, last_date=?, current_lesson=? WHERE user_id=?",
              (streak, datetime.now().strftime("%Y-%m-%d"), current_lesson, user_id))
    conn.commit()
    conn.close()

# --- КОМАНДЫ БОТА ---
@bot.message_handler(commands=['start'])
def start(message):
    user = get_user(message.chat.id)
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton('📖 Мой прогресс')
    btn2 = types.KeyboardButton('✅ Пройти урок')
    btn3 = types.KeyboardButton('🔥 Моя серия')
    markup.add(btn1, btn2, btn3)
    
    bot.send_message(message.chat.id, 
        f"Привет, боец! Я твой личный тренер по физике.\n"
        f"Твой текущий урок: {user[3] + 1}. \n"
        f"Нажми 'Пройти урок', когда будешь готов.", 
        reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == '📖 Мой прогресс')
def progress(message):
    user = get_user(message.chat.id)
    lessons = get_lessons()
    current = user[3]
    if current >= len(lessons):
        bot.send_message(message.chat.id, "🎉 Ты прошел ВСЕ уроки! Теперь ОГЭ тебе не страшен.")
        return
    
    # Полоска прогресса
    total = len(lessons)
    filled = int((current / total) * 10)
    bar = "█" * filled + "░" * (10 - filled)
    
    text = f"📊 Твой прогресс: [{bar}] {current}/{total}\n\n"
    text += f"Следующий урок: **{lessons[current]}**\n"
    bot.send_message(message.chat.id, text, parse_mode='Markdown')

@bot.message_handler(func=lambda message: message.text == '🔥 Моя серия')
def streak(message):
    user = get_user(message.chat.id)
    last_date = datetime.strptime(user[2], "%Y-%m-%d").date()
    today = datetime.now().date()
    
    # Проверка, не сгорела ли серия
    if (today - last_date).days > 1:
        update_user(message.chat.id, 0, user[3])
        bot.send_message(message.chat.id, "💀 Твоя серия сгорела! Ты пропустил день. Начинай заново.")
    else:
        bot.send_message(message.chat.id, f"🔥 Твоя серия: {user[1]} дней подряд! Не смей останавливаться.")

@bot.message_handler(func=lambda message: message.text == '✅ Пройти урок')
def complete_lesson(message):
    user = get_user(message.chat.id)
    lessons = get_lessons()
    current = user[3]
    streak = user[1]
    
    if current >= len(lessons):
        bot.send_message(message.chat.id, "Ты уже все прошел, умник!")
        return

    last_date = datetime.strptime(user[2], "%Y-%m-%d").date()
    today = datetime.now().date()
    
    # Логика серии
    if (today - last_date).days == 1:
        streak += 1
    elif (today - last_date).days > 1:
        streak = 1 # Серия сгорела, начинаем с 1
    # Если today == last_date, серия не меняется (уже занимался сегодня)

    new_current = current + 1
    update_user(message.chat.id, streak, new_current)
    
    bot.send_message(message.chat.id, 
        f"✅ Урок пройден: {lessons[current]}\n"
        f"🔥 Твоя серия: {streak} дней!\n"
        f"Следующий урок: {lessons[new_current] if new_current < len(lessons) else 'ВСЕ ПРОЙДЕНО!'}")

# --- НАПОМИНАНИЯ (Каждый день в 19:00) ---
def send_reminders():
    while True:
        now = datetime.now()
        # Если время 19:00 (можно поменять)
        if now.hour == 19 and now.minute == 0:
            conn = sqlite3.connect('physics.db')
            c = conn.cursor()
            c.execute("SELECT user_id, current_lesson FROM users")
            users = c.fetchall()
            conn.close()
            
            lessons = get_lessons()
            for uid, current in users:
                if current < len(lessons):
                    try:
                        bot.send_message(uid, 
                            f"🚨 ЭЙ! Ты горишь в огне! 🔥\n"
                            f"Твой следующий урок: **{lessons[current]}**.\n"
                            f"Это займет 10 минут. Не ленись, иначе серия сгорит!")
                    except:
                        pass
            time.sleep(60) # Ждем минуту, чтобы не спамить
        time.sleep(30)

# Запуск напоминаний в отдельном потоке
threading.Thread(target=send_reminders, daemon=True).start()

print("Бот запущен...")
bot.polling(none_stop=True)
