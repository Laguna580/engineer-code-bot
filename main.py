"""Telegram-бот: коды инженерного меню. Раз в час обновляет таблицу в группе и отвечает на команды."""
import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

import config
from codes import (
    CHINA_OFFSET,
    MAX_OFFSET,
    MIN_OFFSET,
    all_zones,
    code_for,
    day_codes,
    local_time,
    offset_name,
    render_table,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("engineer-code-bot")

DISPLAY_TZ = ZoneInfo(config.DISPLAY_TIMEZONE)
STATE_FILE = Path(config.STATE_FILE)

dp = Dispatcher()


# ========== ТЕКСТЫ ==========
def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def china_table(now: datetime) -> str:
    return f"<pre>{render_table(('Время', 'Код'), day_codes(now))}</pre>"


def full_text(now: datetime) -> str:
    updated = now.astimezone(DISPLAY_TZ).strftime("📅 %d.%m.%Y 🕒 %H:%M:%S")
    zones = render_table(("Пояс", "Время", "Код"), all_zones(now))
    return (
        f"🔄 Обновлено: {updated} ({config.DISPLAY_TIMEZONE})\n\n"
        f"<b>🌍 Все часовые пояса (текущее время)</b>\n\n<pre>{zones}</pre>\n\n"
        f"<b>🇨🇳 Китай (UTC+8) — коды на весь день</b>\n\n{china_table(now)}\n\n"
        "🔄 Таблица обновляется каждый час"
    )


HELP = (
    "👋 Привет! Я бот для генерации кодов в инженерное меню.\n\n"
    "📌 <b>Доступные команды:</b>\n"
    "/table — таблица всех поясов + полный день Китая\n"
    "/china — коды по китайскому времени (UTC+8) на сутки\n"
    "/china_now — текущий код по китайскому времени\n"
    "/code_utc 3 — код для указанного смещения UTC\n"
    "/now — текущее время\n"
    "/timezones — список поддерживаемых поясов\n\n"
    "🔧 <b>Для администраторов группы:</b>\n"
    "/update — обновить таблицу в группе сейчас\n"
    "/reset_message — создать таблицу в группе заново\n"
    "/config — текущие настройки"
)


# ========== СООБЩЕНИЕ В ГРУППЕ ==========
class GroupMessage:
    """Одно сообщение с таблицей, которое бот правит. ID переживает перезапуск в STATE_FILE."""

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.message_id = config.MESSAGE_ID_TO_EDIT
        try:
            self.message_id = int(STATE_FILE.read_text())
        except (OSError, ValueError):
            pass

    async def create(self, bot: Bot) -> None:
        message = await bot.send_message(
            chat_id=config.GROUP_CHAT_ID,
            message_thread_id=config.TARGET_THREAD_ID,
            text=full_text(utc_now()),
        )
        self.message_id = message.message_id
        logger.info("Создано сообщение %s", self.message_id)
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(str(self.message_id))
        except OSError as error:
            logger.error("Не удалось запомнить ID сообщения: %s", error)
        if config.PIN_MESSAGE:
            try:
                await bot.pin_chat_message(
                    chat_id=config.GROUP_CHAT_ID, message_id=self.message_id, disable_notification=True
                )
            except Exception as error:
                logger.error("Не удалось закрепить сообщение: %s", error)

    async def recreate(self, bot: Bot) -> None:
        async with self.lock:
            await self.create(bot)

    async def update(self, bot: Bot) -> None:
        """Новое сообщение — только если старое удалено. При сбое сети ждём следующего раза."""
        async with self.lock:
            if not self.message_id:
                await self.create(bot)
                return
            try:
                await bot.edit_message_text(
                    chat_id=config.GROUP_CHAT_ID, message_id=self.message_id, text=full_text(utc_now())
                )
                logger.info("Сообщение %s обновлено", self.message_id)
            except TelegramBadRequest as error:
                reason = str(error).lower()
                if "not modified" in reason:
                    return
                if "message to edit not found" in reason or "message can't be edited" in reason:
                    logger.warning("Сообщение %s недоступно, создаю новое", self.message_id)
                    await self.create(bot)
                    return
                raise


async def hourly_updates(bot: Bot, group: GroupMessage) -> None:
    while True:
        try:
            await group.update(bot)
        except Exception as error:
            logger.error("Не удалось обновить таблицу: %s", error)
        now = utc_now()
        next_run = now.replace(minute=config.SEND_AT_MINUTE, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(hours=1)
        await asyncio.sleep((next_run - now).total_seconds())


# ========== КОМАНДЫ ДЛЯ ВСЕХ ==========
@dp.message(Command("start", "help"))
async def send_welcome(message: Message) -> None:
    await message.answer(HELP)


@dp.message(Command("table", "codes"))
async def send_table(message: Message) -> None:
    await message.answer(full_text(utc_now()))


@dp.message(Command("china"))
async def send_china(message: Message) -> None:
    now = utc_now()
    date = local_time(now, CHINA_OFFSET).strftime("%d.%m.%Y")
    await message.answer(f"🇨🇳 <b>Коды по китайскому времени (UTC+8), {date}</b>\n\n{china_table(now)}")


@dp.message(Command("china_now"))
async def send_china_now(message: Message) -> None:
    moment = local_time(utc_now(), CHINA_OFFSET)
    await message.answer(
        f"🇨🇳 <b>Китайское время (UTC+8)</b>\n\n📅 {moment:%d.%m.%Y}\n🕒 {moment:%H:%M}\n"
        f"🔑 <code>{code_for(moment)}</code>"
    )


@dp.message(Command("code_utc"))
async def send_code_utc(message: Message, command: CommandObject) -> None:
    try:
        offset = int((command.args or "").replace("−", "-"))
    except ValueError:
        await message.answer("❌ Укажите смещение числом: /code_utc 3")
        return
    if not MIN_OFFSET <= offset <= MAX_OFFSET:
        await message.answer(f"❌ Смещение — от {MIN_OFFSET} до +{MAX_OFFSET}")
        return
    moment = local_time(utc_now(), offset)
    await message.answer(f"{offset_name(offset)}, {moment:%H:%M}\n🔑 <code>{code_for(moment)}</code>")


@dp.message(Command("now"))
async def send_now(message: Message) -> None:
    now = utc_now()
    pattern = "%d.%m.%Y %H:%M:%S"
    await message.answer(
        "🕐 <b>Текущее время</b>\n\n"
        f"UTC: {now.strftime(pattern)}\n"
        f"{config.DISPLAY_TIMEZONE}: {now.astimezone(DISPLAY_TZ).strftime(pattern)}\n"
        f"🇨🇳 Китай (UTC+8): {local_time(now, CHINA_OFFSET).strftime(pattern)}"
    )


@dp.message(Command("timezones"))
async def send_timezones(message: Message) -> None:
    names = "\n".join(offset_name(offset) for offset in range(MIN_OFFSET, MAX_OFFSET + 1))
    await message.answer(f"🌍 <b>Поддерживаемые часовые пояса:</b>\n\n<pre>{names}</pre>")


# ========== КОМАНДЫ ДЛЯ АДМИНИСТРАТОРОВ ГРУППЫ ==========
async def is_group_admin(message: Message, bot: Bot) -> bool:
    # Анонимный администратор пишет от имени самой группы
    if message.sender_chat:
        return message.sender_chat.id == config.GROUP_CHAT_ID
    if not message.from_user:
        return False
    try:
        member = await bot.get_chat_member(config.GROUP_CHAT_ID, message.from_user.id)
    except TelegramBadRequest:
        return False
    return member.status in ("creator", "administrator")


@dp.message(Command("update", "reset_message", "config"))
async def admin_command(message: Message, command: CommandObject, bot: Bot, group: GroupMessage) -> None:
    if not await is_group_admin(message, bot):
        await message.reply("⛔ Команда доступна администраторам группы")
        return
    try:
        if command.command == "update":
            await group.update(bot)
            await message.reply("✅ Таблица обновлена")
        elif command.command == "reset_message":
            await group.recreate(bot)
            await message.reply("✅ Таблица создана заново")
        else:
            await message.reply(
                "⚙️ <b>Текущие настройки</b>\n\n"
                f"Группа: <code>{config.GROUP_CHAT_ID}</code>\n"
                f"Ветка: <code>{config.TARGET_THREAD_ID}</code>\n"
                f"Сообщение: <code>{group.message_id or 'не задано'}</code>\n"
                f"Часовой пояс: {config.DISPLAY_TIMEZONE}"
            )
    except Exception as error:
        logger.error("Ошибка команды /%s: %s", command.command, error)
        await message.reply(f"❌ Ошибка: {escape(str(error))}")


# ========== ЗАПУСК ==========
async def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        logger.error("BOT_TOKEN не задан: впишите его в .env")
        sys.exit(1)
    group = GroupMessage()
    async with Bot(token=token, default=DefaultBotProperties(parse_mode="HTML")) as bot:
        task = asyncio.create_task(hourly_updates(bot, group)) if config.ENABLE_HOURLY_UPDATES else None
        try:
            await dp.start_polling(bot, group=group)
        finally:
            if task:
                task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
