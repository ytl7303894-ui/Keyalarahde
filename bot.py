# OGGY_KILLER - ONLINEKEY_BOT CLONE
# Full working source with admin panel, key generation, payment approval

import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3
import datetime
import threading
import time
import json
import os
from flask import Flask, request
import requests

# ============ CONFIGURATION ============
BOT_TOKEN = "8640038443:AAHGFxVYPr8FPrqk5U8j3M49meaWcYMxL9Y"  # @BotFather se lo
ADMIN_IDS = [8477195695, 5301769589]  # Owner ke Telegram IDs
CHANNEL_CHECK = False  # Agar channel join check chahiye to True karo
REQUIRED_CHANNEL = "@Radheabout"  # Channel username

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

# ============ DATABASE SETUP ============
def init_db():
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, username TEXT, join_date TEXT)''')
    
    # Keys table
    c.execute('''CREATE TABLE IF NOT EXISTS keys
                 (key_code TEXT PRIMARY KEY, hack_type TEXT, duration TEXT, 
                  status TEXT, generated_by INTEGER, used_by INTEGER, 
                  generated_date TEXT, expiry_date TEXT)''')
    
    # Hacks table
    c.execute('''CREATE TABLE IF NOT EXISTS hacks
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, price INTEGER, active INTEGER)''')
    
    # Pricing table
    c.execute('''CREATE TABLE IF NOT EXISTS pricing
                 (duration TEXT PRIMARY KEY, price INTEGER)''')
    
    # Pending approvals
    c.execute('''CREATE TABLE IF NOT EXISTS pending_payments
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, 
                  hack_name TEXT, duration TEXT, amount INTEGER, 
                  payment_proof TEXT, status TEXT, request_date TEXT)''')
    
    # Key reset requests
    c.execute('''CREATE TABLE IF NOT EXISTS reset_requests
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, 
                  key_code TEXT, reason TEXT, request_date TEXT, status TEXT)''')
    
    # Insert default data
    c.execute("SELECT * FROM pricing")
    if not c.fetchone():
        default_prices = [('1 DAY', 50), ('7 DAY', 250), ('15 DAY', 500), ('MONTH', 1500), ('SEASON', 4000)]
        c.executemany("INSERT INTO pricing VALUES (?, ?)", default_prices)
    
    c.execute("SELECT * FROM hacks")
    if not c.fetchone():
        default_hacks = [('WhatsApp Hack', 500, 1), ('Instagram Cloner', 800, 1), 
                         ('Location Tracker', 300, 1), ('CCTV Access', 1000, 1)]
        c.executemany("INSERT INTO hacks (name, price, active) VALUES (?, ?, ?)", default_hacks)
    
    conn.commit()
    conn.close()

init_db()

# ============ HELPER FUNCTIONS ============
def is_admin(user_id):
    return user_id in ADMIN_IDS

def generate_key():
    import random, string
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=16))

def get_user_name(user_id):
    try:
        user = bot.get_chat(user_id)
        return user.first_name or str(user_id)
    except:
        return str(user_id)

def check_channel(user_id):
    if not CHANNEL_CHECK:
        return True
    try:
        status = bot.get_chat_member(REQUIRED_CHANNEL, user_id)
        return status.status in ['member', 'administrator', 'creator']
    except:
        return False

# ============ MAIN MENU ============
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    if not check_channel(user_id):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{REQUIRED_CHANNEL[1:]}"))
        markup.add(InlineKeyboardButton("✅ Check", callback_data="check_channel"))
        bot.send_message(user_id, f"⚠️ Please join {REQUIRED_CHANNEL} first!", reply_markup=markup)
        return
    
    # Save user
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users VALUES (?, ?, ?)", 
              (user_id, message.from_user.username, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()
    
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("🔑 Generate Key", callback_data="gen_key"),
        InlineKeyboardButton("💰 Buy Hack", callback_data="buy_hack"),
        InlineKeyboardButton("🔄 Reset Key", callback_data="reset_key"),
        InlineKeyboardButton("📜 My Keys", callback_data="my_keys"),
        InlineKeyboardButton("❓ Help", callback_data="help")
    )
    if is_admin(user_id):
        markup.add(InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel"))
    
    bot.send_message(user_id, "🔥 *OGGY KEY BOT ACTIVE* 🔥\n\nSelect an option:", 
                     reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id
    
    if call.data == "check_channel":
        if check_channel(user_id):
            bot.edit_message_text("✅ Verified! Sending menu...", call.message.chat.id, call.message.message_id)
            start(call.message)
        else:
            bot.answer_callback_query(call.id, "❌ Still not joined!", show_alert=True)
        return
    
    elif call.data == "gen_key":
        show_hack_selection(call.message.chat.id, user_id)
    
    elif call.data == "buy_hack":
        show_buy_menu(call.message.chat.id)
    
    elif call.data == "reset_key":
        bot.send_message(user_id, "🔐 *Key Reset Request*\n\nSend your key code to reset:", parse_mode='Markdown')
        bot.register_next_step_handler(call.message, process_reset_request)
    
    elif call.data == "my_keys":
        show_my_keys(call.message.chat.id, user_id)
    
    elif call.data == "help":
        help_text = """📖 *Help Guide*

🎯 *Generate Key* - Select hack and duration, pay, get key
💰 *Buy Hack* - Purchase hack access directly
🔄 *Reset Key* - Request key reset if not working

💡 *Need Support?* Contact @OGGY

*Note:* Keys are time-limited. Use before expiry!"""
        bot.edit_message_text(help_text, call.message.chat.id, call.message.message_id, parse_mode='Markdown')
    
    elif call.data == "admin_panel":
        if is_admin(user_id):
            show_admin_panel(call.message.chat.id)
        else:
            bot.answer_callback_query(call.id, "❌ Admin only!", show_alert=True)
    
    elif call.data.startswith("select_hack_"):
        hack_name = call.data.replace("select_hack_", "")
        show_duration_selection(call.message.chat.id, user_id, hack_name)
    
    elif call.data.startswith("duration_"):
        parts = call.data.split("_")
        hack_name = parts[1]
        duration = parts[2]
        process_payment(call.message.chat.id, user_id, hack_name, duration)
    
    elif call.data.startswith("admin_hacks"):
        if is_admin(user_id):
            show_hacks_admin(call.message.chat.id)
    
    elif call.data.startswith("admin_pricing"):
        if is_admin(user_id):
            show_pricing_admin(call.message.chat.id)
    
    elif call.data.startswith("admin_approve"):
        if is_admin(user_id):
            payment_id = int(call.data.split("_")[2])
            approve_payment(call.message.chat.id, payment_id)
    
    elif call.data.startswith("admin_reject"):
        if is_admin(user_id):
            payment_id = int(call.data.split("_")[2])
            reject_payment(call.message.chat.id, payment_id)
    
    elif call.data.startswith("admin_reset_approve"):
        if is_admin(user_id):
            req_id = int(call.data.split("_")[3])
            approve_reset(call.message.chat.id, req_id)
    
    elif call.data.startswith("admin_add_key"):
        if is_admin(user_id):
            bot.send_message(user_id, "📝 *Add Pre-made Key*\n\nSend key code and details (format: KEY|HACK|DURATION)", parse_mode='Markdown')
            bot.register_next_step_handler(call.message, add_premade_key)
    
    elif call.data == "admin_pending":
        if is_admin(user_id):
            show_pending_payments(call.message.chat.id)
    
    elif call.data == "admin_reset_requests":
        if is_admin(user_id):
            show_reset_requests(call.message.chat.id)

def show_hack_selection(chat_id, user_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT name, price FROM hacks WHERE active=1")
    hacks = c.fetchall()
    conn.close()
    
    if not hacks:
        bot.send_message(chat_id, "❌ No hacks available!")
        return
    
    markup = InlineKeyboardMarkup(row_width=1)
    for name, price in hacks:
        markup.add(InlineKeyboardButton(f"🎯 {name} - ₹{price}", callback_data=f"select_hack_{name}"))
    markup.add(InlineKeyboardButton("🔙 Back", callback_data="main_menu"))
    
    bot.send_message(chat_id, "🔐 *Select Hack to Generate Key:*", reply_markup=markup, parse_mode='Markdown')

def show_duration_selection(chat_id, user_id, hack_name):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT duration, price FROM pricing")
    durations = c.fetchall()
    c.execute("SELECT price FROM hacks WHERE name=?", (hack_name,))
    hack_price = c.fetchone()[0]
    conn.close()
    
    markup = InlineKeyboardMarkup(row_width=2)
    for duration, base_price in durations:
        total = hack_price + base_price
        markup.add(InlineKeyboardButton(f"📅 {duration} - ₹{total}", callback_data=f"duration_{hack_name}_{duration}"))
    markup.add(InlineKeyboardButton("🔙 Back", callback_data="gen_key"))
    
    bot.send_message(chat_id, f"🎯 *{hack_name}*\n\nSelect duration:", reply_markup=markup, parse_mode='Markdown')

def process_payment(chat_id, user_id, hack_name, duration):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT price FROM hacks WHERE name=?", (hack_name,))
    hack_price = c.fetchone()[0]
    c.execute("SELECT price FROM pricing WHERE duration=?", (duration,))
    duration_price = c.fetchone()[0]
    total = hack_price + duration_price
    conn.close()
    
    payment_text = f"""💳 *Payment Required*

🎯 Hack: {hack_name}
⏱️ Duration: {duration}
💰 Total: ₹{total}

📤 Send payment to:
UPI: radhe883@ptyes
PhonePe: radhe883@ptyes

📸 After payment, send screenshot here!
⏳ Waiting for admin approval..."""

    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("✅ I have paid", callback_data=f"submit_payment_{hack_name}_{duration}_{total}"))
    
    bot.send_message(chat_id, payment_text, reply_markup=markup, parse_mode='Markdown')
    
    # Store pending payment
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO pending_payments (user_id, hack_name, duration, amount, status, request_date) VALUES (?, ?, ?, ?, ?, ?)",
              (user_id, hack_name, duration, total, 'pending', datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    payment_id = c.lastrowid
    conn.close()
    
    # Notify admins
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, f"🆕 *New Payment Request*\n\nID: {payment_id}\nUser: {user_id}\nHack: {hack_name}\nDuration: {duration}\nAmount: ₹{total}\n\nUse admin panel to approve!", parse_mode='Markdown')
        except:
            pass

def generate_and_send_key(chat_id, user_id, hack_name, duration):
    key_code = generate_key()
    expiry = calculate_expiry(duration)
    
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO keys VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
              (key_code, hack_name, duration, 'active', user_id, None, 
               datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), expiry))
    conn.commit()
    conn.close()
    
    bot.send_message(chat_id, f"✅ *Key Generated!*\n\n🔑 `{key_code}`\n🎯 {hack_name}\n⏱️ {duration}\n📅 Expires: {expiry}\n\nUse key in the hack tool!", parse_mode='Markdown')

def calculate_expiry(duration):
    now = datetime.datetime.now()
    if duration == "1 DAY":
        return (now + datetime.timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    elif duration == "7 DAY":
        return (now + datetime.timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    elif duration == "15 DAY":
        return (now + datetime.timedelta(days=15)).strftime("%Y-%m-%d %H:%M:%S")
    elif duration == "MONTH":
        return (now + datetime.timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    elif duration == "SEASON":
        return (now + datetime.timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
    return now.strftime("%Y-%m-%d %H:%M:%S")

def show_my_keys(chat_id, user_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT key_code, hack_type, duration, expiry_date FROM keys WHERE generated_by=? AND status='active'", (user_id,))
    keys = c.fetchall()
    conn.close()
    
    if not keys:
        bot.send_message(chat_id, "📭 No active keys found!")
        return
    
    text = "🔑 *Your Active Keys*\n\n"
    for key, hack, dur, exp in keys:
        text += f"`{key}`\n🎯 {hack} | {dur}\n📅 Exp: {exp}\n\n"
    
    bot.send_message(chat_id, text, parse_mode='Markdown')

def process_reset_request(message):
    user_id = message.from_user.id
    key_code = message.text.strip()
    
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT * FROM keys WHERE key_code=? AND generated_by=?", (key_code, user_id))
    key = c.fetchone()
    
    if not key:
        bot.send_message(user_id, "❌ Key not found or not yours!")
        return
    
    c.execute("INSERT INTO reset_requests (user_id, key_code, reason, request_date, status) VALUES (?, ?, ?, ?, ?)",
              (user_id, key_code, "User requested reset", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 'pending'))
    conn.commit()
    req_id = c.lastrowid
    conn.close()
    
    # Notify admins
    for admin_id in ADMIN_IDS:
        try:
            markup = InlineKeyboardMarkup()
            markup.add(
                InlineKeyboardButton("✅ Approve", callback_data=f"admin_reset_approve_{req_id}"),
                InlineKeyboardButton("❌ Reject", callback_data=f"admin_reset_reject_{req_id}")
            )
            bot.send_message(admin_id, f"🔄 *Reset Request*\nUser: {user_id}\nKey: {key_code}", reply_markup=markup, parse_mode='Markdown')
        except:
            pass
    
    bot.send_message(user_id, "✅ Reset request sent to owner! You'll be notified when approved.")

def approve_reset(chat_id, req_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id, key_code FROM reset_requests WHERE id=?", (req_id,))
    req = c.fetchone()
    
    if req:
        user_id, key_code = req
        # Delete old key
        c.execute("DELETE FROM keys WHERE key_code=?", (key_code,))
        # Generate new key
        new_key = generate_key()
        expiry = (datetime.datetime.now() + datetime.timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        c.execute("INSERT INTO keys (key_code, hack_type, duration, status, generated_by, generated_date, expiry_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (new_key, "Unknown", "7 DAY", 'active', user_id, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), expiry))
        c.execute("UPDATE reset_requests SET status='approved' WHERE id=?", (req_id,))
        conn.commit()
        
        bot.send_message(chat_id, f"✅ Reset approved! New key: `{new_key}`", parse_mode='Markdown')
        try:
            bot.send_message(user_id, f"🔄 Your key has been reset!\nNew key: `{new_key}`", parse_mode='Markdown')
        except:
            pass
    
    conn.close()

def show_buy_menu(chat_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT name, price FROM hacks WHERE active=1")
    hacks = c.fetchall()
    conn.close()
    
    text = "💰 *Buy Hack Access*\n\nSelect a hack:\n"
    for name, price in hacks:
        text += f"\n🎯 {name} - ₹{price}"
    
    markup = InlineKeyboardMarkup(row_width=1)
    for name, price in hacks:
        markup.add(InlineKeyboardButton(f"Buy {name} - ₹{price}", callback_data=f"buy_now_{name}"))
    markup.add(InlineKeyboardButton("🔙 Back", callback_data="main_menu"))
    
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')

# ============ ADMIN PANEL ============
def show_admin_panel(chat_id):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("🎯 Manage Hacks", callback_data="admin_hacks"),
        InlineKeyboardButton("💰 Manage Pricing", callback_data="admin_pricing"),
        InlineKeyboardButton("⏳ Pending Payments", callback_data="admin_pending"),
        InlineKeyboardButton("🔄 Reset Requests", callback_data="admin_reset_requests"),
        InlineKeyboardButton("➕ Add Pre-made Key", callback_data="admin_add_key"),
        InlineKeyboardButton("📊 Stats", callback_data="admin_stats"),
        InlineKeyboardButton("🔙 Back", callback_data="main_menu")
    )
    
    bot.send_message(chat_id, "⚙️ *Admin Panel*\n\nSelect an option:", reply_markup=markup, parse_mode='Markdown')

def show_hacks_admin(chat_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT id, name, price, active FROM hacks")
    hacks = c.fetchall()
    conn.close()
    
    text = "🎯 *Manage Hacks*\n\n"
    for hid, name, price, active in hacks:
        status = "✅ Active" if active else "❌ Inactive"
        text += f"ID: {hid}\nName: {name}\nPrice: ₹{price}\nStatus: {status}\n\n"
    
    text += "\nCommands:\n/addhack <name> <price>\n/removehack <id>\n/setprice <id> <newprice>"
    
    bot.send_message(chat_id, text, parse_mode='Markdown')

def show_pricing_admin(chat_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT duration, price FROM pricing")
    prices = c.fetchall()
    conn.close()
    
    text = "💰 *Pricing Management*\n\n"
    for dur, price in prices:
        text += f"{dur}: ₹{price}\n"
    
    text += "\nCommand: /setdurationprice <duration> <price>"
    
    bot.send_message(chat_id, text, parse_mode='Markdown')

def show_pending_payments(chat_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT id, user_id, hack_name, duration, amount, request_date FROM pending_payments WHERE status='pending'")
    payments = c.fetchall()
    conn.close()
    
    if not payments:
        bot.send_message(chat_id, "No pending payments!")
        return
    
    for pid, uid, hack, dur, amt, date in payments:
        markup = InlineKeyboardMarkup()
        markup.add(
            InlineKeyboardButton("✅ Approve", callback_data=f"admin_approve_{pid}"),
            InlineKeyboardButton("❌ Reject", callback_data=f"admin_reject_{pid}")
        )
        bot.send_message(chat_id, f"📋 *Payment Request #{pid}*\nUser: {uid}\nHack: {hack}\nDuration: {dur}\nAmount: ₹{amt}\nDate: {date}", 
                        reply_markup=markup, parse_mode='Markdown')

def approve_payment(chat_id, payment_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id, hack_name, duration FROM pending_payments WHERE id=?", (payment_id,))
    payment = c.fetchone()
    
    if payment:
        user_id, hack_name, duration = payment
        generate_and_send_key(chat_id, user_id, hack_name, duration)
        c.execute("UPDATE pending_payments SET status='approved' WHERE id=?", (payment_id,))
        conn.commit()
        bot.send_message(chat_id, f"✅ Payment #{payment_id} approved! Key sent to user.")
    
    conn.close()

def reject_payment(chat_id, payment_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id=?", (payment_id,))
    payment = c.fetchone()
    
    if payment:
        user_id = payment[0]
        c.execute("UPDATE pending_payments SET status='rejected' WHERE id=?", (payment_id,))
        conn.commit()
        bot.send_message(chat_id, f"❌ Payment #{payment_id} rejected!")
        try:
            bot.send_message(user_id, "❌ Your payment was rejected. Please contact support.")
        except:
            pass
    
    conn.close()

def show_reset_requests(chat_id):
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("SELECT id, user_id, key_code, request_date FROM reset_requests WHERE status='pending'")
    requests = c.fetchall()
    conn.close()
    
    if not requests:
        bot.send_message(chat_id, "No pending reset requests!")
        return
    
    for rid, uid, key, date in requests:
        markup = InlineKeyboardMarkup()
        markup.add(
            InlineKeyboardButton("✅ Approve", callback_data=f"admin_reset_approve_{rid}"),
            InlineKeyboardButton("❌ Reject", callback_data=f"admin_reset_reject_{rid}")
        )
        bot.send_message(chat_id, f"🔄 *Reset Request #{rid}*\nUser: {uid}\nKey: {key}\nDate: {date}", 
                        reply_markup=markup, parse_mode='Markdown')

def add_premade_key(message):
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    
    data = message.text.strip()
    parts = data.split("|")
    if len(parts) != 3:
        bot.send_message(user_id, "❌ Invalid format! Use: KEY|HACK|DURATION")
        return
    
    key_code, hack_name, duration = parts
    expiry = calculate_expiry(duration)
    
    conn = sqlite3.connect('key_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO keys VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
              (key_code, hack_name, duration, 'active', user_id, None,
               datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), expiry))
    conn.commit()
    conn.close()
    
    bot.send_message(user_id, f"✅ Key added!\n🔑 `{key_code}`", parse_mode='Markdown')

# ============ ADMIN COMMANDS ============
@bot.message_handler(commands=['addhack'])
def add_hack(message):
    if not is_admin(message.from_user.id):
        return
    try:
        parts = message.text.split(maxsplit=2)
        name = parts[1]
        price = int(parts[2])
        conn = sqlite3.connect('key_bot.db')
        c = conn.cursor()
        c.execute("INSERT INTO hacks (name, price, active) VALUES (?, ?, 1)", (name, price))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ Hack '{name}' added with price ₹{price}")
    except:
        bot.send_message(message.chat.id, "Usage: /addhack <name> <price>")

@bot.message_handler(commands=['removehack'])
def remove_hack(message):
    if not is_admin(message.from_user.id):
        return
    try:
        hack_id = int(message.text.split()[1])
        conn = sqlite3.connect('key_bot.db')
        c = conn.cursor()
        c.execute("DELETE FROM hacks WHERE id=?", (hack_id,))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ Hack #{hack_id} removed")
    except:
        bot.send_message(message.chat.id, "Usage: /removehack <id>")

@bot.message_handler(commands=['setprice'])
def set_hack_price(message):
    if not is_admin(message.from_user.id):
        return
    try:
        parts = message.text.split()
        hack_id = int(parts[1])
        new_price = int(parts[2])
        conn = sqlite3.connect('key_bot.db')
        c = conn.cursor()
        c.execute("UPDATE hacks SET price=? WHERE id=?", (new_price, hack_id))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ Hack #{hack_id} price updated to ₹{new_price}")
    except:
        bot.send_message(message.chat.id, "Usage: /setprice <id> <newprice>")

@bot.message_handler(commands=['setdurationprice'])
def set_duration_price(message):
    if not is_admin(message.from_user.id):
        return
    try:
        parts = message.text.split()
        duration = parts[1].upper()
        price = int(parts[2])
        conn = sqlite3.connect('key_bot.db')
        c = conn.cursor()
        c.execute("UPDATE pricing SET price=? WHERE duration=?", (price, duration))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ {duration} price updated to ₹{price}")
    except:
        bot.send_message(message.chat.id, "Usage: /setdurationprice <duration> <price>")

# ============ WEBHOOK / POLLING ============
if __name__ == "__main__":
    print("🔥 OGGY_KILLER - KEY BOT ACTIVE 🔥")
    print(f"Bot running with admin IDs: {ADMIN_IDS}")
    bot.infinity_polling()