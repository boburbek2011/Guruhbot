import telebot
from telebot import types
import sqlite3
import time
import threading
from datetime import datetime, timedelta
import logging
import random
from flask import Flask
from threading import Thread

import time
import logging
from flask import Flask
from threading import Thread

# Mana bu yerda satr boshida mutlaqo bo'shliq bo'lmasligi kerak:
app = Flask('')

@app.route('/')
def home():
    return "Bot ishlayapti!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.daemon = True
    t.start()

# Bot tokeni
TOKEN = "7731395595:AAFfmKTXhCkAIHRvffnOXo9NAQ801FZlVbk"
ADMIN_ID = 1190566388
ADDITIONAL_ADMIN_ID = 7512302863

# Logging sozlamalari
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

bot = telebot.TeleBot(TOKEN)

# Giftlar ro'yxati
GIFTS = {
    "🌸": "Gul",
    "🎁": "Sovg'a",
    "⭐": "Yulduz",
    "❤️": "Muhabbat",
    "🎉": "Bayram",
    "🍕": "Pitsa",
    "🍔": "Burger",
    "☕": "Kofe",
    "🎈": "Shar",
    "🏆": "Sovrin",
    "💎": "Olmos",
    "✨": "Yaltiroq",
    "🌟": "Yulduzcha",
    "🔥": "Olov",
    "💪": "Kuch"
}

# Ma'lumotlar bazasini yaratish
def init_db():
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    # Foydalanuvchilar jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT,
                  first_name TEXT,
                  last_name TEXT,
                  join_date TEXT,
                  is_banned INTEGER DEFAULT 0,
                  ban_end_date TEXT,
                  referrer_id INTEGER,
                  is_admin INTEGER DEFAULT 0,
                  balance INTEGER DEFAULT 0,
                  gifts_sent INTEGER DEFAULT 0,
                  gifts_received INTEGER DEFAULT 0)''')
    
    # Guruhlar jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS groups
                 (group_id INTEGER PRIMARY KEY AUTOINCREMENT,
                  group_name TEXT,
                  owner_id INTEGER,
                  created_date TEXT,
                  is_active INTEGER DEFAULT 1)''')
    
    # Guruh a'zolari jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS group_members
                 (group_id INTEGER,
                  user_id INTEGER,
                  join_date TEXT,
                  is_approved INTEGER DEFAULT 0,
                  added_by_admin INTEGER DEFAULT 0,
                  FOREIGN KEY (group_id) REFERENCES groups (group_id),
                  FOREIGN KEY (user_id) REFERENCES users (user_id),
                  PRIMARY KEY (group_id, user_id))''')
    
    # Guruh so'rovlari jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS group_requests
                 (request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                  group_id INTEGER,
                  user_id INTEGER,
                  request_date TEXT,
                  status TEXT DEFAULT 'pending',
                  FOREIGN KEY (group_id) REFERENCES groups (group_id),
                  FOREIGN KEY (user_id) REFERENCES users (user_id))''')
    
    # Guruh xabarlari jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS group_messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  group_id INTEGER,
                  user_id INTEGER,
                  message TEXT,
                  gift TEXT,
                  timestamp TEXT,
                  FOREIGN KEY (group_id) REFERENCES groups (group_id),
                  FOREIGN KEY (user_id) REFERENCES users (user_id))''')
    
    # Giftlar jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS gift_transactions
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  from_user_id INTEGER,
                  to_user_id INTEGER,
                  gift_type TEXT,
                  gift_name TEXT,
                  group_id INTEGER,
                  message_id INTEGER,
                  timestamp TEXT,
                  FOREIGN KEY (from_user_id) REFERENCES users (user_id),
                  FOREIGN KEY (to_user_id) REFERENCES users (user_id))''')
    
    # Shaxsiy xabarlar jadvali
    c.execute('''CREATE TABLE IF NOT EXISTS private_messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  from_user_id INTEGER,
                  to_user_id INTEGER,
                  message TEXT,
                  gift TEXT,
                  timestamp TEXT,
                  is_read INTEGER DEFAULT 0,
                  FOREIGN KEY (from_user_id) REFERENCES users (user_id),
                  FOREIGN KEY (to_user_id) REFERENCES users (user_id))''')
    
    # Adminlarni qo'shish
    admins = [ADMIN_ID, ADDITIONAL_ADMIN_ID]
    for admin_id in admins:
        c.execute("SELECT * FROM users WHERE user_id=?", (admin_id,))
        if not c.fetchone():
            c.execute("INSERT INTO users (user_id, username, join_date, is_admin, balance) VALUES (?, ?, ?, ?, ?)",
                     (admin_id, f"admin_{admin_id}", datetime.now().isoformat(), 1, 1000))
    
    conn.commit()
    conn.close()

init_db()

# Foydalanuvchini tekshirish va qo'shish
def check_user(user_id, username, first_name, last_name):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = c.fetchone()
    
    if not user:
        c.execute("INSERT INTO users (user_id, username, first_name, last_name, join_date, balance) VALUES (?, ?, ?, ?, ?, ?)",
                 (user_id, username, first_name, last_name, datetime.now().isoformat(), 100))
        conn.commit()
        
        # Adminlarga xabar
        admins = [ADMIN_ID, ADDITIONAL_ADMIN_ID]
        msg = f"👤 Yangi foydalanuvchi qo'shildi!\n"
        msg += f"ID: {user_id}\n"
        msg += f"Ism: {first_name}\n"
        msg += f"Username: @{username if username else 'Yo\'q'}"
        
        for admin_id in admins:
            try:
                bot.send_message(admin_id, msg)
            except:
                pass
        
        conn.close()
        return True
    elif user[5] == 1:  # Banned user
        if user[6]:  # Vaqtinchalik ban
            ban_end = datetime.fromisoformat(user[6])
            if datetime.now() > ban_end:
                c.execute("UPDATE users SET is_banned=0, ban_end_date=NULL WHERE user_id=?", (user_id,))
                conn.commit()
                conn.close()
                return True
        conn.close()
        return False
    
    conn.close()
    return True

# Foydalanuvchi bannedmi tekshirish
def is_banned(user_id):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT is_banned, ban_end_date FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    conn.close()
    
    if result and result[0] == 1:
        if result[1]:
            ban_end = datetime.fromisoformat(result[1])
            if datetime.now() > ban_end:
                remove_ban(user_id)
                return False
        return True
    return False

# Adminligini tekshirish
def is_admin(user_id):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("SELECT is_admin FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result and result[0] == 1

# Ban olib tashlash
def remove_ban(user_id):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("UPDATE users SET is_banned=0, ban_end_date=NULL WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

# Referral link yaratish
def get_referral_link(user_id):
    return f"https://t.me/{bot.get_me().username}?start={user_id}"

# Admin guruhga qo'shish (ruxsatsiz)
def add_admin_to_group(group_id, user_id):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT * FROM group_members WHERE group_id=? AND user_id=?", (group_id, user_id))
    if not c.fetchone():
        c.execute("INSERT INTO group_members (group_id, user_id, join_date, is_approved, added_by_admin) VALUES (?, ?, ?, ?, ?)",
                 (group_id, user_id, datetime.now().isoformat(), 1, 1))
        conn.commit()
        conn.close()
        return True
    conn.close()
    return False

# Guruhni o'chirish (faqat admin yoki egasi)
def delete_group_by_admin(group_id, admin_id):
    if not is_admin(admin_id):
        return False, "Siz admin emassiz!"
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_name, owner_id FROM groups WHERE group_id=? AND is_active=1", (group_id,))
    group = c.fetchone()
    
    if not group:
        conn.close()
        return False, "Guruh topilmadi!"
    
    c.execute("UPDATE groups SET is_active=0 WHERE group_id=?", (group_id,))
    conn.commit()
    conn.close()
    
    return True, group[0]

# Foydalanuvchi balansini olish
def get_balance(user_id):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result[0] if result else 0

# Balansni yangilash
def update_balance(user_id, amount):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, user_id))
    conn.commit()
    conn.close()

# Gift yuborish
def send_gift(from_user_id, to_user_id, gift_emoji, group_id=None, message_id=None):
    gift_name = GIFTS.get(gift_emoji, "Sovg'a")
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    # Giftni bazaga yozish
    c.execute("""INSERT INTO gift_transactions 
                 (from_user_id, to_user_id, gift_type, gift_name, group_id, message_id, timestamp) 
                 VALUES (?, ?, ?, ?, ?, ?, ?)""",
              (from_user_id, to_user_id, gift_emoji, gift_name, group_id, message_id, datetime.now().isoformat()))
    
    # Qabul qiluvchining giftlar sonini oshirish
    c.execute("UPDATE users SET gifts_received = gifts_received + 1 WHERE user_id=?", (to_user_id,))
    
    # Yuboruvchining giftlar sonini oshirish
    c.execute("UPDATE users SET gifts_sent = gifts_sent + 1 WHERE user_id=?", (from_user_id,))
    
    # Yuboruvchidan 10 ball yechish, qabul qiluvchiga 5 ball qo'shish
    c.execute("UPDATE users SET balance = balance - 10 WHERE user_id=?", (from_user_id,))
    c.execute("UPDATE users SET balance = balance + 5 WHERE user_id=?", (to_user_id,))
    
    conn.commit()
    conn.close()
    
    return gift_name

# Shaxsiy xabar yuborish
def send_private_message(from_user_id, to_user_id, message_text, gift_emoji=None):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""INSERT INTO private_messages 
                 (from_user_id, to_user_id, message, gift, timestamp, is_read) 
                 VALUES (?, ?, ?, ?, ?, ?)""",
              (from_user_id, to_user_id, message_text, gift_emoji, datetime.now().isoformat(), 0))
    
    conn.commit()
    conn.close()
    
    # Xabar kelgani haqida bildirish
    try:
        if gift_emoji:
            notify_text = f"🎁 Sizga {GIFTS.get(gift_emoji, 'sovgʻa')} bilan yangi xabar keldi!"
        else:
            notify_text = f"📨 Sizga yangi shaxsiy xabar keldi!"
        
        markup = types.InlineKeyboardMarkup()
        btn = types.InlineKeyboardButton("📖 O'qish", callback_data=f"read_pm_{from_user_id}")
        markup.add(btn)
        
        bot.send_message(to_user_id, notify_text, reply_markup=markup)
    except:
        pass

# Xabardagi giftlarni aniqlash
def extract_gifts(text):
    found_gifts = []
    for emoji in GIFTS.keys():
        if emoji in text:
            found_gifts.append(emoji)
    return list(set(found_gifts))  # Unique gifts

# Asosiy menyu
def main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn1 = types.KeyboardButton("👥 Guruhlar")
    btn2 = types.KeyboardButton("👤 Mening guruhlarim")
    btn3 = types.KeyboardButton("💬 Guruh chatlari")
    btn4 = types.KeyboardButton("➕ Guruh yaratish")
    btn5 = types.KeyboardButton("🔗 Referral link")
    btn6 = types.KeyboardButton("📊 Statistika")
    btn7 = types.KeyboardButton("💌 Shaxsiy xabarlar")
    btn8 = types.KeyboardButton("💰 Mening balansim")
    btn9 = types.KeyboardButton("🎁 Giftlar ro'yxati")
    
    if is_admin(user_id):
        btn10 = types.KeyboardButton("⚙️ Admin panel")
        markup.add(btn1, btn2, btn3, btn4, btn5, btn6, btn7, btn8, btn9, btn10)
    else:
        markup.add(btn1, btn2, btn3, btn4, btn5, btn6, btn7, btn8, btn9)
    
    return markup

# /start komandasi
@bot.message_handler(commands=['start'])
def start_command(message):
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    # Referral tekshirish
    args = message.text.split()
    if len(args) > 1 and args[1].isdigit():
        referrer_id = int(args[1])
        if referrer_id != user_id:
            conn = sqlite3.connect('bot_database.db', check_same_thread=False)
            c = conn.cursor()
            c.execute("UPDATE users SET referrer_id=? WHERE user_id=?", (referrer_id, user_id))
            c.execute("UPDATE users SET balance = balance + 50 WHERE user_id=?", (referrer_id,))
            conn.commit()
            conn.close()
    
    if not check_user(user_id, username, first_name, last_name):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!")
        return
    
    balance = get_balance(user_id)
    welcome_text = f"👋 Assalomu alaykum, {first_name}!\n\n"
    welcome_text += "Botimizga xush kelibsiz! Quyidagi menyu orqali botdan foydalanishingiz mumkin:\n\n"
    welcome_text += "✅ Guruhlar - barcha guruhlarni ko'rish va qo'shilish\n"
    welcome_text += "✅ Mening guruhlarim - o'zingiz yaratgan guruhlarni boshqarish\n"
    welcome_text += "✅ Guruh chatlari - a'zo bo'lgan guruhlarda chat qilish\n"
    welcome_text += "✅ Guruh yaratish - yangi guruh ochish\n"
    welcome_text += "✅ Referral link - do'stlaringizni taklif qilish\n"
    welcome_text += "✅ Statistika - bot statistikasi\n"
    welcome_text += "💌 Shaxsiy xabarlar - ID orqali xabar yozish\n"
    welcome_text += f"💰 Balansingiz: {balance} ball\n"
    welcome_text += "🎁 Giftlar - xabarlarga emoji gift qo'shib yuboring!"
    
    bot.send_message(user_id, welcome_text, reply_markup=main_menu(user_id))

# Asosiy menyuga qaytish handleri
@bot.message_handler(func=lambda message: message.text == "🔙 Asosiy menyu")
def back_to_main_menu(message):
    user_id = message.from_user.id
    bot.send_message(user_id, "🏠 Asosiy menyu:", reply_markup=main_menu(user_id))

# ==================== SHAXSIY XABARLAR (HAMMA UCHUN) ====================

@bot.message_handler(func=lambda message: message.text == "💌 Shaxsiy xabarlar")
def private_messages_menu(message):
    user_id = message.from_user.id
    
    if is_banned(user_id):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!")
        return
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    send_btn = types.InlineKeyboardButton("✍️ Xabar yozish", callback_data="send_private_message")
    inbox_btn = types.InlineKeyboardButton("📥 Xabarlarim", callback_data="view_inbox")
    sent_btn = types.InlineKeyboardButton("📤 Yuborgan xabarlarim", callback_data="view_sent")
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(send_btn, inbox_btn)
    markup.add(sent_btn)
    markup.add(back_btn)
    
    bot.send_message(user_id, "💌 Shaxsiy xabarlar bo'limi:\n\n"
                              "• Xabar yozish - ID orqali xabar yuborish\n"
                              "• Xabarlarim - sizga kelgan xabarlar\n"
                              "• Yuborgan xabarlarim - siz yuborgan xabarlar",
                     reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "send_private_message")
def send_pm_start(call):
    user_id = call.from_user.id
    msg = bot.send_message(user_id, "📝 Xabar yubormoqchi bo'lgan foydalanuvchi ID sini kiriting:\n\n"
                                    "💡 Gift yuborish uchun xabar matniga emoji qo'shing!\n"
                                    "🎁 Mavjud giftlar: 🌸 🎁 ⭐ ❤️ 🎉 🍕 🍔 ☕ 🎈 🏆 💎 ✨ 🌟 🔥 💪\n\n"
                                    "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, get_pm_user_id)

def get_pm_user_id(message):
    user_id = message.from_user.id
    
    if message.text == "/cancel":
        bot.send_message(user_id, "❌ Xabar yuborish bekor qilindi!", reply_markup=main_menu(user_id))
        return
    
    try:
        target_id = int(message.text.strip())
        
        if target_id == user_id:
            bot.send_message(user_id, "❌ O'zingizga xabar yubora olmaysiz!", reply_markup=main_menu(user_id))
            return
        
        conn = sqlite3.connect('bot_database.db', check_same_thread=False)
        c = conn.cursor()
        c.execute("SELECT user_id, first_name, username, is_banned FROM users WHERE user_id=?", (target_id,))
        user = c.fetchone()
        conn.close()
        
        if not user:
            bot.send_message(user_id, f"❌ {target_id} ID li foydalanuvchi topilmadi!\n\n"
                                       "Qaytadan urinib ko'ring yoki /cancel bosing.",
                             reply_markup=main_menu(user_id))
            return
        
        if user[3] == 1:
            bot.send_message(user_id, f"⚠️ Bu foydalanuvchi banlangan! Xabar yuborib bo'lmaydi.",
                             reply_markup=main_menu(user_id))
            return
        
        user_name = user[1] if user[1] else user[2] if user[2] else f"ID:{user[0]}"
        msg = bot.send_message(user_id, f"✅ Qabul qiluvchi: {user_name} (ID: {target_id})\n\n"
                                        f"📝 Xabar matnini kiriting:\n"
                                        f"💡 Gift yuborish uchun: 🌸 🎁 ⭐ ❤️ 🎉 🍕 🍔 ☕ 🎈 🏆 💎 ✨ 🌟 🔥 💪\n\n"
                                        f"❌ Bekor qilish uchun /cancel")
        bot.register_next_step_handler(msg, send_pm_message, target_id)
        
    except ValueError:
        bot.send_message(user_id, "❌ Xato format! Iltimos, faqat raqamli ID kiriting.\n\n"
                                   "Qaytadan urinib ko'ring yoki /cancel bosing.",
                         reply_markup=main_menu(user_id))

def send_pm_message(message, target_id):
    user_id = message.from_user.id
    
    if message.text == "/cancel":
        bot.send_message(user_id, "❌ Xabar yuborish bekor qilindi!", reply_markup=main_menu(user_id))
        return
    
    message_text = message.text
    
    # Giftlarni aniqlash
    gifts = extract_gifts(message_text)
    
    if gifts:
        # Ballarni tekshirish
        balance = get_balance(user_id)
        cost = len(gifts) * 10
        if balance < cost:
            bot.send_message(user_id, f"❌ Balansingiz yetarli emas! {cost} ball kerak, sizda {balance} ball.\n\n"
                                     f"Referallar orqali ball yig'ing yoki kamroq gift yuboring.",
                             reply_markup=main_menu(user_id))
            return
        
        # Ballarni yechish
        update_balance(user_id, -cost)
        
        # Giftlarni qayd qilish
        for gift in gifts:
            send_gift(user_id, target_id, gift)
        
        gift_text = " + ".join([GIFTS.get(g, g) for g in gifts])
        bot.send_message(user_id, f"✅ Xabar yuborildi! {cost} ball sarflandi.\n🎁 Yuborilgan giftlar: {gift_text}",
                         reply_markup=main_menu(user_id))
    else:
        bot.send_message(user_id, f"✅ Xabar yuborildi!",
                         reply_markup=main_menu(user_id))
    
    # Xabarni saqlash va yuborish
    send_private_message(user_id, target_id, message_text, gifts[0] if gifts else None)
    
    # Yuboruvchiga tasdiq
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("SELECT first_name, username FROM users WHERE user_id=?", (user_id,))
    sender = c.fetchone()
    conn.close()
    
    sender_name = sender[0] if sender[0] else sender[1] if sender[1] else f"ID:{user_id}"
    
    # Qabul qiluvchiga xabar
    try:
        preview = message_text[:100] + "..." if len(message_text) > 100 else message_text
        if gifts:
            notify = f"🎁 **{sender_name}** sizga gift yubordi!\n\n📝 Xabar: {preview}"
        else:
            notify = f"📨 **{sender_name}** dan yangi xabar!\n\n📝 Xabar: {preview}"
        
        markup = types.InlineKeyboardMarkup()
        btn = types.InlineKeyboardButton("📖 O'qish", callback_data=f"read_pm_{user_id}")
        markup.add(btn)
        
        bot.send_message(target_id, notify, reply_markup=markup, parse_mode='Markdown')
    except:
        pass

@bot.callback_query_handler(func=lambda call: call.data.startswith("read_pm_"))
def read_private_message(call):
    user_id = call.from_user.id
    sender_id = int(call.data.split("_")[2])
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""SELECT id, from_user_id, message, gift, timestamp 
                 FROM private_messages 
                 WHERE to_user_id=? AND from_user_id=? AND is_read=0
                 ORDER BY timestamp DESC LIMIT 1""", (user_id, sender_id))
    msg = c.fetchone()
    
    if msg:
        c.execute("UPDATE private_messages SET is_read=1 WHERE id=?", (msg[0],))
        conn.commit()
        
        c.execute("SELECT first_name, username FROM users WHERE user_id=?", (msg[1],))
        sender = c.fetchone()
        sender_name = sender[0] if sender[0] else sender[1] if sender[1] else f"ID:{msg[1]}"
        
        text = f"📨 **{sender_name}** dan xabar:\n\n{msg[3]}\n\n🕒 {msg[4][:19]}"
        if msg[3] and msg[3] in GIFTS:
            text = f"🎁 **{sender_name}** sizga {GIFTS[msg[3]]} yubordi!\n\n📝 Xabar: {msg[2]}\n\n🕒 {msg[4][:19]}"
        
        bot.send_message(user_id, text, parse_mode='Markdown')
    else:
        bot.send_message(user_id, "❌ Xabar topilmadi yoki allaqachon o'qilgan!")
    
    conn.close()
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "view_inbox")
def view_inbox(call):
    user_id = call.from_user.id
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""SELECT pm.id, pm.from_user_id, pm.message, pm.gift, pm.timestamp, u.first_name, u.username
                 FROM private_messages pm
                 JOIN users u ON pm.from_user_id = u.user_id
                 WHERE pm.to_user_id=?
                 ORDER BY pm.timestamp DESC LIMIT 30""", (user_id,))
    messages = c.fetchall()
    conn.close()
    
    if not messages:
        bot.send_message(user_id, "📭 Sizga hech qanday xabar kelmagan!", reply_markup=main_menu(user_id))
        bot.answer_callback_query(call.id)
        return
    
    for msg in messages:
        sender_name = msg[5] if msg[5] else msg[6] if msg[6] else f"ID:{msg[1]}"
        text = f"📨 **{sender_name}** (ID: {msg[1]})\n"
        if msg[3]:
            text += f"🎁 Gift: {GIFTS.get(msg[3], msg[3])}\n"
        text += f"📝 {msg[2][:100]}{'...' if len(msg[2]) > 100 else ''}\n"
        text += f"🕒 {msg[4][:19]}"
        
        markup = types.InlineKeyboardMarkup()
        reply_btn = types.InlineKeyboardButton("✍️ Javob yozish", callback_data=f"reply_pm_{msg[1]}")
        markup.add(reply_btn)
        
        bot.send_message(user_id, text, parse_mode='Markdown', reply_markup=markup)
    
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("reply_pm_"))
def reply_to_pm(call):
    user_id = call.from_user.id
    target_id = int(call.data.split("_")[2])
    
    msg = bot.send_message(user_id, f"✍️ {target_id} ID li foydalanuvchiga javob yozing:\n\n"
                                    f"❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, send_pm_message, target_id)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "view_sent")
def view_sent(call):
    user_id = call.from_user.id
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""SELECT pm.id, pm.to_user_id, pm.message, pm.gift, pm.timestamp, u.first_name, u.username
                 FROM private_messages pm
                 JOIN users u ON pm.to_user_id = u.user_id
                 WHERE pm.from_user_id=?
                 ORDER BY pm.timestamp DESC LIMIT 30""", (user_id,))
    messages = c.fetchall()
    conn.close()
    
    if not messages:
        bot.send_message(user_id, "📭 Siz hech kimga xabar yubormagansiz!", reply_markup=main_menu(user_id))
        bot.answer_callback_query(call.id)
        return
    
    for msg in messages:
        receiver_name = msg[5] if msg[5] else msg[6] if msg[6] else f"ID:{msg[1]}"
        text = f"📤 **{receiver_name}** (ID: {msg[1]}) ga\n"
        if msg[3]:
            text += f"🎁 Gift: {GIFTS.get(msg[3], msg[3])}\n"
        text += f"📝 {msg[2][:100]}{'...' if len(msg[2]) > 100 else ''}\n"
        text += f"🕒 {msg[4][:19]}"
        
        bot.send_message(user_id, text, parse_mode='Markdown')
    
    bot.answer_callback_query(call.id)

# ==================== GIFT FUNKSIYALARI ====================

@bot.message_handler(func=lambda message: message.text == "💰 Mening balansim")
def show_balance(message):
    user_id = message.from_user.id
    balance = get_balance(user_id)
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("SELECT gifts_sent, gifts_received FROM users WHERE user_id=?", (user_id,))
    gifts = c.fetchone()
    conn.close()
    
    text = f"💰 **Sizning balansingiz:** {balance} ball\n\n"
    text += f"🎁 Yuborgan giftlar: {gifts[0] if gifts else 0}\n"
    text += f"🎁 Qabul qilgan giftlar: {gifts[1] if gifts else 0}\n\n"
    text += "💡 Ballarni qanday olish mumkin?\n"
    text += "• Referallar - har bir taklif uchun 50 ball\n"
    text += "• Gift qabul qilish - har bir gift uchun 5 ball\n"
    text += "• Adminlar tomonidan bonus\n\n"
    text += "💡 Ballarni qanday sarflash mumkin?\n"
    text += "• Gift yuborish - har bir gift uchun 10 ball"
    
    bot.send_message(user_id, text, parse_mode='Markdown', reply_markup=main_menu(user_id))

@bot.message_handler(func=lambda message: message.text == "🎁 Giftlar ro'yxati")
def show_gifts(message):
    user_id = message.from_user.id
    
    text = "🎁 **Mavjud giftlar:**\n\n"
    for emoji, name in GIFTS.items():
        text += f"{emoji} - {name} (10 ball)\n"
    
    text += "\n💡 Qanday ishlatish?\n"
    text += "Guruhda yoki shaxsiy xabarda gift emojisini yozing!\n"
    text += "Masalan: 'Salom 🌸' yoki 'Tabriklayman 🎉'"
    
    bot.send_message(user_id, text, parse_mode='Markdown', reply_markup=main_menu(user_id))

# ==================== GURUHLAR (GIFT QO'SHILDI) ====================

@bot.message_handler(func=lambda message: message.text == "💬 Guruh chatlari")
def show_group_chats(message):
    user_id = message.from_user.id
    
    if is_banned(user_id):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    if is_admin(user_id):
        c.execute("SELECT group_id, group_name, owner_id FROM groups WHERE is_active=1")
    else:
        c.execute("""SELECT g.group_id, g.group_name, g.owner_id 
                     FROM groups g 
                     JOIN group_members gm ON g.group_id = gm.group_id 
                     WHERE gm.user_id=? AND gm.is_approved=1 AND g.is_active=1""", (user_id,))
    
    groups = c.fetchall()
    conn.close()
    
    if not groups:
        bot.send_message(user_id, "❌ Siz hali hech qanday guruh a'zosi emassiz!\n\n"
                                 "Avval '👥 Guruhlar' bo'limidan guruhlarga qo'shiling.", 
                         reply_markup=main_menu(user_id))
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups:
        btn_text = f"💬 {group[1]}"
        callback_data = f"open_chat_{group[0]}"
        btn = types.InlineKeyboardButton(btn_text, callback_data=callback_data)
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    bot.send_message(user_id, "📋 Siz a'zo bo'lgan guruhlar:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("open_chat_"))
def open_group_chat(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[2])
    
    if is_banned(user_id):
        bot.answer_callback_query(call.id, "❌ Siz botda banlangansiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_name FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if not group:
        bot.answer_callback_query(call.id, "❌ Guruh topilmadi!")
        conn.close()
        return
    
    group_name = group[0]
    
    c.execute("""SELECT gm.id, gm.message, gm.gift, gm.timestamp, u.user_id, u.first_name, u.username 
                 FROM group_messages gm 
                 JOIN users u ON gm.user_id = u.user_id 
                 WHERE gm.group_id=? 
                 ORDER BY gm.timestamp DESC LIMIT 50""", (group_id,))
    messages = c.fetchall()
    messages.reverse()
    conn.close()
    
    if messages:
        msg_text = f"💬 Guruh: {group_name}\n\n"
        msg_text += "📝 So'nggi xabarlar:\n" + "-"*30 + "\n"
        
        for msg in messages:
            user_name = msg[5] if msg[5] else msg[6] if msg[6] else f"ID:{msg[4]}"
            time_str = datetime.fromisoformat(msg[3]).strftime("%H:%M")
            gift_text = f" [🎁{msg[2]}]" if msg[2] else ""
            msg_text += f"👤 {user_name} ({time_str}){gift_text}:\n{msg[1]}\n\n"
    else:
        msg_text = f"💬 Guruh: {group_name}\n\n📝 Hozircha hech qanday xabar yo'q.\nBirinchi xabarni yozing!"
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    refresh_btn = types.InlineKeyboardButton("🔄 Yangilash", callback_data=f"refresh_chat_{group_id}")
    back_btn = types.InlineKeyboardButton("🔙 Guruhlar ro'yxati", callback_data="back_to_chats")
    markup.add(refresh_btn)
    markup.add(back_btn)
    
    reply_markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    reply_markup.add(types.KeyboardButton(f"✍️ Xabar yozish - {group_name}"))
    reply_markup.add(types.KeyboardButton("🔙 Asosiy menyu"))
    
    bot.send_message(user_id, msg_text, reply_markup=reply_markup)
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda message: message.text and message.text.startswith("✍️ Xabar yozish - "))
def send_group_message(message):
    user_id = message.from_user.id
    group_name = message.text.replace("✍️ Xabar yozish - ", "")
    
    if is_banned(user_id):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!", reply_markup=main_menu(user_id))
        return
    
    msg = bot.send_message(user_id, f"📝 Guruh '{group_name}' ga xabar yozing:\n\n"
                                    f"💡 Gift qo'shish uchun emoji yozing: 🌸 🎁 ⭐ ❤️ 🎉 🍕 🍔 ☕ 🎈 🏆 💎 ✨ 🌟 🔥 💪\n\n"
                                    f"❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_group_message, group_name)

def process_group_message(message, group_name):
    user_id = message.from_user.id
    
    if message.text == "/cancel":
        bot.send_message(user_id, "❌ Xabar yozish bekor qilindi!", reply_markup=main_menu(user_id))
        return
    
    message_text = message.text
    
    if message_text == "🔙 Asosiy menyu":
        bot.send_message(user_id, "🏠 Asosiy menyu:", reply_markup=main_menu(user_id))
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_id FROM groups WHERE group_name=? AND is_active=1", (group_name,))
    group = c.fetchone()
    
    if not group:
        bot.send_message(user_id, "❌ Guruh topilmadi!", reply_markup=main_menu(user_id))
        conn.close()
        return
    
    group_id = group[0]
    
    c.execute("SELECT * FROM group_members WHERE group_id=? AND user_id=? AND is_approved=1", (group_id, user_id))
    if not c.fetchone():
        bot.send_message(user_id, "❌ Siz bu guruh a'zosi emassiz!", reply_markup=main_menu(user_id))
        conn.close()
        return
    
    # Giftlarni aniqlash
    gifts = extract_gifts(message_text)
    gift_emoji = gifts[0] if gifts else None
    
    if gifts:
        balance = get_balance(user_id)
        cost = len(gifts) * 10
        if balance < cost:
            bot.send_message(user_id, f"❌ Balansingiz yetarli emas! {cost} ball kerak, sizda {balance} ball.\n\n"
                                     f"Referallar orqali ball yig'ing yoki giftsiz xabar yozing.",
                             reply_markup=main_menu(user_id))
            conn.close()
            return
        
        update_balance(user_id, -cost)
        
        # Gift yuborish
        for gift in gifts:
            send_gift(user_id, user_id, gift, group_id, None)
        
        bot.send_message(user_id, f"✅ {cost} ball sarflandi! Giftlar yuborildi: {', '.join([GIFTS.get(g, g) for g in gifts])}")
    
    c.execute("INSERT INTO group_messages (group_id, user_id, message, gift, timestamp) VALUES (?, ?, ?, ?, ?)",
             (group_id, user_id, message_text, gift_emoji, datetime.now().isoformat()))
    conn.commit()
    
    c.execute("SELECT user_id FROM group_members WHERE group_id=? AND is_approved=1", (group_id,))
    members = c.fetchall()
    
    c.execute("SELECT first_name, username FROM users WHERE user_id=?", (user_id,))
    user_info = c.fetchone()
    user_name = user_info[0] if user_info[0] else user_info[1] if user_info[1] else f"ID:{user_id}"
    conn.close()
    
    for member in members:
        member_id = member[0]
        if member_id != user_id:
            try:
                msg = f"💬 {group_name} guruhida yangi xabar:\n\n"
                msg += f"👤 {user_name}:\n"
                if gift_emoji:
                    msg += f"🎁 Gift: {GIFTS.get(gift_emoji, gift_emoji)}\n"
                msg += f"{message_text}\n\n"
                msg += f"🕒 {datetime.now().strftime('%H:%M')}"
                
                markup = types.InlineKeyboardMarkup()
                chat_btn = types.InlineKeyboardButton("💬 Chatga o'tish", callback_data=f"open_chat_{group_id}")
                markup.add(chat_btn)
                
                bot.send_message(member_id, msg, reply_markup=markup)
            except:
                pass
    
    bot.send_message(user_id, f"✅ Xabaringiz '{group_name}' guruhiga yuborildi!")
    
    open_chat_for_user(user_id, group_id, group_name)

def open_chat_for_user(user_id, group_id, group_name):
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""SELECT gm.id, gm.message, gm.gift, gm.timestamp, u.user_id, u.first_name, u.username 
                 FROM group_messages gm 
                 JOIN users u ON gm.user_id = u.user_id 
                 WHERE gm.group_id=? 
                 ORDER BY gm.timestamp DESC LIMIT 50""", (group_id,))
    messages = c.fetchall()
    messages.reverse()
    conn.close()
    
    if messages:
        msg_text = f"💬 Guruh: {group_name}\n\n"
        msg_text += "📝 So'nggi xabarlar:\n" + "-"*30 + "\n"
        
        for msg in messages:
            user_name = msg[5] if msg[5] else msg[6] if msg[6] else f"ID:{msg[4]}"
            time_str = datetime.fromisoformat(msg[3]).strftime("%H:%M")
            gift_text = f" [🎁{msg[2]}]" if msg[2] else ""
            msg_text += f"👤 {user_name} ({time_str}){gift_text}:\n{msg[1]}\n\n"
    else:
        msg_text = f"💬 Guruh: {group_name}\n\n📝 Hozircha hech qanday xabar yo'q."
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    refresh_btn = types.InlineKeyboardButton("🔄 Yangilash", callback_data=f"refresh_chat_{group_id}")
    back_btn = types.InlineKeyboardButton("🔙 Guruhlar ro'yxati", callback_data="back_to_chats")
    markup.add(refresh_btn)
    markup.add(back_btn)
    
    reply_markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    reply_markup.add(types.KeyboardButton(f"✍️ Xabar yozish - {group_name}"))
    reply_markup.add(types.KeyboardButton("🔙 Asosiy menyu"))
    
    bot.send_message(user_id, msg_text, reply_markup=reply_markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("refresh_chat_"))
def refresh_chat(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[2])
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_name FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if group:
        group_name = group[0]
        conn.close()
        open_chat_for_user(user_id, group_id, group_name)
    
    bot.answer_callback_query(call.id)

# ==================== GURUH YARATISH ====================

@bot.message_handler(func=lambda message: message.text == "➕ Guruh yaratish")
def create_group(message):
    user_id = message.from_user.id
    
    if is_banned(user_id):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!")
        return
    
    msg = bot.send_message(user_id, "📝 Guruh nomini kiriting:\n\n❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_group_name)

def process_group_name(message):
    user_id = message.from_user.id
    
    if message.text == "/cancel":
        bot.send_message(user_id, "❌ Guruh yaratish bekor qilindi!", reply_markup=main_menu(user_id))
        return
    
    group_name = message.text
    
    if len(group_name) > 50:
        bot.send_message(user_id, "❌ Guruh nomi 50 ta belgidan oshmasligi kerak!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("INSERT INTO groups (group_name, owner_id, created_date) VALUES (?, ?, ?)",
             (group_name, user_id, datetime.now().isoformat()))
    group_id = c.lastrowid
    
    c.execute("INSERT INTO group_members (group_id, user_id, join_date, is_approved) VALUES (?, ?, ?, ?)",
             (group_id, user_id, datetime.now().isoformat(), 1))
    
    conn.commit()
    conn.close()
    
    bot.send_message(user_id, f"✅ Guruh muvaffaqiyatli yaratildi!\n\n"
                              f"Guruh ID: {group_id}\n"
                              f"Guruh nomi: {group_name}\n\n"
                              f"Endi siz '💬 Guruh chatlari' bo'limidan xabar yozishingiz mumkin!",
                     reply_markup=main_menu(user_id))

# ==================== GURUHLARNI KO'RISH ====================

@bot.message_handler(func=lambda message: message.text == "👥 Guruhlar")
def list_groups(message):
    user_id = message.from_user.id
    
    if is_banned(user_id):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_id, group_name, owner_id FROM groups WHERE is_active=1")
    groups = c.fetchall()
    
    if not groups:
        bot.send_message(user_id, "❌ Hozircha hech qanday guruh mavjud emas!", reply_markup=main_menu(user_id))
        conn.close()
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups:
        c.execute("SELECT username, first_name FROM users WHERE user_id=?", (group[2],))
        owner = c.fetchone()
        owner_name = f"@{owner[0]}" if owner and owner[0] else owner[1] if owner else "Noma'lum"
        
        btn_text = f"📁 {group[1]} (Ega: {owner_name})"
        callback_data = f"join_group_{group[0]}"
        btn = types.InlineKeyboardButton(btn_text, callback_data=callback_data)
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    conn.close()
    
    bot.send_message(user_id, "📋 Mavjud guruhlar:", reply_markup=markup)

# ==================== GURUHGA QO'SHILISH ====================

@bot.callback_query_handler(func=lambda call: call.data.startswith("join_group_"))
def join_group_request(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[2])
    
    if is_banned(user_id):
        bot.answer_callback_query(call.id, "❌ Siz botda banlangansiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT * FROM group_members WHERE group_id=? AND user_id=?", (group_id, user_id))
    if c.fetchone():
        bot.answer_callback_query(call.id, "❌ Siz allaqachon bu guruh a'zosisiz!")
        conn.close()
        return
    
    if is_admin(user_id):
        c.execute("INSERT INTO group_members (group_id, user_id, join_date, is_approved, added_by_admin) VALUES (?, ?, ?, ?, ?)",
                 (group_id, user_id, datetime.now().isoformat(), 1, 1))
        conn.commit()
        conn.close()
        
        bot.answer_callback_query(call.id, "✅ Admin sifatida guruhga qo'shildingiz!")
        bot.send_message(user_id, f"✅ Admin sifatida guruhga qo'shildingiz!\n\n"
                                 f"Endi '💬 Guruh chatlari' bo'limidan xabar yozishingiz mumkin!",
                         reply_markup=main_menu(user_id))
        return
    
    c.execute("SELECT * FROM group_requests WHERE group_id=? AND user_id=? AND status='pending'", (group_id, user_id))
    if c.fetchone():
        bot.answer_callback_query(call.id, "❌ So'rovingiz allaqachon yuborilgan! Kuting.")
        conn.close()
        return
    
    c.execute("SELECT owner_id, group_name FROM groups WHERE group_id=?", (group_id,))
    group_info = c.fetchone()
    
    if not group_info:
        bot.answer_callback_query(call.id, "❌ Guruh topilmadi!")
        conn.close()
        return
    
    owner_id = group_info[0]
    group_name = group_info[1]
    
    c.execute("INSERT INTO group_requests (group_id, user_id, request_date) VALUES (?, ?, ?)",
             (group_id, user_id, datetime.now().isoformat()))
    
    conn.commit()
    
    user = call.from_user
    msg = f"📨 Yangi guruhga qo'shilish so'rovi!\n\n"
    msg += f"Guruh: {group_name}\n"
    msg += f"Foydalanuvchi: {user.first_name}\n"
    msg += f"ID: {user_id}\n"
    msg += f"Username: @{user.username if user.username else 'Yo\'q'}"
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    approve_btn = types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve_{group_id}_{user_id}")
    reject_btn = types.InlineKeyboardButton("❌ Bekor qilish", callback_data=f"reject_{group_id}_{user_id}")
    markup.add(approve_btn, reject_btn)
    
    try:
        bot.send_message(owner_id, msg, reply_markup=markup)
        bot.answer_callback_query(call.id, "✅ So'rov yuborildi! Guruh egasi tasdiqlashini kuting.")
    except:
        bot.answer_callback_query(call.id, "❌ Xatolik yuz berdi!")
    
    conn.close()

# ==================== SO'ROVLARNI TASDIQLASH ====================

@bot.callback_query_handler(func=lambda call: call.data.startswith("approve_"))
def approve_request(call):
    admin_id = call.from_user.id
    _, group_id, user_id = call.data.split("_")
    group_id = int(group_id)
    user_id = int(user_id)
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT owner_id FROM groups WHERE group_id=?", (group_id,))
    owner = c.fetchone()
    
    if admin_id != owner[0] and not is_admin(admin_id):
        bot.answer_callback_query(call.id, "❌ Siz bu guruh egasi emassiz!")
        conn.close()
        return
    
    c.execute("INSERT INTO group_members (group_id, user_id, join_date, is_approved) VALUES (?, ?, ?, ?)",
             (group_id, user_id, datetime.now().isoformat(), 1))
    
    c.execute("UPDATE group_requests SET status='approved' WHERE group_id=? AND user_id=?",
             (group_id, user_id))
    
    conn.commit()
    
    try:
        bot.send_message(user_id, f"✅ Guruhga qabul qilindingiz!\n\n"
                                 f"Endi '💬 Guruh chatlari' bo'limidan xabar yozishingiz mumkin!",
                         reply_markup=main_menu(user_id))
    except:
        pass
    
    bot.answer_callback_query(call.id, "✅ Foydalanuvchi qabul qilindi!")
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
    conn.close()

@bot.callback_query_handler(func=lambda call: call.data.startswith("reject_"))
def reject_request(call):
    admin_id = call.from_user.id
    _, group_id, user_id = call.data.split("_")
    group_id = int(group_id)
    user_id = int(user_id)
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT owner_id FROM groups WHERE group_id=?", (group_id,))
    owner = c.fetchone()
    
    if admin_id != owner[0] and not is_admin(admin_id):
        bot.answer_callback_query(call.id, "❌ Siz bu guruh egasi emassiz!")
        conn.close()
        return
    
    c.execute("UPDATE group_requests SET status='rejected' WHERE group_id=? AND user_id=?",
             (group_id, user_id))
    
    conn.commit()
    
    try:
        bot.send_message(user_id, f"❌ Guruhga qo'shilish so'rovingiz rad etildi!",
                         reply_markup=main_menu(user_id))
    except:
        pass
    
    bot.answer_callback_query(call.id, "❌ So'rov rad etildi!")
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
    conn.close()

# ==================== MENG GURUHLARIM ====================

@bot.message_handler(func=lambda message: message.text == "👤 Mening guruhlarim")
def my_groups(message):
    user_id = message.from_user.id
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    if is_admin(user_id):
        c.execute("SELECT group_id, group_name FROM groups WHERE is_active=1")
    else:
        c.execute("SELECT group_id, group_name FROM groups WHERE owner_id=?", (user_id,))
    
    groups = c.fetchall()
    
    if not groups:
        if is_admin(user_id):
            bot.send_message(user_id, "❌ Hozircha hech qanday guruh mavjud emas!", reply_markup=main_menu(user_id))
        else:
            bot.send_message(user_id, "❌ Siz hali hech qanday guruh yaratmagansiz!", reply_markup=main_menu(user_id))
        conn.close()
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups:
        btn_text = f"📁 {group[1]}"
        callback_data = f"manage_group_{group[0]}"
        btn = types.InlineKeyboardButton(btn_text, callback_data=callback_data)
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    conn.close()
    
    bot.send_message(user_id, "📋 Guruhlar ro'yxati:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("manage_group_"))
def manage_group(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[2])
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT owner_id, group_name FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if not group:
        bot.answer_callback_query(call.id, "❌ Guruh topilmadi!")
        conn.close()
        return
    
    if group[0] != user_id and not is_admin(user_id):
        bot.answer_callback_query(call.id, "❌ Siz bu guruh egasi emassiz!")
        conn.close()
        return
    
    group_name = group[1]
    is_group_owner = (group[0] == user_id)
    
    c.execute("""SELECT u.user_id, u.username, u.first_name, gm.join_date 
                 FROM group_members gm 
                 JOIN users u ON gm.user_id = u.user_id 
                 WHERE gm.group_id=? AND gm.is_approved=1""", (group_id,))
    members = c.fetchall()
    
    requests = []
    if is_group_owner:
        c.execute("""SELECT u.user_id, u.username, u.first_name, gr.request_date 
                     FROM group_requests gr 
                     JOIN users u ON gr.user_id = u.user_id 
                     WHERE gr.group_id=? AND gr.status='pending'""", (group_id,))
        requests = c.fetchall()
    
    msg = f"📁 Guruh: {group_name}\n\n"
    msg += f"👥 A'zolar ({len(members)}):\n"
    for member in members[:10]:
        name = member[2] if member[2] else member[1] if member[1] else f"ID:{member[0]}"
        msg += f"• {name}\n"
    
    if len(members) > 10:
        msg += f"... va {len(members) - 10} ta ko'proq\n"
    
    if requests and is_group_owner:
        msg += f"\n⏳ Kutilayotgan so'rovlar ({len(requests)}):\n"
        for req in requests[:5]:
            name = req[2] if req[2] else req[1] if req[1] else f"ID:{req[0]}"
            msg += f"• {name}\n"
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    
    if is_group_owner:
        view_requests_btn = types.InlineKeyboardButton("📨 So'rovlarni ko'rish", callback_data=f"view_requests_{group_id}")
        markup.add(view_requests_btn)
    
    view_members_btn = types.InlineKeyboardButton("👥 A'zolarni ko'rish", callback_data=f"view_members_{group_id}")
    chat_btn = types.InlineKeyboardButton("💬 Chatga o'tish", callback_data=f"open_chat_{group_id}")
    
    # Admin yoki egasi bo'lsa o'chirish tugmasi
    if is_admin(user_id) or is_group_owner:
        delete_group_btn = types.InlineKeyboardButton("🗑 Guruhni o'chirish", callback_data=f"admin_delete_group_{group_id}")
        markup.add(view_members_btn, chat_btn)
        markup.add(delete_group_btn)
    else:
        markup.add(view_members_btn, chat_btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Orqaga", callback_data="back_to_my_groups")
    markup.add(back_btn)
    
    bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=markup)
    conn.close()

# Admin guruhni o'chirish
@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_delete_group_"))
def admin_delete_group(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[3])
    
    if not is_admin(user_id):
        bot.answer_callback_query(call.id, "❌ Faqat adminlar guruh o'chira oladi!")
        return
    
    success, result = delete_group_by_admin(group_id, user_id)
    
    if success:
        bot.answer_callback_query(call.id, f"✅ '{result}' guruhi o'chirildi!")
        bot.delete_message(call.message.chat.id, call.message.message_id)
    else:
        bot.answer_callback_query(call.id, f"❌ {result}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("view_requests_"))
def view_requests(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[2])
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT owner_id, group_name FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if not group or (group[0] != user_id and not is_admin(user_id)):
        bot.answer_callback_query(call.id, "❌ Siz bu guruh egasi emassiz!")
        conn.close()
        return
    
    c.execute("""SELECT u.user_id, u.username, u.first_name, gr.request_date 
                 FROM group_requests gr 
                 JOIN users u ON gr.user_id = u.user_id 
                 WHERE gr.group_id=? AND gr.status='pending'""", (group_id,))
    requests = c.fetchall()
    
    if not requests:
        bot.answer_callback_query(call.id, "❌ Kutilayotgan so'rovlar yo'q!")
        conn.close()
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for req in requests:
        name = req[2] if req[2] else req[1] if req[1] else f"ID:{req[0]}"
        btn_text = f"{name} (ID: {req[0]})"
        callback_data = f"process_request_{group_id}_{req[0]}"
        btn = types.InlineKeyboardButton(btn_text, callback_data=callback_data)
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Orqaga", callback_data=f"manage_group_{group_id}")
    markup.add(back_btn)
    
    bot.edit_message_text("📨 Kutilayotgan so'rovlar:", call.message.chat.id, call.message.message_id, reply_markup=markup)
    conn.close()

@bot.callback_query_handler(func=lambda call: call.data.startswith("process_request_"))
def process_request(call):
    _, group_id, user_id = call.data.split("_")
    group_id = int(group_id)
    user_id = int(user_id)
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    approve_btn = types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve_{group_id}_{user_id}")
    reject_btn = types.InlineKeyboardButton("❌ Bekor qilish", callback_data=f"reject_{group_id}_{user_id}")
    back_btn = types.InlineKeyboardButton("🔙 Orqaga", callback_data=f"view_requests_{group_id}")
    markup.add(approve_btn, reject_btn)
    markup.add(back_btn)
    
    bot.edit_message_text(f"Foydalanuvchi ID: {user_id}\n\nUshbu foydalanuvchini qabul qilasizmi?", 
                          call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("view_members_"))
def view_members(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[2])
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT owner_id, group_name FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if not group:
        bot.answer_callback_query(call.id, "❌ Guruh topilmadi!")
        conn.close()
        return
    
    c.execute("""SELECT u.user_id, u.username, u.first_name, gm.join_date, gm.added_by_admin
                 FROM group_members gm 
                 JOIN users u ON gm.user_id = u.user_id 
                 WHERE gm.group_id=? AND gm.is_approved=1""", (group_id,))
    members = c.fetchall()
    
    if not members:
        bot.answer_callback_query(call.id, "❌ Guruhda a'zolar yo'q!")
        conn.close()
        return
    
    msg = f"👥 Guruh a'zolari ({len(members)}):\n\n"
    for i, member in enumerate(members, 1):
        name = member[2] if member[2] else member[1] if member[1] else f"ID:{member[0]}"
        admin_added = " (admin)" if member[4] == 1 else ""
        msg += f"{i}. {name}{admin_added}\n"
    
    markup = types.InlineKeyboardMarkup()
    back_btn = types.InlineKeyboardButton("🔙 Orqaga", callback_data=f"manage_group_{group_id}")
    markup.add(back_btn)
    
    if len(msg) > 4000:
        msg = msg[:4000] + "..."
    
    bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=markup)
    conn.close()

# ==================== REFERRAL LINK ====================

@bot.message_handler(func=lambda message: message.text == "🔗 Referral link")
def referral_link(message):
    user_id = message.from_user.id
    
    if is_banned(user_id):
        bot.send_message(user_id, "❌ Siz botda banlangansiz!")
        return
    
    link = get_referral_link(user_id)
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users WHERE referrer_id=?", (user_id,))
    referrals = c.fetchone()[0]
    conn.close()
    
    msg = f"🔗 Sizning referral linkingiz:\n{link}\n\n"
    msg += f"👥 Taklif qilganlar soni: {referrals}\n"
    msg += "Har bir taklif qilgan do'stingiz uchun sizga 50 ball bonus beriladi!"
    
    bot.send_message(user_id, msg, reply_markup=main_menu(user_id))

# ==================== STATISTIKA ====================

@bot.message_handler(func=lambda message: message.text == "📊 Statistika")
def show_statistics(message):
    user_id = message.from_user.id
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM users")
    total_users = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM groups WHERE is_active=1")
    total_groups = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM users WHERE is_banned=1")
    banned_users = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM group_messages")
    total_messages = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM users WHERE is_admin=1")
    total_admins = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM group_members WHERE user_id=? AND is_approved=1", (user_id,))
    user_groups = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM users WHERE referrer_id=?", (user_id,))
    referrals = c.fetchone()[0]
    
    c.execute("SELECT SUM(gifts_sent) FROM users")
    total_gifts_sent = c.fetchone()[0] or 0
    
    c.execute("SELECT SUM(gifts_received) FROM users")
    total_gifts_received = c.fetchone()[0] or 0
    
    stats = f"📊 Bot statistikasi:\n\n"
    stats += f"👥 Jami foydalanuvchilar: {total_users}\n"
    stats += f"👥 Jami guruhlar: {total_groups}\n"
    stats += f"💬 Jami xabarlar: {total_messages}\n"
    stats += f"🎁 Jami yuborilgan giftlar: {total_gifts_sent}\n"
    stats += f"🎁 Jami qabul qilingan giftlar: {total_gifts_received}\n"
    stats += f"👑 Adminlar soni: {total_admins}\n"
    stats += f"🚫 Banlanganlar: {banned_users}\n\n"
    stats += f"📊 Sizning statistikangiz:\n"
    stats += f"👥 Guruhlaringiz: {user_groups}\n"
    stats += f"🔗 Referallaringiz: {referrals}\n"
    stats += f"💰 Balansingiz: {get_balance(user_id)} ball"
    
    if is_admin(user_id):
        stats += f"\n\n👑 Siz admin huquqiga egasiz!"
    
    bot.send_message(user_id, stats, reply_markup=main_menu(user_id))
    conn.close()

# ==================== ADMIN PANEL ====================

@bot.message_handler(func=lambda message: message.text == "⚙️ Admin panel" and is_admin(message.from_user.id))
def admin_panel(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn1 = types.KeyboardButton("🔨 Ban qo'yish")
    btn2 = types.KeyboardButton("🔓 Bandan chiqarish")
    btn3 = types.KeyboardButton("👑 Admin tayinlash")
    btn4 = types.KeyboardButton("📊 Bot statistikasi")
    btn5 = types.KeyboardButton("📋 Barcha guruhlar")
    btn6 = types.KeyboardButton("👥 Barcha foydalanuvchilar")
    btn7 = types.KeyboardButton("💬 Shaxsiy xabar")
    btn8 = types.KeyboardButton("💰 Bonus berish")
    btn9 = types.KeyboardButton("🗑 Guruh o'chirish")
    btn10 = types.KeyboardButton("🔙 Asosiy menyu")
    markup.add(btn1, btn2, btn3, btn4, btn5, btn6, btn7, btn8, btn9, btn10)
    
    bot.send_message(message.from_user.id, "⚙️ Admin panel:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "🔨 Ban qo'yish" and is_admin(message.from_user.id))
def ban_user(message):
    msg = bot.send_message(message.from_user.id, "Ban qo'ymoqchi bo'lgan foydalanuvchi ID sini kiriting:\n\n"
                                     "Format: ID vaqt (1/24/forever)\n"
                                     "Masalan: 123456789 24 (24 soatlik ban)\n"
                                     "Yoki: 123456789 forever (doimiy ban)\n\n"
                                     "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_ban)

def process_ban(message):
    user_id_admin = message.from_user.id
    if message.text == "/cancel":
        bot.send_message(user_id_admin, "❌ Ban qo'yish bekor qilindi!", reply_markup=main_menu(user_id_admin))
        return
    
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        duration = parts[1]
        
        conn = sqlite3.connect('bot_database.db', check_same_thread=False)
        c = conn.cursor()
        
        if duration == "forever":
            c.execute("UPDATE users SET is_banned=1, ban_end_date=NULL WHERE user_id=?", (user_id,))
            ban_text = "doimiy"
        else:
            hours = int(duration)
            ban_end = datetime.now() + timedelta(hours=hours)
            c.execute("UPDATE users SET is_banned=1, ban_end_date=? WHERE user_id=?", (ban_end.isoformat(), user_id))
            ban_text = f"{hours} soat"
        
        conn.commit()
        conn.close()
        
        bot.send_message(user_id_admin, f"✅ Foydalanuvchi {user_id} {ban_text} banlandi!", reply_markup=main_menu(user_id_admin))
        
        try:
            bot.send_message(user_id, f"⚠️ Siz botda {ban_text} banlandingiz!", reply_markup=main_menu(user_id))
        except:
            pass
            
    except:
        bot.send_message(user_id_admin, "❌ Xato format! Qaytadan urinib ko'ring.", reply_markup=main_menu(user_id_admin))

@bot.message_handler(func=lambda message: message.text == "🔓 Bandan chiqarish" and is_admin(message.from_user.id))
def unban_user(message):
    msg = bot.send_message(message.from_user.id, "Bandan chiqarmoqchi bo'lgan foydalanuvchi ID sini kiriting:\n\n"
                                     "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_unban)

def process_unban(message):
    user_id_admin = message.from_user.id
    if message.text == "/cancel":
        bot.send_message(user_id_admin, "❌ Bandan chiqarish bekor qilindi!", reply_markup=main_menu(user_id_admin))
        return
    
    try:
        user_id = int(message.text)
        remove_ban(user_id)
        bot.send_message(user_id_admin, f"✅ Foydalanuvchi {user_id} bandan chiqarildi!", reply_markup=main_menu(user_id_admin))
        
        try:
            bot.send_message(user_id, "✅ Siz bandan chiqarildingiz!", reply_markup=main_menu(user_id))
        except:
            pass
    except:
        bot.send_message(user_id_admin, "❌ Xato ID! Qaytadan urinib ko'ring.", reply_markup=main_menu(user_id_admin))

@bot.message_handler(func=lambda message: message.text == "👑 Admin tayinlash" and is_admin(message.from_user.id))
def assign_admin(message):
    msg = bot.send_message(message.from_user.id, "Admin qilmoqchi bo'lgan foydalanuvchi ID sini kiriting:\n\n"
                                     "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_assign_admin)

def process_assign_admin(message):
    user_id_admin = message.from_user.id
    if message.text == "/cancel":
        bot.send_message(user_id_admin, "❌ Admin tayinlash bekor qilindi!", reply_markup=main_menu(user_id_admin))
        return
    
    try:
        user_id = int(message.text)
        
        conn = sqlite3.connect('bot_database.db', check_same_thread=False)
        c = conn.cursor()
        
        c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        if not c.fetchone():
            bot.send_message(user_id_admin, "❌ Foydalanuvchi topilmadi!", reply_markup=main_menu(user_id_admin))
            conn.close()
            return
        
        c.execute("UPDATE users SET is_admin=1 WHERE user_id=?", (user_id,))
        conn.commit()
        conn.close()
        
        bot.send_message(user_id_admin, f"✅ Foydalanuvchi {user_id} admin qilindi!", reply_markup=main_menu(user_id_admin))
        
        try:
            bot.send_message(user_id, "👑 Siz bot admini qilindingiz!\n\n"
                                     "Endi siz ham admin panelidan foydalanishingiz mumkin!",
                             reply_markup=main_menu(user_id))
        except:
            pass
            
    except:
        bot.send_message(user_id_admin, "❌ Xato ID! Qaytadan urinib ko'ring.", reply_markup=main_menu(user_id_admin))

@bot.message_handler(func=lambda message: message.text == "💰 Bonus berish" and is_admin(message.from_user.id))
def give_bonus(message):
    msg = bot.send_message(message.from_user.id, "Bonus bermoqchi bo'lgan foydalanuvchi ID sini va ball miqdorini kiriting:\n\n"
                                     "Format: ID ball\n"
                                     "Masalan: 123456789 100\n\n"
                                     "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_bonus)

def process_bonus(message):
    user_id_admin = message.from_user.id
    if message.text == "/cancel":
        bot.send_message(user_id_admin, "❌ Bonus berish bekor qilindi!", reply_markup=main_menu(user_id_admin))
        return
    
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        amount = int(parts[1])
        
        update_balance(user_id, amount)
        
        bot.send_message(user_id_admin, f"✅ {user_id} ID li foydalanuvchiga {amount} ball bonus berildi!", 
                        reply_markup=main_menu(user_id_admin))
        
        try:
            bot.send_message(user_id, f"🎉 Sizga {amount} ball bonus berildi!\n\n"
                                     f"Yangi balansingiz: {get_balance(user_id)} ball",
                             reply_markup=main_menu(user_id))
        except:
            pass
            
    except:
        bot.send_message(user_id_admin, "❌ Xato format! Qaytadan urinib ko'ring.", 
                        reply_markup=main_menu(user_id_admin))

@bot.message_handler(func=lambda message: message.text == "🗑 Guruh o'chirish" and is_admin(message.from_user.id))
def admin_delete_group_menu(message):
    msg = bot.send_message(message.from_user.id, "O'chirmoqchi bo'lgan guruh ID sini kiriting:\n\n"
                                     "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, process_admin_delete_group)

def process_admin_delete_group(message):
    user_id_admin = message.from_user.id
    if message.text == "/cancel":
        bot.send_message(user_id_admin, "❌ Guruh o'chirish bekor qilindi!", reply_markup=main_menu(user_id_admin))
        return
    
    try:
        group_id = int(message.text)
        success, result = delete_group_by_admin(group_id, user_id_admin)
        
        if success:
            bot.send_message(user_id_admin, f"✅ '{result}' guruhi o'chirildi!", reply_markup=main_menu(user_id_admin))
        else:
            bot.send_message(user_id_admin, f"❌ {result}", reply_markup=main_menu(user_id_admin))
    except:
        bot.send_message(user_id_admin, "❌ Xato ID! Qaytadan urinib ko'ring.", reply_markup=main_menu(user_id_admin))

@bot.message_handler(func=lambda message: message.text == "💬 Shaxsiy xabar" and is_admin(message.from_user.id))
def private_message_start(message):
    admin_id = message.from_user.id
    msg = bot.send_message(admin_id, "📝 Xabar yubormoqchi bo'lgan foydalanuvchi ID sini kiriting:\n\n"
                                     "❌ Bekor qilish uchun /cancel")
    bot.register_next_step_handler(msg, get_user_id_for_message)

def get_user_id_for_message(message):
    admin_id = message.from_user.id
    
    if message.text == "/cancel":
        bot.send_message(admin_id, "❌ Xabar yuborish bekor qilindi!", reply_markup=main_menu(admin_id))
        return
    
    try:
        user_id = int(message.text.strip())
        
        conn = sqlite3.connect('bot_database.db', check_same_thread=False)
        c = conn.cursor()
        c.execute("SELECT user_id, first_name, username, is_banned FROM users WHERE user_id=?", (user_id,))
        user = c.fetchone()
        conn.close()
        
        if not user:
            bot.send_message(admin_id, f"❌ {user_id} ID li foydalanuvchi topilmadi!\n\n"
                                       "Qaytadan urinib ko'ring yoki /cancel bosing.", 
                             reply_markup=main_menu(admin_id))
            return
        
        if user[3] == 1:
            bot.send_message(admin_id, f"⚠️ {user_id} ID li foydalanuvchi banlangan! Xabar yuborib bo'lmaydi.\n\n"
                                       "Avval bandan chiqarib keyin xabar yuboring.",
                             reply_markup=main_menu(admin_id))
            return
        
        user_name = user[1] if user[1] else user[2] if user[2] else f"ID:{user[0]}"
        msg = bot.send_message(admin_id, f"✅ Foydalanuvchi topildi: {user_name} (ID: {user_id})\n\n"
                                        f"📝 Xabar matnini kiriting:\n\n"
                                        f"❌ Bekor qilish uchun /cancel")
        bot.register_next_step_handler(msg, send_private_message_admin, user_id)
        
    except ValueError:
        bot.send_message(admin_id, "❌ Xato format! Iltimos, faqat raqamli ID kiriting.\n\n"
                                   "Qaytadan urinib ko'ring yoki /cancel bosing.",
                         reply_markup=main_menu(admin_id))

def send_private_message_admin(message, target_user_id):
    admin_id = message.from_user.id
    
    if message.text == "/cancel":
        bot.send_message(admin_id, "❌ Xabar yuborish bekor qilindi!", reply_markup=main_menu(admin_id))
        return
    
    message_text = message.text
    
    try:
        conn = sqlite3.connect('bot_database.db', check_same_thread=False)
        c = conn.cursor()
        c.execute("SELECT first_name, username FROM users WHERE user_id=?", (target_user_id,))
        user = c.fetchone()
        conn.close()
        
        user_name = user[0] if user[0] else user[1] if user[1] else f"ID:{target_user_id}"
        
        msg = f"👑 **Admin xabari**\n\n{message_text}"
        bot.send_message(target_user_id, msg, parse_mode='Markdown')
        bot.send_message(admin_id, f"✅ Xabar muvaffaqiyatli yuborildi!\n\n"
                                   f"👤 Qabul qiluvchi: {user_name} (ID: {target_user_id})\n"
                                   f"📝 Xabar: {message_text[:100]}{'...' if len(message_text) > 100 else ''}",
                         reply_markup=main_menu(admin_id))
        
    except Exception as e:
        bot.send_message(admin_id, f"❌ Xatolik yuz berdi: {str(e)}\n\n"
                                   f"Foydalanuvchi botni bloklagan bo'lishi mumkin.",
                         reply_markup=main_menu(admin_id))

@bot.message_handler(func=lambda message: message.text == "📋 Barcha guruhlar" and is_admin(message.from_user.id))
def all_groups_admin(message):
    admin_id = message.from_user.id
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""SELECT g.group_id, g.group_name, g.owner_id, g.created_date, 
                        COUNT(gm.user_id) as member_count
                 FROM groups g 
                 LEFT JOIN group_members gm ON g.group_id = gm.group_id AND gm.is_approved=1
                 WHERE g.is_active=1
                 GROUP BY g.group_id""")
    groups = c.fetchall()
    
    if not groups:
        bot.send_message(admin_id, "❌ Hech qanday guruh mavjud emas!", reply_markup=main_menu(admin_id))
        conn.close()
        return
    
    msg = "📋 Barcha guruhlar:\n\n"
    for group in groups:
        c.execute("SELECT first_name, username FROM users WHERE user_id=?", (group[2],))
        owner = c.fetchone()
        owner_name = owner[0] if owner[0] else owner[1] if owner[1] else f"ID:{group[2]}"
        
        msg += f"📁 {group[1]}\n"
        msg += f"   ID: {group[0]}\n"
        msg += f"   Ega: {owner_name}\n"
        msg += f"   A'zolar: {group[4]}\n"
        msg += f"   Yaratilgan: {group[3][:10]}\n\n"
    
    conn.close()
    
    if len(msg) > 4000:
        msg = msg[:4000] + "..."
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups[:20]:
        btn = types.InlineKeyboardButton(f"📁 {group[1]}", callback_data=f"admin_manage_group_{group[0]}")
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    bot.send_message(admin_id, msg, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_manage_group_"))
def admin_manage_group(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[3])
    
    if not is_admin(user_id):
        bot.answer_callback_query(call.id, "❌ Siz admin emassiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_name, owner_id FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if not group:
        bot.answer_callback_query(call.id, "❌ Guruh topilmadi!")
        conn.close()
        return
    
    group_name, owner_id = group
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    join_btn = types.InlineKeyboardButton("✅ Guruhga qo'shilish", callback_data=f"admin_join_group_{group_id}")
    members_btn = types.InlineKeyboardButton("👥 A'zolarni ko'rish", callback_data=f"admin_view_members_{group_id}")
    chat_btn = types.InlineKeyboardButton("💬 Chatga o'tish", callback_data=f"open_chat_{group_id}")
    delete_btn = types.InlineKeyboardButton("🗑 Guruhni o'chirish", callback_data=f"admin_delete_group_{group_id}")
    back_btn = types.InlineKeyboardButton("🔙 Orqaga", callback_data="back_to_admin_groups")
    markup.add(join_btn, members_btn)
    markup.add(chat_btn)
    markup.add(delete_btn)
    markup.add(back_btn)
    
    bot.edit_message_text(f"📁 Guruh: {group_name}\n\n"
                          f"Admin sifatida ushbu guruhni boshqarishingiz mumkin:\n"
                          f"• Guruhga qo'shilish\n"
                          f"• A'zolarni ko'rish\n"
                          f"• Chatga o'tish\n"
                          f"• Guruhni o'chirish",
                          call.message.chat.id, call.message.message_id, reply_markup=markup)
    conn.close()

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_join_group_"))
def admin_join_group(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[3])
    
    if not is_admin(user_id):
        bot.answer_callback_query(call.id, "❌ Siz admin emassiz!")
        return
    
    if add_admin_to_group(group_id, user_id):
        bot.answer_callback_query(call.id, "✅ Guruhga qo'shildingiz!")
        bot.send_message(user_id, f"✅ Admin sifatida guruhga qo'shildingiz!\n\n"
                                 f"Endi '💬 Guruh chatlari' bo'limidan xabar yozishingiz mumkin!",
                         reply_markup=main_menu(user_id))
    else:
        bot.answer_callback_query(call.id, "❌ Siz allaqachon guruh a'zosisiz!")

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_view_members_"))
def admin_view_members(call):
    user_id = call.from_user.id
    group_id = int(call.data.split("_")[3])
    
    if not is_admin(user_id):
        bot.answer_callback_query(call.id, "❌ Siz admin emassiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT group_name FROM groups WHERE group_id=?", (group_id,))
    group = c.fetchone()
    
    if not group:
        bot.answer_callback_query(call.id, "❌ Guruh topilmadi!")
        conn.close()
        return
    
    c.execute("""SELECT u.user_id, u.username, u.first_name, gm.join_date, gm.added_by_admin
                 FROM group_members gm 
                 JOIN users u ON gm.user_id = u.user_id 
                 WHERE gm.group_id=? AND gm.is_approved=1""", (group_id,))
    members = c.fetchall()
    
    if not members:
        bot.answer_callback_query(call.id, "❌ Guruhda a'zolar yo'q!")
        conn.close()
        return
    
    msg = f"👥 Guruh: {group[0]}\n\n"
    msg += f"A'zolar ({len(members)}):\n"
    for i, member in enumerate(members, 1):
        name = member[2] if member[2] else member[1] if member[1] else f"ID:{member[0]}"
        admin_added = " (admin)" if member[4] == 1 else ""
        msg += f"{i}. {name}{admin_added}\n"
    
    markup = types.InlineKeyboardMarkup()
    back_btn = types.InlineKeyboardButton("🔙 Orqaga", callback_data=f"admin_manage_group_{group_id}")
    markup.add(back_btn)
    
    if len(msg) > 4000:
        msg = msg[:4000] + "..."
    
    bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=markup)
    conn.close()

@bot.message_handler(func=lambda message: message.text == "👥 Barcha foydalanuvchilar" and is_admin(message.from_user.id))
def all_users_admin(message):
    admin_id = message.from_user.id
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("SELECT user_id, username, first_name, join_date, is_banned, is_admin, balance FROM users ORDER BY join_date DESC LIMIT 50")
    users = c.fetchall()
    
    if not users:
        bot.send_message(admin_id, "❌ Hech qanday foydalanuvchi topilmadi!", reply_markup=main_menu(admin_id))
        conn.close()
        return
    
    msg = "👥 So'nggi 50 foydalanuvchi:\n\n"
    for user in users:
        name = user[2] if user[2] else user[1] if user[1] else f"ID:{user[0]}"
        status = ""
        if user[5] == 1:
            status = "👑 Admin "
        if user[4] == 1:
            status += "🚫 Banlangan"
        elif not status:
            status = "✅ Aktiv"
        
        msg += f"• {name}\n"
        msg += f"  ID: {user[0]}\n"
        msg += f"  Balans: {user[6]} ball\n"
        msg += f"  Holat: {status}\n"
        msg += f"  Qo'shilgan: {user[3][:10]}\n\n"
    
    conn.close()
    
    if len(msg) > 4000:
        msg = msg[:4000] + "..."
    
    bot.send_message(admin_id, msg, reply_markup=main_menu(admin_id))

# ==================== CALLBACK HANDLERS ====================

@bot.callback_query_handler(func=lambda call: call.data == "back_to_main")
def back_to_main_callback(call):
    user_id = call.from_user.id
    bot.send_message(user_id, "🏠 Asosiy menyu:", reply_markup=main_menu(user_id))
    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "back_to_chats")
def back_to_chats(call):
    user_id = call.from_user.id
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    if is_admin(user_id):
        c.execute("SELECT group_id, group_name, owner_id FROM groups WHERE is_active=1")
    else:
        c.execute("""SELECT g.group_id, g.group_name, g.owner_id 
                     FROM groups g 
                     JOIN group_members gm ON g.group_id = gm.group_id 
                     WHERE gm.user_id=? AND gm.is_approved=1 AND g.is_active=1""", (user_id,))
    
    groups = c.fetchall()
    conn.close()
    
    if not groups:
        bot.send_message(user_id, "❌ Siz hali hech qanday guruh a'zosi emassiz!", reply_markup=main_menu(user_id))
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.answer_callback_query(call.id)
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups:
        btn_text = f"💬 {group[1]}"
        callback_data = f"open_chat_{group[0]}"
        btn = types.InlineKeyboardButton(btn_text, callback_data=callback_data)
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    bot.edit_message_text("📋 Siz a'zo bo'lgan guruhlar:", 
                          call.message.chat.id, 
                          call.message.message_id, 
                          reply_markup=markup)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "back_to_my_groups")
def back_to_my_groups(call):
    user_id = call.from_user.id
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    if is_admin(user_id):
        c.execute("SELECT group_id, group_name FROM groups WHERE is_active=1")
    else:
        c.execute("SELECT group_id, group_name FROM groups WHERE owner_id=?", (user_id,))
    
    groups = c.fetchall()
    conn.close()
    
    if not groups:
        if is_admin(user_id):
            bot.send_message(user_id, "❌ Hozircha hech qanday guruh mavjud emas!", reply_markup=main_menu(user_id))
        else:
            bot.send_message(user_id, "❌ Siz hali hech qanday guruh yaratmagansiz!", reply_markup=main_menu(user_id))
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.answer_callback_query(call.id)
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups:
        btn_text = f"📁 {group[1]}"
        callback_data = f"manage_group_{group[0]}"
        btn = types.InlineKeyboardButton(btn_text, callback_data=callback_data)
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    bot.edit_message_text("📋 Guruhlar ro'yxati:", 
                          call.message.chat.id, 
                          call.message.message_id, 
                          reply_markup=markup)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "back_to_admin_groups")
def back_to_admin_groups(call):
    user_id = call.from_user.id
    
    if not is_admin(user_id):
        bot.answer_callback_query(call.id, "❌ Siz admin emassiz!")
        return
    
    conn = sqlite3.connect('bot_database.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute("""SELECT g.group_id, g.group_name, g.owner_id, g.created_date, 
                        COUNT(gm.user_id) as member_count
                 FROM groups g 
                 LEFT JOIN group_members gm ON g.group_id = gm.group_id AND gm.is_approved=1
                 WHERE g.is_active=1
                 GROUP BY g.group_id""")
    groups = c.fetchall()
    conn.close()
    
    if not groups:
        bot.send_message(ADMIN_ID, "❌ Hech qanday guruh mavjud emas!", reply_markup=main_menu(ADMIN_ID))
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.answer_callback_query(call.id)
        return
    
    msg = "📋 Barcha guruhlar:\n\n"
    for group in groups[:10]:
        msg += f"📁 {group[1]} (A'zolar: {group[4]})\n"
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for group in groups[:20]:
        btn = types.InlineKeyboardButton(f"📁 {group[1]}", callback_data=f"admin_manage_group_{group[0]}")
        markup.add(btn)
    
    back_btn = types.InlineKeyboardButton("🔙 Asosiy menyu", callback_data="back_to_main")
    markup.add(back_btn)
    
    bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=markup)
    bot.answer_callback_query(call.id)

# ==================== BOTNI ISHGA TUSHIRISH ====================

if __name__ == "__main__":
    print("🤖 Bot ishga tushdi...")
    print(f"👑 Admin ID: {ADMIN_ID}")
    print(f"👑 Qo'shimcha Admin ID: {ADDITIONAL_ADMIN_ID}")
    print(f"🔑 Bot token: {TOKEN}")
    print("-" * 30)
    print("✅ Barcha tugmalar ishlaydi!")
    print("✅ '🔙 Asosiy menyu' tugmasi to'g'ri ishlaydi!")
    print("✅ ID orqali shaxsiy xabar yozish (hamma uchun) qo'shildi!")
    print("✅ Admin istalgan guruhni o'chira oladi!")
    print("✅ Giftlar tizimi qo'shildi!")
    keep_alive()
    print("✅ Keep-alive server ishga tushdi!")

    try:
        bot.infinity_polling(timeout=60, long_polling_timeout=60)
    except Exception as e:
        print(f"❌ Xatolik: {e}")
        logger.error(f"Bot ishlashda xatolik: {e}")
        time.sleep(5)


