import telebot
import sqlite3
from flask import Flask
from threading import Thread
import os

# --- FLASK SERVER FOR RENDER ---
app = Flask('')

@app.route('/')
def home():
    return "Bot is Running 24/7!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# --- BOT SETUP ---
# Token hum Render ke Environment Variable se uthayenge (Security ke liye)
TOKEN = os.environ.get('BOT_TOKEN')
bot = telebot.TeleBot(TOKEN)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('chat.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (user_id INTEGER PRIMARY KEY, partner_id INTEGER, status TEXT)''')
    conn.commit()
    conn.close()

init_db()

def get_db_connection():
    return sqlite3.connect('chat.db')

# --- BOT LOGIC ---

@bot.message_handler(commands=['start'])
def start(message):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, status) VALUES (?, ?)", (message.chat.id, 'idle'))
    conn.commit()
    conn.close()
    
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("🔎 Find Partner")
    bot.send_message(message.chat.id, "Welcome! Anonymous chat start karne ke liye button dabayein.", reply_markup=markup)

@bot.message_handler(func=lambda m: m.text == "🔎 Find Partner")
def find_partner(message):
    uid = message.chat.id
    conn = get_db_connection()
    c = conn.cursor()
    
    # Check if already in chat
    c.execute("SELECT status FROM users WHERE user_id=?", (uid,))
    user = c.fetchone()
    if user and user[0] == 'chatting':
        bot.send_message(uid, "Aap pehle se hi kisi se baat kar rahe hain. /stop karein naye partner ke liye.")
        return

    bot.send_message(uid, "Partner dhoond raha hoon... please wait.")
    c.execute("UPDATE users SET status='searching' WHERE user_id=?", (uid,))
    conn.commit()

    # Search for someone else who is 'searching'
    c.execute("SELECT user_id FROM users WHERE status='searching' AND user_id != ? LIMIT 1", (uid,))
    partner = c.fetchone()

    if partner:
        pid = partner[0]
        c.execute("UPDATE users SET status='chatting', partner_id=? WHERE user_id=?", (pid, uid))
        c.execute("UPDATE users SET status='chatting', partner_id=? WHERE user_id=?", (uid, pid))
        conn.commit()
        
        markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("❌ End Chat", "➡️ Next Partner")
        
        bot.send_message(uid, "Partner mil gaya! Hello bolewin...", reply_markup=markup)
        bot.send_message(pid, "Partner mil gaya! Baat shuru karein...", reply_markup=markup)
    
    conn.close()

@bot.message_handler(func=lambda m: m.text in ["❌ End Chat", "/stop"])
def stop_chat(message):
    uid = message.chat.id
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT partner_id FROM users WHERE user_id=?", (uid,))
    res = c.fetchone()
    
    if res and res[0]:
        pid = res[0]
        c.execute("UPDATE users SET status='idle', partner_id=NULL WHERE user_id=?", (uid,))
        c.execute("UPDATE users SET status='idle', partner_id=NULL WHERE user_id=?", (pid,))
        conn.commit()
        bot.send_message(uid, "Chat khatam ho gayi.")
        bot.send_message(pid, "Partner ne chat end kar di.")
    else:
        bot.send_message(uid, "Aap kisi chat mein nahi hain.")
    conn.close()

@bot.message_handler(func=lambda m: m.text == "➡️ Next Partner")
def next_partner(message):
    stop_chat(message)
    find_partner(message)

# Handle Messages (Text, Photos, etc.)
@bot.message_handler(func=lambda m: True, content_types=['text', 'photo', 'video', 'sticker'])
def forward_msg(message):
    uid = message.chat.id
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT partner_id, status FROM users WHERE user_id=?", (uid,))
    res = c.fetchone()
    
    if res and res[1] == 'chatting' and res[0]:
        pid = res[0]
        try:
            if message.text:
                bot.send_message(pid, message.text)
            elif message.photo:
                bot.send_photo(pid, message.photo[-1].file_id)
            elif message.video:
                bot.send_video(pid, message.video.file_id)
            elif message.sticker:
                bot.send_sticker(pid, message.sticker.file_id)
        except:
            bot.send_message(uid, "Message nahi bheja ja saka.")
    elif res and res[1] == 'searching':
        bot.send_message(uid, "Abhi partner dhoond raha hoon...")
    else:
        bot.send_message(uid, "Pehle chat shuru karein '🔎 Find Partner' par click karke.")
    conn.close()

if __name__ == "__main__":
    keep_alive()
    bot.infinity_polling()
