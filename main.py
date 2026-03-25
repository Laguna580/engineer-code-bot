import logging
import os
import asyncio
import re
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.exceptions import TelegramBadRequest
import pytz

# ========== ИМПОРТ НАСТРОЕК ==========
import config

# ========== НАСТРОЙКА ЛОГИРОВАНИЯ ==========
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ========== ИНИЦИАЛИЗАЦИЯ БОТА ==========
API_TOKEN = os.getenv('BOT_TOKEN')
if not API_TOKEN:
    logger.error("❌ BOT_TOKEN не найден в переменных окружения!")
    exit(1)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# Часовые пояса
DISPLAY_TZ = pytz.timezone(config.DISPLAY_TIMEZONE)
CHINA_TZ = pytz.timezone(config.CHINA_TIMEZONE)

# Глобальная переменная для хранения ID сообщения
current_message_id = config.MESSAGE_ID_TO_EDIT

# ========== ДАННЫЕ О ЧАСОВЫХ ПОЯСАХ ==========
TIMEZONES = [
    {"name": "UTC−11", "offset": -11, "code_suffix": "830"},
    {"name": "UTC−10", "offset": -10, "code_suffix": "831"},
    {"name": "UTC−9",  "offset": -9,  "code_suffix": "8210"},
    {"name": "UTC−8",  "offset": -8,  "code_suffix": "8211"},
    {"name": "UTC−7",  "offset": -7,  "code_suffix": "8212"},
    {"name": "UTC−6",  "offset": -6,  "code_suffix": "8213"},
    {"name": "UTC−5",  "offset": -5,  "code_suffix": "8214"},
    {"name": "UTC−4",  "offset": -4,  "code_suffix": "8215"},
    {"name": "UTC−3",  "offset": -3,  "code_suffix": "8216"},
    {"name": "UTC−2",  "offset": -2,  "code_suffix": "8217"},
    {"name": "UTC−1",  "offset": -1,  "code_suffix": "8218"},
    {"name": "UTC+0",  "offset": 0,   "code_suffix": "8219"},
    {"name": "UTC+1",  "offset": 1,   "code_suffix": "822"},
    {"name": "UTC+2",  "offset": 2,   "code_suffix": "823"},
    {"name": "UTC+3",  "offset": 3,   "code_suffix": "824"},
    {"name": "UTC+4",  "offset": 4,   "code_suffix": "825"},
    {"name": "UTC+5",  "offset": 5,   "code_suffix": "826"},
    {"name": "UTC+6",  "offset": 6,   "code_suffix": "827"},
    {"name": "UTC+7",  "offset": 7,   "code_suffix": "828"},
    {"name": "UTC+8",  "offset": 8,   "code_suffix": "829"},
    {"name": "UTC+9",  "offset": 9,   "code_suffix": "8210"},
    {"name": "UTC+10", "offset": 10,  "code_suffix": "8211"},
    {"name": "UTC+11", "offset": 11,  "code_suffix": "830"},
    {"name": "UTC+12", "offset": 12,  "code_suffix": "831"},
]

# ========== ФУНКЦИИ ДЛЯ ЭКРАНИРОВАНИЯ MARKDOWNV2 ==========
def escape_markdown(text: str) -> str:
    """Экранирует специальные символы для MarkdownV2"""
    special_chars = r'_*[]()~`>#+-=|{}.!'
    return re.sub(f'([{re.escape(special_chars)}])', r'\\\1', text)

# ========== ФУНКЦИИ ГЕНЕРАЦИИ КОДОВ ==========
def get_local_time(timezone_name: str = None) -> datetime:
    """Возвращает текущее время в указанном часовом поясе"""
    if timezone_name is None:
        tz = DISPLAY_TZ
    else:
        tz = pytz.timezone(timezone_name)
    return datetime.now(tz)

def get_china_time() -> datetime:
    """Возвращает текущее время в Китае (UTC+8)"""
    return datetime.now(CHINA_TZ)

def generate_code_for_time(target_time: datetime) -> str:
    """
    Генерирует код для конкретного времени по формуле:
    #*[месяц+5][день][час в 12-ч формате]
    """
    month_part = target_time.month + 5
    day_part = target_time.day
    hour_12 = target_time.hour % 12
    if hour_12 == 0:
        hour_12 = 12
    hour_part = hour_12
    
    return f"#*{month_part}{day_part}{hour_part}"

def generate_code_for_offset(offset_hours: int) -> str:
    """Генерирует код для указанного смещения UTC"""
    utc_now = datetime.now(pytz.UTC)
    local_time = utc_now + timedelta(hours=offset_hours)
    return generate_code_for_time(local_time)

def get_current_time_for_offset(offset_hours: int) -> str:
    """Возвращает текущее время для указанного смещения UTC в формате ЧЧ:ММ"""
    utc_now = datetime.now(pytz.UTC)
    local_time = utc_now + timedelta(hours=offset_hours)
    return local_time.strftime("%H:%M")

def generate_all_timezone_data() -> list:
    """Генерирует данные для всех часовых поясов"""
    data = []
    utc_now = datetime.now(pytz.UTC)
    
    for tz_info in TIMEZONES:
        local_time = utc_now + timedelta(hours=tz_info["offset"])
        current_time = local_time.strftime("%H:%M")
        code = generate_code_for_time(local_time)
        data.append({
            "name": tz_info["name"],
            "time": current_time,
            "code": code
        })
    
    return sorted(data, key=lambda x: TIMEZONES[[t["name"] for t in TIMEZONES].index(x["name"])]["offset"])

def generate_china_codes_for_day() -> list:
    """
    Генерирует коды на все часы текущего дня по Китайскому времени
    Возвращает список: [{"hour": 0, "time": "00:00", "code": "#*..."}, ...]
    """
    now_china = get_china_time()
    codes = []
    
    for hour in range(24):
        time_point = now_china.replace(hour=hour, minute=0, second=0, microsecond=0)
        code = generate_code_for_time(time_point)
        time_str = time_point.strftime("%H:%M")
        codes.append({
            "hour": hour,
            "time": time_str,
            "code": code
        })
    
    return codes

def format_codes_table_html(data: list, update_time: datetime, china_codes: list = None) -> str:
    """
    Форматирует коды в виде красивой таблицы.
    Если переданы china_codes, добавляет блок с полным расписанием Китая.
    """
    
    # Основная таблица всех поясов
    table = (
        f"🔄 Обновлено: 📅 {update_time.strftime('%d.%m.%Y')} 🕒 {update_time.strftime('%H:%M:%S')} ({config.DISPLAY_TIMEZONE})\n\n"
        f"<b>🌍 Все часовые пояса (текущее время)</b>\n\n"
        f"<pre>"
        f"┌──────────────┬──────────┬─────────┐\n"
        f"│ Часовой пояс │  Время   │   Код   │\n"
        f"├──────────────┼──────────┼─────────┤\n"
    )
    
    for item in data:
        table += f"│ {item['name']:12} │  {item['time']}   │ {item['code']:7} │\n"
    
    table += f"└──────────────┴──────────┴─────────┘\n</pre>\n\n"
    
    # Блок с полным расписанием Китая
    if china_codes:
        table += (
            f"<b>🇨🇳 Китай (UTC+8) — коды на весь день</b>\n\n"
            f"<pre>"
            f"┌──────────┬──────────┬─────────┐\n"
            f"│   Время  │  Час     │   Код   │\n"
            f"├──────────┼──────────┼─────────┤\n"
        )
        
        for item in china_codes:
            hour_display = f"{item['hour']:02d}:00"
            table += f"│ {item['time']:<8} │ {hour_display:<8} │ {item['code']:7} │\n"
        
        table += (
            f"└──────────┴──────────┴─────────┘\n"
            f"</pre>\n"
            f"⏰ Коды указаны для каждого часа (00:00 - 23:00)\n\n"
        )
    
    table += f"🔄 Следующее обновление через 1 час"
    
    return table

# ========== ФУНКЦИИ ДЛЯ РАБОТЫ С СООБЩЕНИЕМ ==========
async def get_or_create_message() -> int:
    """Возвращает ID сообщения для редактирования"""
    global current_message_id
    
    if current_message_id:
        try:
            await bot.get_chat(config.GROUP_CHAT_ID)
            return current_message_id
        except:
            logger.warning(f"⚠️ Сообщение {current_message_id} не найдено, создаю новое")
            current_message_id = None
    
    try:
        data = generate_all_timezone_data()
        china_codes = generate_china_codes_for_day()
        now_local = get_local_time()
        text = format_codes_table_html(data, now_local, china_codes)
        
        msg = await bot.send_message(
            chat_id=config.GROUP_CHAT_ID,
            message_thread_id=config.TARGET_THREAD_ID,
            text=text,
            parse_mode="HTML"
        )
        
        current_message_id = msg.message_id
        logger.info(f"✅ Создано новое сообщение с ID: {current_message_id}")
        
        if config.PIN_MESSAGE:
            try:
                await bot.pin_chat_message(
                    chat_id=config.GROUP_CHAT_ID,
                    message_id=current_message_id,
                    disable_notification=True
                )
                logger.info("📌 Сообщение закреплено")
            except Exception as e:
                logger.error(f"❌ Не удалось закрепить сообщение: {e}")
        
        return current_message_id
        
    except Exception as e:
        logger.error(f"❌ Ошибка при создании сообщения: {e}")
        raise

async def update_codes_message():
    """Обновляет существующее сообщение с кодами"""
    global current_message_id
    
    try:
        if not current_message_id:
            current_message_id = await get_or_create_message()
        
        data = generate_all_timezone_data()
        china_codes = generate_china_codes_for_day()
        now_local = get_local_time()
        new_text = format_codes_table_html(data, now_local, china_codes)
        
        await bot.edit_message_text(
            chat_id=config.GROUP_CHAT_ID,
            message_id=current_message_id,
            text=new_text,
            parse_mode="HTML"
        )
        
        logger.info(f"✅ Сообщение {current_message_id} обновлено в {now_local.strftime('%H:%M')}")
        
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            logger.debug("Сообщение не изменилось")
        else:
            logger.error(f"❌ Ошибка при редактировании: {e}")
            current_message_id = None
    except Exception as e:
        logger.error(f"❌ Ошибка при обновлении: {e}")
        current_message_id = None

# ========== КОМАНДЫ ==========
@dp.message(Command("start", "help"))
async def send_welcome(message: Message):
    """Приветственное сообщение (MarkdownV2)"""
    text = (
        "👋 Привет\\! Я бот для генерации кодов в инженерное меню\\.\n\n"
        "📌 *Доступные команды:*\n"
        "/table — таблица всех поясов \\+ полный день Китая\n"
        "/china — таблица кодов по Китайскому времени \\(UTC\\+8\\) на сутки\n"
        "/china\\_now — текущий код по Китайскому времени\n"
        "/code_utc \\[смещение\\] — код для конкретного UTC \\(например\\: /code_utc 3\\)\n"
        "/now — текущее время\n"
        "/timezones — список поддерживаемых поясов\n"
        "/config — показать текущие настройки\n"
        "/reset\\_message — создать новое сообщение \\(если что\\-то сломалось\\)\n\n"
        "🤖 Бот автоматически обновляет таблицу каждый час"
    )
    await message.answer(text, parse_mode="MarkdownV2")

@dp.message(Command("china_now"))
async def send_china_now(message: Message):
    """Отправляет текущий код по Китайскому времени"""
    try:
        china_time = get_china_time()
        code = generate_code_for_time(china_time)
        
        text = (
            f"🇨🇳 *Китайское время \\(UTC\\+8\\)*\n\n"
            f"📅 {escape_markdown(china_time.strftime('%d.%m.%Y'))}\n"
            f"🕒 {escape_markdown(china_time.strftime('%H:%M'))}\n"
            f"🔑 *{code}*"
        )
        await message.answer(text, parse_mode="MarkdownV2")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
        logger.error(f"Error in /china_now: {e}")

@dp.message(Command("china"))
async def send_china_codes(message: Message):
    """Отправляет таблицу кодов на сутки по Китайскому времени"""
    try:
        codes = generate_china_codes_for_day()
        now_china = get_china_time()
        
        table = (
            f"🇨🇳 <b>Коды по Китайскому времени (UTC+8)</b>\n"
            f"🔄 Обновлено: 📅 {now_china.strftime('%d.%m.%Y')} 🕒 {now_china.strftime('%H:%M:%S')} (Китай)\n\n"
            f"<pre>"
            f"┌──────────┬──────────┬─────────┐\n"
            f"│   Время  │  Час     │   Код   │\n"
            f"├──────────┼──────────┼─────────┤\n"
        )
        
        for item in codes:
            hour_display = f"{item['hour']:02d}:00"
            table += f"│ {item['time']:<8} │ {hour_display:<8} │ {item['code']:7} │\n"
        
        table += (
            f"└──────────┴──────────┴─────────┘\n"
            f"</pre>\n"
            f"⏰ Коды указаны для каждого часа (00:00 - 23:00)"
        )
        
        await message.answer(table, parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
        logger.error(f"Error in /china: {e}")

@dp.message(Command("reset_message"))
async def reset_message(message: Message):
    """Сбрасывает ID сообщения и создает новое"""
    global current_message_id
    current_message_id = None
    await get_or_create_message()
    await message.reply("✅ Сообщение сброшено и создано заново")

@dp.message(Command("config"))
async def show_config(message: Message):
    """Показывает текущие настройки бота (MarkdownV2)"""
    text = (
        f"⚙️ *Текущие настройки*\n\n"
        f"📢 Группа ID: `{config.GROUP_CHAT_ID}`\n"
        f"📌 Ветка ID: `{config.TARGET_THREAD_ID}`\n"
        f"📝 ID сообщения: `{current_message_id or 'не задано'}`\n"
        f"📌 Закреплено: {'да' if config.PIN_MESSAGE else 'нет'}\n"
        f"🌍 Часовой пояс: {escape_markdown(config.DISPLAY_TIMEZONE)}\n"
        f"🇨🇳 Китайский пояс: {escape_markdown(config.CHINA_TIMEZONE)}"
    )
    await message.answer(text, parse_mode="MarkdownV2")

@dp.message(Command("update"))
async def manual_update(message: Message):
    """Принудительное обновление таблицы"""
    try:
        await update_codes_message()
        await message.reply("✅ Таблица обновлена")
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")

@dp.message(Command("now"))
async def send_current_time(message: Message):
    """Показывает текущее время (MarkdownV2)"""
    utc_now = datetime.now(pytz.UTC)
    local_now = get_local_time()
    china_now = get_china_time()
    
    text = (
        f"🕐 *Текущее время*\n\n"
        f"UTC: {escape_markdown(utc_now.strftime('%d.%m.%Y %H:%M:%S'))}\n"
        f"Локальное: {escape_markdown(local_now.strftime('%d.%m.%Y %H:%M:%S'))} ({escape_markdown(config.DISPLAY_TIMEZONE)})\n"
        f"🇨🇳 Китай: {escape_markdown(china_now.strftime('%d.%m.%Y %H:%M:%S'))} (UTC+8)"
    )
    await message.answer(text, parse_mode="MarkdownV2")

@dp.message(Command("code_utc"))
async def code_for_utc(message: Message):
    """Генерирует код для указанного смещения UTC (HTML)"""
    try:
        args = message.text.split()
        if len(args) < 2:
            await message.answer("❌ Укажите смещение: /code_utc 3")
            return
        
        offset = int(args[1])
        code = generate_code_for_offset(offset)
        current_time = get_current_time_for_offset(offset)
        
        text = (
            f"<pre>"
            f"┌──────────────┬──────────┬─────────┐\n"
            f"│   UTC{offset:+3d}    │  {current_time}   │ {code:7} │\n"
            f"└──────────────┴──────────┴─────────┘\n"
            f"</pre>"
        )
        await message.answer(text, parse_mode="HTML")
    except ValueError:
        await message.answer("❌ Неверный формат. Используйте число")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
        logger.error(f"Error in /code_utc: {e}")

@dp.message(Command("timezones"))
async def list_timezones(message: Message):
    """Показывает все поддерживаемые часовые пояса (HTML)"""
    text = "🌍 <b>Поддерживаемые часовые пояса:</b>\n\n<pre>"
    text += "┌──────────┬────────┐\n"
    text += "│   Пояс   │ Смещ.  │\n"
    text += "├──────────┼────────┤\n"
    
    for tz in TIMEZONES:
        text += f"│ {tz['name']:8} │ {tz['offset']:+4d}   │\n"
    
    text += "└──────────┴────────┘\n</pre>"
    
    await message.answer(text, parse_mode="HTML")

@dp.message(Command("table", "codes"))
async def send_codes_table(message: Message):
    """Отправляет таблицу кодов для всех часовых поясов + полный день Китая"""
    try:
        data = generate_all_timezone_data()
        china_codes = generate_china_codes_for_day()
        now_local = get_local_time()
        response = format_codes_table_html(data, now_local, china_codes)
        await message.answer(response, parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
        logger.error(f"Error in /table: {e}")

# ========== АВТОМАТИЧЕСКОЕ ОБНОВЛЕНИЕ ==========
async def hourly_update_job():
    """Фоновая задача для автоматического обновления"""
    if not config.ENABLE_HOURLY_UPDATES:
        logger.info("⏸ Автоматическое обновление отключено")
        return
    
    await asyncio.sleep(5)
    
    try:
        await get_or_create_message()
    except Exception as e:
        logger.error(f"❌ Не удалось создать начальное сообщение: {e}")
    
    while True:
        try:
            now = datetime.now(pytz.UTC)
            next_run = (now + timedelta(hours=1)).replace(
                minute=config.SEND_AT_MINUTE,
                second=0,
                microsecond=0
            )
            sleep_seconds = (next_run - now).total_seconds()
            
            logger.info(f"⏳ Следующее обновление через {sleep_seconds/60:.1f} минут")
            await asyncio.sleep(sleep_seconds)
            
            await update_codes_message()
            
        except Exception as e:
            logger.error(f"❌ Ошибка в hourly_update_job: {e}")
            await asyncio.sleep(300)

# ========== ЗАПУСК БОТА ==========
async def main():
    """Главная функция запуска бота"""
    logger.info("🚀 Бот запускается...")
    logger.info(f"📢 Группа: {config.GROUP_CHAT_ID}, Ветка: {config.TARGET_THREAD_ID}")
    logger.info(f"🇨🇳 Китайское время: {config.CHINA_TIMEZONE}")
    
    asyncio.create_task(hourly_update_job())
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
