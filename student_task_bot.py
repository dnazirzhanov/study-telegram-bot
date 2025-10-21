from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import sqlite3
from datetime import datetime
import pytz
import asyncio
import schedule
import threading
import time
import logging
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Bot Configuration from .env file
BOT_TOKEN = os.getenv('BOT_TOKEN')
GROUP_CHAT_ID = int(os.getenv('GROUP_CHAT_ID'))

# Validate environment variables
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN not found in .env file")
if not GROUP_CHAT_ID:
    raise ValueError("❌ GROUP_CHAT_ID not found in .env file")

# Bishkek timezone
BISHKEK_TZ = pytz.timezone('Asia/Bishkek')

# ... (rest of your code remains the same)

# Database setup
def init_db():
    conn = sqlite3.connect('study_group.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS students
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  name TEXT UNIQUE,
                  telegram_username TEXT,
                  is_active BOOLEAN DEFAULT TRUE)''')
    c.execute('''CREATE TABLE IF NOT EXISTS daily_reports
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  student_name TEXT,
                  report_date DATE,
                  submitted_at TIMESTAMP)''')
    conn.commit()
    conn.close()

init_db()

def get_db_connection():
    return sqlite3.connect('study_group.db')

def add_student(name, telegram_username=""):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute('INSERT OR IGNORE INTO students (name, telegram_username) VALUES (?, ?)', 
                  (name, telegram_username))
        conn.commit()
        return True
    except:
        return False
    finally:
        conn.close()

def remove_student(name):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM students WHERE name = ?', (name,))
    conn.commit()
    conn.close()

def get_all_students():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT name, telegram_username FROM students WHERE is_active = TRUE')
    students = c.fetchall()
    conn.close()
    return students

def mark_report_submitted(student_name):
    conn = get_db_connection()
    c = conn.cursor()
    today = datetime.now(BISHKEK_TZ).date()
    
    c.execute('SELECT id FROM daily_reports WHERE student_name = ? AND report_date = ?', 
              (student_name, today))
    existing = c.fetchone()
    
    if not existing:
        c.execute('INSERT INTO daily_reports (student_name, report_date, submitted_at) VALUES (?, ?, ?)',
                  (student_name, today, datetime.now(BISHKEK_TZ)))
    
    conn.commit()
    conn.close()

def get_today_reports_status():
    conn = get_db_connection()
    c = conn.cursor()
    today = datetime.now(BISHKEK_TZ).date()
    
    c.execute('SELECT name FROM students WHERE is_active = TRUE')
    all_students = [row[0] for row in c.fetchall()]
    
    c.execute('SELECT student_name FROM daily_reports WHERE report_date = ?', (today,))
    submitted_students = [row[0] for row in c.fetchall()]
    
    not_submitted = [student for student in all_students if student not in submitted_students]
    
    conn.close()
    return submitted_students, not_submitted

def clear_today_reports():
    conn = get_db_connection()
    c = conn.cursor()
    today = datetime.now(BISHKEK_TZ).date()
    c.execute('DELETE FROM daily_reports WHERE report_date = ?', (today,))
    conn.commit()
    conn.close()

# Bot command handlers
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Study Group Bot Commands:\n"
        "/addstudent <name> - Add student\n"
        "/removestudent <name> - Remove student\n" 
        "/liststudents - Show all students\n"
        "/report - Submit daily report\n"
        "/help - Show help"
    )

async def add_student_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.args:
        student_name = ' '.join(context.args)
        if add_student(student_name):
            await update.message.reply_text(f"✅ Added student: {student_name}")
        else:
            await update.message.reply_text("❌ Failed to add student")
    else:
        await update.message.reply_text("Usage: /addstudent <student_name>")

async def remove_student_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.args:
        student_name = ' '.join(context.args)
        remove_student(student_name)
        await update.message.reply_text(f"✅ Removed student: {student_name}")
    else:
        await update.message.reply_text("Usage: /removestudent <student_name>")

async def list_students_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    students = get_all_students()
    if students:
        student_list = "📋 Tracked Students:\n\n" + "\n".join([f"• {name} ({username})" if username else f"• {name}" for name, username in students])
        await update.message.reply_text(student_list)
    else:
        await update.message.reply_text("No students added yet. Use /addstudent <name>")

async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    student_name = update.effective_user.first_name
    mark_report_submitted(student_name)
    await update.message.reply_text(f"✅ Thank you {student_name}! Report submitted.")

# Scheduled messages (same as before)
async def send_morning_reminder():
    try:
        application = Application.builder().token(BOT_TOKEN).build()
        message = "🌅 Good morning! 📚 Work on your tasks today! 💪"
        await application.bot.send_message(chat_id=GROUP_CHAT_ID, text=message)
        print("✅ Morning reminder sent")
    except Exception as e:
        print(f"❌ Morning error: {e}")

async def send_evening_report_request():
    try:
        application = Application.builder().token(BOT_TOKEN).build()
        students = get_all_students()
        
        if students:
            mentions = " ".join([f"@{username}" if username else name for name, username in students])
            message = f"📝 Evening report time!\n\n{mentions}\n\nUse /report to submit!"
        else:
            message = "📝 Evening report time! Use /report to submit!"
        
        await application.bot.send_message(chat_id=GROUP_CHAT_ID, text=message)
        print("✅ Evening request sent")
    except Exception as e:
        print(f"❌ Evening error: {e}")

async def send_midnight_summary():
    try:
        application = Application.builder().token(BOT_TOKEN).build()
        submitted, not_submitted = get_today_reports_status()
        
        message = "📊 Daily Report Summary\n\n"
        if submitted:
            message += "✅ Submitted:\n" + "\n".join([f"• {s}" for s in submitted]) + "\n\n"
        if not_submitted:
            message += "❌ Missing:\n" + "\n".join([f"• {s}" for s in not_submitted])
        else:
            message += "🎉 All reports submitted!"
        
        await application.bot.send_message(chat_id=GROUP_CHAT_ID, text=message)
        print("✅ Midnight summary sent")
        clear_today_reports()
    except Exception as e:
        print(f"❌ Midnight error: {e}")

def run_scheduler():
    schedule.every().day.at("08:00", BISHKEK_TZ).do(lambda: asyncio.run(send_morning_reminder()))
    schedule.every().day.at("20:00", BISHKEK_TZ).do(lambda: asyncio.run(send_evening_report_request()))
    schedule.every().day.at("23:59", BISHKEK_TZ).do(lambda: asyncio.run(send_midnight_summary()))
    
    while True:
        schedule.run_pending()
        time.sleep(60)

def main():
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("addstudent", add_student_command))
    application.add_handler(CommandHandler("removestudent", remove_student_command))
    application.add_handler(CommandHandler("liststudents", list_students_command))
    application.add_handler(CommandHandler("report", report_command))
    
    print("🤖 Bot running...")
    application.run_polling()

if __name__ == '__main__':
    main()




# Add this PORT configuration for cloud deployment
import os

if __name__ == '__main__':
    # For cloud deployment
    port = int(os.environ.get('PORT', 8443))
    
    # Start scheduler
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    # Create application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("addstudent", add_student_command))
    application.add_handler(CommandHandler("removestudent", remove_student_command))
    application.add_handler(CommandHandler("liststudents", list_students_command))
    application.add_handler(CommandHandler("report", report_command))
    
    print("🤖 Study Group Bot is running on cloud...")
    print(f"🎯 Group Chat ID: {GROUP_CHAT_ID}")
    print("⏰ Schedule: 8:00 AM, 8:00 PM, 11:59 PM (Bishkek time)")
    
    # Start the bot
    application.run_polling()