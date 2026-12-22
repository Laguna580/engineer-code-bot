"""
Формула кодов инженерного меню. Без Telegram и сети — только расчёт и таблицы.

Та же формула на сайте: labautosoft.ru, src/lib/engineerCodes.ts. Меняете здесь — меняйте и там.
"""
from datetime import datetime, timedelta, timezone

MIN_OFFSET = -11
MAX_OFFSET = 12
CHINA_OFFSET = 8


def code_for(moment: datetime) -> str:
    """#*[месяц+5][день][час в 12-часовом формате], без ведущих нулей."""
    return f"#*{moment.month + 5}{moment.day}{moment.hour % 12 or 12}"


def offset_name(offset: int) -> str:
    return f"UTC{'−' if offset < 0 else '+'}{abs(offset)}"


def local_time(now_utc: datetime, offset: int) -> datetime:
    return now_utc.astimezone(timezone(timedelta(hours=offset)))


def all_zones(now_utc: datetime) -> list[tuple[str, str, str]]:
    """(пояс, время, код) для всех поясов."""
    rows = []
    for offset in range(MIN_OFFSET, MAX_OFFSET + 1):
        moment = local_time(now_utc, offset)
        rows.append((offset_name(offset), moment.strftime("%H:%M"), code_for(moment)))
    return rows


def day_codes(now_utc: datetime, offset: int = CHINA_OFFSET) -> list[tuple[str, str]]:
    """(час, код) на все 24 часа текущих суток пояса."""
    today = local_time(now_utc, offset)
    moments = (today.replace(hour=h, minute=0, second=0, microsecond=0) for h in range(24))
    return [(m.strftime("%H:%M"), code_for(m)) for m in moments]


def render_table(headers: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    """Таблица псевдографикой: ширина колонок — по самому длинному значению."""
    widths = [max(len(row[i]) for row in [headers, *rows]) for i in range(len(headers))]

    def line(left: str, middle: str, right: str) -> str:
        return left + middle.join("─" * (w + 2) for w in widths) + right

    def cells(row: tuple[str, ...]) -> str:
        return "│" + "│".join(f" {value:<{w}} " for value, w in zip(row, widths)) + "│"

    return "\n".join(
        [line("┌", "┬", "┐"), cells(headers), line("├", "┼", "┤"), *map(cells, rows), line("└", "┴", "┘")]
    )
