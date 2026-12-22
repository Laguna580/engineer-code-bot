"""
Настройки бота. Значения по умолчанию — рабочая группа; любое можно переопределить в .env.
Токен (BOT_TOKEN) — только в .env, в репозиторий его не добавлять.
"""
import os

GROUP_CHAT_ID = int(os.getenv("GROUP_CHAT_ID", "-1002828047738"))
TARGET_THREAD_ID = int(os.getenv("TARGET_THREAD_ID", "1743"))

# Сообщение, которое бот обновляет. Если его удалили, бот создаст новое и запомнит его в STATE_FILE.
MESSAGE_ID_TO_EDIT = int(os.getenv("MESSAGE_ID_TO_EDIT", "1923")) or None
STATE_FILE = os.getenv("STATE_FILE", "data/message_id")

# Закреплять ли новое сообщение
PIN_MESSAGE = True

DISPLAY_TIMEZONE = "Europe/Moscow"

# Обновлять таблицу каждый час, в эту минуту
ENABLE_HOURLY_UPDATES = True
SEND_AT_MINUTE = 0
