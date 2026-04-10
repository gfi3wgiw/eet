import telebot
from telebot.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
import threading
import time
from datetime import datetime
import json
import os

# ТВОИ ДАННЫЕ
TOKEN = "8575113167:AAFDohDEdqO4DgLwmxH7AJoQyaej6-eNjes"
ADMIN_ID = 8423212939

bot = telebot.TeleBot(TOKEN)

# Хранилище
users = set()
scheduled_tasks = []
task_counter = 0
temp_data = {}  # Для временного хранения данных при многошаговых операциях

# Загрузка задач из файла
def load_tasks():
    global scheduled_tasks, task_counter
    if os.path.exists("schedules.json"):
        with open("schedules.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            scheduled_tasks = data.get("tasks", [])
            task_counter = data.get("counter", 0)
            for task in scheduled_tasks:
                task['time'] = datetime.fromisoformat(task['time'])
    else:
        scheduled_tasks = []
        task_counter = 0

def save_tasks():
    tasks_to_save = []
    for task in scheduled_tasks:
        task_copy = task.copy()
        task_copy['time'] = task['time'].isoformat()
        tasks_to_save.append(task_copy)
    with open("schedules.json", "w", encoding="utf-8") as f:
        json.dump({"tasks": tasks_to_save, "counter": task_counter}, f, ensure_ascii=False, indent=2)

def save_users():
    with open("users.json", "w", encoding="utf-8") as f:
        json.dump(list(users), f)

def load_users():
    global users
    if os.path.exists("users.json"):
        with open("users.json", "r", encoding="utf-8") as f:
            users = set(json.load(f))

# Проверка и выполнение задач
def check_schedules():
    now = datetime.now()
    tasks_to_remove = []
    for task in scheduled_tasks:
        if task['time'] <= now:
            try:
                if task['type'] == 'text':
                    bot.send_message(task['user_id'], task['content'])
                    bot.send_message(ADMIN_ID, f"✅ Выполнена отложенная отправка (текст) для {task['user_id']}")
                elif task['type'] == 'photo':
                    bot.send_photo(task['user_id'], task['photo_id'], caption=task.get('caption', ''))
                    bot.send_message(ADMIN_ID, f"✅ Выполнена отложенная отправка (фото) для {task['user_id']}")
                tasks_to_remove.append(task)
            except Exception as e:
                bot.send_message(ADMIN_ID, f"❌ Ошибка при отложенной отправке: {e}")
                tasks_to_remove.append(task)
    
    for task in tasks_to_remove:
        scheduled_tasks.remove(task)
    if tasks_to_remove:
        save_tasks()

def scheduler_loop():
    while True:
        check_schedules()
        time.sleep(30)

threading.Thread(target=scheduler_loop, daemon=True).start()

# ========== ГЛАВНОЕ АДМИН-МЕНЮ ==========
def admin_panel():
    keyboard = InlineKeyboardMarkup(row_width=2)
    buttons = [
        InlineKeyboardButton("📊 Статистика", callback_data="stats"),
        InlineKeyboardButton("👥 Список юзеров", callback_data="users_list"),
        InlineKeyboardButton("💬 Отправить сообщение", callback_data="send_msg"),
        InlineKeyboardButton("🖼️ Отправить фото", callback_data="send_photo"),
        InlineKeyboardButton("💰 Donate (оплата)", callback_data="donate"),
        InlineKeyboardButton("📢 Рассылка", callback_data="broadcast"),
        InlineKeyboardButton("⏰ Отложенная отправка", callback_data="scheduled_menu"),
        InlineKeyboardButton("📅 Список задач", callback_data="list_schedules"),
        InlineKeyboardButton("❌ Отмена задачи", callback_data="cancel_schedule")
    ]
    keyboard.add(*buttons)
    return keyboard

@bot.message_handler(commands=['admin'])
def admin_command(message: Message):
    if message.from_user.id != ADMIN_ID:
        bot.send_message(message.chat.id, "⛔ У вас нет доступа к админ-панели")
        return
    bot.send_message(ADMIN_ID, "🔐 **Админ-панель**\nВыберите действие:", reply_markup=admin_panel(), parse_mode="Markdown")

# ========== СТАРТ ==========
@bot.message_handler(commands=['start'])
def start_command(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username or "без юзернейма"
    
    if user_id not in users:
        users.add(user_id)
        save_users()
        bot.send_message(ADMIN_ID, f"🔵 НОВЫЙ ЮЗЕР!\n👤 @{username}\n🆔 ID: `{user_id}`", parse_mode="Markdown")
    # Пользователю НИЧЕГО не отправляем

# ========== ПЕРЕСЫЛКА ВСЕГО ОТ ЮЗЕРА АДМИНУ ==========
@bot.message_handler(func=lambda msg: msg.from_user.id != ADMIN_ID, content_types=['text', 'photo', 'video', 'document', 'audio', 'sticker', 'voice'])
def forward_to_admin(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username or "без юзернейма"
    
    try:
        if message.text:
            bot.send_message(ADMIN_ID, f"📩 Сообщение от @{username} (ID: {user_id}):\n{message.text}")
        elif message.photo:
            bot.send_photo(ADMIN_ID, message.photo[-1].file_id, caption=f"📸 Фото от @{username} (ID: {user_id})")
        elif message.video:
            bot.send_video(ADMIN_ID, message.video.file_id, caption=f"🎥 Видео от @{username} (ID: {user_id})")
        elif message.document:
            bot.send_document(ADMIN_ID, message.document.file_id, caption=f"📎 Файл от @{username} (ID: {user_id})")
        elif message.voice:
            bot.send_voice(ADMIN_ID, message.voice.file_id, caption=f"🎤 Голосовое от @{username} (ID: {user_id})")
        else:
            bot.send_message(ADMIN_ID, f"📦 Контент от @{username} (ID: {user_id})")
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ Ошибка: {e}")

# ========== ОБРАБОТЧИКИ ИНЛАЙН-КНОПОК ==========
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "⛔ Нет доступа")
        return
    
    data = call.data
    
    # Статистика
    if data == "stats":
        stats_text = f"📊 **Статистика бота**\n\n👥 Пользователей: {len(users)}\n⏰ Запланировано задач: {len(scheduled_tasks)}"
        bot.edit_message_text(stats_text, ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=back_button())
    
    # Список пользователей
    elif data == "users_list":
        if not users:
            bot.edit_message_text("📭 Пользователей пока нет.", ADMIN_ID, call.message.message_id, reply_markup=back_button())
        else:
            user_list = "\n".join([f"🆔 `{uid}`" for uid in users])
            text = f"👥 **Список пользователей** ({len(users)}):\n\n{user_list}"
            bot.edit_message_text(text, ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=back_button())
    
    # Отправить сообщение
    elif data == "send_msg":
        bot.edit_message_text("✏️ Введите ID пользователя и текст в формате:\n`ID ТЕКСТ`\n\nПример: `8423212939 Привет!`", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_send_message)
    
    # Отправить фото
    elif data == "send_photo":
        bot.edit_message_text("📸 Введите ID пользователя:\n\nПример: `8423212939`", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_send_photo_get_id)
    
    # Donate
    elif data == "donate":
        bot.edit_message_text("💰 Введите ID пользователя и сумму в формате:\n`ID СУММА`\n\nПример: `8423212939 500`", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_donate)
    
    # Рассылка
    elif data == "broadcast":
        bot.edit_message_text("📢 Введите текст для рассылки всем пользователям:", ADMIN_ID, call.message.message_id, reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_broadcast)
    
    # Меню отложенной отправки
    elif data == "scheduled_menu":
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton("📝 Отложенный текст", callback_data="schedule_text"))
        keyboard.add(InlineKeyboardButton("🖼️ Отложенное фото", callback_data="schedule_photo"))
        keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin"))
        bot.edit_message_text("⏰ **Отложенная отправка**\nВыберите тип:", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=keyboard)
    
    # Отложенный текст
    elif data == "schedule_text":
        bot.edit_message_text("✏️ Введите данные в формате:\n`ID ГГГГ-ММ-ДД ЧЧ:ММ ТЕКСТ`\n\nПример:\n`8423212939 2026-04-11 15:30 Привет!`", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_schedule_text)
    
    # Отложенное фото
    elif data == "schedule_photo":
        bot.edit_message_text("📸 Введите ID пользователя и дату в формате:\n`ID ГГГГ-ММ-ДД ЧЧ:ММ`\n\nПример: `8423212939 2026-04-11 15:30`\n\nПосле этого отправьте фото.", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_schedule_photo_get_data)
    
    # Список задач
    elif data == "list_schedules":
        if not scheduled_tasks:
            bot.edit_message_text("📭 Нет запланированных задач", ADMIN_ID, call.message.message_id, reply_markup=back_button())
        else:
            tasks_list = []
            for task in scheduled_tasks:
                task_type = "📝 Текст" if task['type'] == 'text' else "🖼️ Фото"
                tasks_list.append(f"#{task['id']} | {task_type} | Юзер: {task['user_id']} | {task['time'].strftime('%Y-%m-%d %H:%M')}")
            text = f"📅 **Запланированные задачи** ({len(scheduled_tasks)}):\n\n" + "\n".join(tasks_list)
            bot.edit_message_text(text, ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=back_button())
    
    # Отмена задачи
    elif data == "cancel_schedule":
        bot.edit_message_text("❌ Введите номер задачи для отмены:\n\nПример: `1`", ADMIN_ID, call.message.message_id, reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_cancel_schedule)
    
    # Назад в админку
    elif data == "back_to_admin":
        bot.edit_message_text("🔐 **Админ-панель**\nВыберите действие:", ADMIN_ID, call.message.message_id, parse_mode="Markdown", reply_markup=admin_panel())

# ========== ОБРАБОТЧИКИ ШАГОВ ==========
def process_send_message(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    try:
        parts = message.text.split(maxsplit=1)
        if len(parts) != 2:
            bot.send_message(ADMIN_ID, "❌ Неверный формат. Используйте: ID ТЕКСТ", reply_markup=admin_panel())
            return
        target_id = int(parts[0])
        text = parts[1]
        bot.send_message(target_id, text)
        bot.send_message(ADMIN_ID, f"✅ Отправлено пользователю {target_id}", reply_markup=admin_panel())
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ Ошибка: {e}", reply_markup=admin_panel())

def process_send_photo_get_id(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    try:
        target_id = int(message.text.strip())
        temp_data['photo_target'] = target_id
        bot.send_message(ADMIN_ID, "📸 Теперь отправьте фото (можно с подписью):", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_send_photo_final)
    except:
        bot.send_message(ADMIN_ID, "❌ Неверный ID", reply_markup=admin_panel())

def process_send_photo_final(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    if not message.photo:
        bot.send_message(ADMIN_ID, "❌ Это не фото. Отправьте фото.", reply_markup=admin_panel())
        return
    target_id = temp_data.get('photo_target')
    caption = message.caption or ""
    try:
        bot.send_photo(target_id, message.photo[-1].file_id, caption=caption)
        bot.send_message(ADMIN_ID, f"✅ Фото отправлено пользователю {target_id}", reply_markup=admin_panel())
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ Ошибка: {e}", reply_markup=admin_panel())

def process_donate(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    try:
        parts = message.text.split()
        if len(parts) != 2:
            bot.send_message(ADMIN_ID, "❌ Неверный формат. Используйте: ID СУММА", reply_markup=admin_panel())
            return
        target_id = int(parts[0])
        amount = parts[1]
        donate_text = f"💸 Сумма к оплате: {amount} руб.\nСсылка: [оплатить](https://example.com/pay?amount={amount})"
        bot.send_message(target_id, donate_text, parse_mode="Markdown", disable_web_page_preview=True)
        bot.send_message(ADMIN_ID, f"💰 Запрос оплаты на {amount} руб. отправлен {target_id}", reply_markup=admin_panel())
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ Ошибка: {e}", reply_markup=admin_panel())

def process_broadcast(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    text = message.text
    sent = 0
    bot.send_message(ADMIN_ID, "📢 Начинаю рассылку...")
    for uid in users:
        try:
            bot.send_message(uid, text)
            sent += 1
            time.sleep(0.05)
        except:
            pass
    bot.send_message(ADMIN_ID, f"✅ Рассылка завершена. Отправлено {sent} пользователям.", reply_markup=admin_panel())

def process_schedule_text(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    try:
        parts = message.text.split(maxsplit=3)
        if len(parts) < 4:
            bot.send_message(ADMIN_ID, "❌ Неверный формат", reply_markup=admin_panel())
            return
        target_id = int(parts[0])
        date_str = parts[1]
        time_str = parts[2]
        text = parts[3]
        datetime_str = f"{date_str} {time_str}"
        schedule_time = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M")
        
        if schedule_time <= datetime.now():
            bot.send_message(ADMIN_ID, "❌ Нельзя в прошлом!", reply_markup=admin_panel())
            return
        
        global task_counter
        task_counter += 1
        task = {'id': task_counter, 'user_id': target_id, 'type': 'text', 'content': text, 'time': schedule_time}
        scheduled_tasks.append(task)
        save_tasks()
        bot.send_message(ADMIN_ID, f"✅ Запланировано! Задача #{task_counter}\nВремя: {schedule_time}", reply_markup=admin_panel())
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ Ошибка: {e}", reply_markup=admin_panel())

def process_schedule_photo_get_data(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    try:
        parts = message.text.split()
        if len(parts) != 3:
            bot.send_message(ADMIN_ID, "❌ Неверный формат", reply_markup=admin_panel())
            return
        target_id = int(parts[0])
        date_str = parts[1]
        time_str = parts[2]
        datetime_str = f"{date_str} {time_str}"
        schedule_time = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M")
        
        if schedule_time <= datetime.now():
            bot.send_message(ADMIN_ID, "❌ Нельзя в прошлом!", reply_markup=admin_panel())
            return
        
        temp_data['schedule_photo'] = {'target_id': target_id, 'schedule_time': schedule_time}
        bot.send_message(ADMIN_ID, "📸 Теперь отправьте фото (можно с подписью):", reply_markup=cancel_button())
        bot.register_next_step_handler_by_chat_id(ADMIN_ID, process_schedule_photo_final)
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ Ошибка: {e}", reply_markup=admin_panel())

def process_schedule_photo_final(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    if not message.photo:
        bot.send_message(ADMIN_ID, "❌ Это не фото", reply_markup=admin_panel())
        return
    
    data = temp_data.get('schedule_photo')
    if not data:
        bot.send_message(ADMIN_ID, "❌ Ошибка, начните заново", reply_markup=admin_panel())
        return
    
    global task_counter
    task_counter += 1
    task = {
        'id': task_counter,
        'user_id': data['target_id'],
        'type': 'photo',
        'photo_id': message.photo[-1].file_id,
        'caption': message.caption or "",
        'time': data['schedule_time']
    }
    scheduled_tasks.append(task)
    save_tasks()
    bot.send_message(ADMIN_ID, f"✅ Фото запланировано! Задача #{task_counter}\nВремя: {data['schedule_time']}", reply_markup=admin_panel())

def process_cancel_schedule(message: Message):
    if message.text == "/cancel":
        bot.send_message(ADMIN_ID, "❌ Отменено", reply_markup=admin_panel())
        return
    try:
        task_id = int(message.text.strip())
        task_to_remove = None
        for task in scheduled_tasks:
            if task['id'] == task_id:
                task_to_remove = task
                break
        if task_to_remove:
            scheduled_tasks.remove(task_to_remove)
            save_tasks()
            bot.send_message(ADMIN_ID, f"✅ Задача #{task_id} отменена", reply_markup=admin_panel())
        else:
            bot.send_message(ADMIN_ID, f"❌ Задача #{task_id} не найдена", reply_markup=admin_panel())
    except:
        bot.send_message(ADMIN_ID, "❌ Неверный номер", reply_markup=admin_panel())

# ========== ВСПОМОГАТЕЛЬНЫЕ КНОПКИ ==========
def back_button():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin"))
    return keyboard

def cancel_button():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("❌ Отмена", callback_data="back_to_admin"))
    return keyboard

# ========== ЗАПУСК ==========
load_users()
load_tasks()

print("=" * 40)
print("✅ БОТ ЗАПУЩЕН!")
print(f"👑 Админ ID: {ADMIN_ID}")
print(f"👥 Загружено пользователей: {len(users)}")
print(f"📅 Загружено задач: {len(scheduled_tasks)}")
print("=" * 40)
print("🔐 Админ-панель: напиши /admin")
print("=" * 40)

bot.infinity_polling()
