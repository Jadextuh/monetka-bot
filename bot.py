import asyncio
import random
import logging
import os
import sqlite3
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, 
    InlineKeyboardMarkup, 
    InlineKeyboardButton, 
    CallbackQuery,
    FSInputFile
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

# 1. ЗАГРУЗКА ТОКЕНА
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("Токен не найден! Проверьте файл .env")

logging.basicConfig(level=logging.INFO)

# 2. ПУТИ И БАЗА ДАННЫХ
# Папка, где лежит сам файл bot.py (например, e:\monetka)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")
DB_PATH = os.path.join(BASE_DIR, "bot_database.db")

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    total_heads INTEGER DEFAULT 0,
    total_tails INTEGER DEFAULT 0
)
""")
conn.commit()

# 3. ПОИСК КАРТИНОК (поддерживает .jpeg, .jpg, .png, .webp)
def get_photo_path(name: str) -> str:
    """
    Ищет файл с указанным именем в папке images и любым популярным расширением.
    Возвращает полный путь к файлу.
    """
    for ext in (".jpeg", ".jpg", ".png", ".webp"):
        path = os.path.join(IMAGES_DIR, name + ext)
        if os.path.exists(path):
            logging.info(f"Найдена картинка: {path}")
            return path
    
    files = os.listdir(IMAGES_DIR) if os.path.exists(IMAGES_DIR) else "Папка images не найдена"
    raise FileNotFoundError(
        f"Картинка '{name}' не найдена в {IMAGES_DIR}. Файлы в папке: {files}"
    )

# Проверяем наличие всех картинок при старте (чтобы сразу увидеть ошибку, если что-то не так)
PATH_MENU = get_photo_path("menu")
PATH_ABOUT = get_photo_path("about")
PATH_STATS = get_photo_path("stats")
PATH_HEADS = get_photo_path("heads")
PATH_TAILS = get_photo_path("tails")

# 4. ИНИЦИАЛИЗАЦИЯ БОТА
# Если используете прокси, раскомментируйте:
# from aiogram.client.session.aiohttp import AiohttpSession
# session = AiohttpSession(proxy="http://127.0.0.1:8080")
# bot = Bot(token=BOT_TOKEN, session=session)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- УМНАЯ КЛАВИАТУРА ---

def get_dynamic_kb(current_action: str = "main") -> InlineKeyboardMarkup:
    """
    Создает клавиатуру, скрывая кнопку текущего экрана.
    Исключение: кнопка 'Кинуть монетку' присутствует ВСЕГДА.
    """
    builder = InlineKeyboardBuilder()
    
    if current_action != "about":
        builder.add(InlineKeyboardButton(text="Обо мне ℹ️", callback_data="about"))
        
    # Кнопка "Кинуть монетку" всегда на месте
    builder.add(InlineKeyboardButton(text="Кинуть монетку 🪙", callback_data="flip"))
        
    if current_action != "stats":
        builder.add(InlineKeyboardButton(text="Статистика 📊", callback_data="stats"))
        
    if current_action != "main":
        builder.add(InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"))
        
    builder.adjust(1) 
    return builder.as_markup()

# --- ТЕКСТЫ ---
ABOUT_TEXT = (
    "👋 **Привет! Я бот-монетка.**\n\n"
    "Я умею подкидывать монетку и вести общую статистику.\n"
    "Выбирай действие на кнопках ниже!"
)
MENU_TEXT = "🏠 Вы в главном меню. Выберите действие:"

# --- ОБРАБОТЧИКИ ---

@dp.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username or "Без имени"
    
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
        conn.commit()

    await message.answer_photo(
        photo=FSInputFile(PATH_ABOUT),
        caption=ABOUT_TEXT,
        parse_mode="Markdown",
        reply_markup=get_dynamic_kb("about")
    )


@dp.callback_query(F.data == "main_menu")
async def show_main_menu(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer_photo(
        photo=FSInputFile(PATH_MENU),
        caption=MENU_TEXT,
        reply_markup=get_dynamic_kb("main")
    )


@dp.callback_query(F.data == "about")
async def show_about(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer_photo(
        photo=FSInputFile(PATH_ABOUT),
        caption=ABOUT_TEXT,
        parse_mode="Markdown",
        reply_markup=get_dynamic_kb("about")
    )


@dp.callback_query(F.data == "flip")
async def process_flip(callback: CallbackQuery):
    await callback.answer()
    
    user_id = callback.from_user.id
    is_heads = random.choice([True, False]) 
    
    if is_heads:
        path = PATH_HEADS
        result_text = "🦅 Выпал **Орёл**!"
        column = "total_heads"
    else:
        path = PATH_TAILS
        result_text = "🪙 Выпала **Решка**!"
        column = "total_tails"
        
    cursor.execute(f"UPDATE users SET {column} = {column} + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    
    await callback.message.answer_photo(
        photo=FSInputFile(path),
        caption=result_text,
        parse_mode="Markdown",
        reply_markup=get_dynamic_kb("flip")
    )


@dp.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery):
    await callback.answer()
    
    cursor.execute("SELECT SUM(total_heads), SUM(total_tails) FROM users")
    heads, tails = cursor.fetchone()
    
    heads = heads or 0
    tails = tails or 0
    total = heads + tails
    
    text = (
        "📊 **Общая статистика:**\n\n"
        f"🦅 Орлов выпало: {heads}\n"
        f"🪙 Решек выпало: {tails}\n"
        f"🔄 Всего бросков: {total}"
    )
    
    await callback.message.answer_photo(
        photo=FSInputFile(PATH_STATS),
        caption=text,
        parse_mode="Markdown",
        reply_markup=get_dynamic_kb("stats")
    )


import os
from aiohttp import web

async def health(request):
    return web.Response(text="OK")

async def start_health_server():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 8080)))
    await site.start()

async def main():
    await start_health_server()   # ← Railway видит живой порт
    await dp.start_polling(bot)   # ← бот работает через polling

if __name__ == "__main__":
    asyncio.run(main())