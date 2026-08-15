import logging
import re
from datetime import datetime, timedelta
import gspread
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message, BotCommand

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "8680637200:AAEr4DjhlqrIuLhrvIcn1oeLgIMFVJx4MYA"
SHEET_ID = "15eGpTgEP2lomgsObBQSj58uDuSVsFtzUUjp77mvZPRo"
SHEET_NAME = "Лист1"

KNOWN_EMPLOYEES = [
    "Колонистов",
    "Илялетдинов",
    "Зейналли",
    "Матвеев",
    "Крупнов",
    "Карасев",
    "Артамонов"
]
# =============================================

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def normalize_date(value: str) -> str:
    """Приводит дату к единому виду."""
    if not value:
        return ""
    value = str(value).strip().lower().replace(" ", "")
    value = re.sub(r"^0(\d)", r"\1", value)
    value = re.sub(r"\.$", "", value)
    return value


def _load_sheet_data():
    """Загружает данные из Google Sheets."""
    try:
        gc = gspread.service_account(filename="credentials.json")
        sheet = gc.open_by_key(SHEET_ID).worksheet(SHEET_NAME)
        return sheet.get_all_values()
    except Exception as e:
        return None, f"❌ Ошибка подключения к таблице: {e}"


def _find_employees_for_date(target_date: datetime, data: list) -> list[str]:
    """Ищет сотрудников со сменой 22 на конкретную дату."""
    month_num = target_date.month
    day = target_date.day

    months_ru_full = {
        1: "Январь", 2: "Февраль", 3: "Март", 4: "Апрель",
        5: "Май", 6: "Июнь", 7: "Июль", 8: "Август",
        9: "Сентябрь", 10: "Октябрь", 11: "Ноябрь", 12: "Декабрь"
    }

    months_ru_short = {
        1: "янв", 2: "фев", 3: "мар", 4: "апр",
        5: "май", 6: "июн", 7: "июл", 8: "авг",
        9: "сен", 10: "окт", 11: "ноя", 12: "дек"
    }

    month_variants = {
        1: ["янв", "января"],
        2: ["фев", "февраля"],
        3: ["мар", "марта"],
        4: ["апр", "апреля"],
        5: ["май", "мая"],
        6: ["июн", "июня"],
        7: ["июл", "июля"],
        8: ["авг", "августа"],
        9: ["сен", "сентября", "сент"],
        10: ["окт", "октября"],
        11: ["ноя", "ноября"],
        12: ["дек", "декабря"],
    }

    current_month_name = months_ru_full.get(month_num, "")
    short = months_ru_short.get(month_num, "")
    target_norm = normalize_date(f"{day}.{short}")

    # 1. Ищем раздел месяца
    month_row_idx = -1
    for i, row in enumerate(data):
        if row and row[0].strip() == current_month_name:
            month_row_idx = i
            break

    if month_row_idx == -1:
        return []

    # 2. Ищем колонку с датой
    date_col_idx = -1
    search_end = min(month_row_idx + 7, len(data))

    for row_idx in range(month_row_idx + 1, search_end):
        for col_idx, cell_value in enumerate(data[row_idx]):
            cell_norm = normalize_date(cell_value)

            if cell_norm == target_norm:
                date_col_idx = col_idx
                break

            for variant in month_variants.get(month_num, []):
                if cell_norm == normalize_date(f"{day}.{variant}"):
                    date_col_idx = col_idx
                    break

            if date_col_idx != -1:
                break
        if date_col_idx != -1:
            break

    if date_col_idx == -1:
        return []

    # 3. Ищем сотрудников со сменой 22
    employees_on_duty = []

    for row_idx in range(month_row_idx + 1, len(data)):
        row = data[row_idx]

        if row and row[0].strip() in months_ru_full.values():
            break

        if len(row) > date_col_idx:
            name = str(row[0]).strip()
            shift_value = str(row[date_col_idx]).strip()

            if name and any(emp in name for emp in KNOWN_EMPLOYEES) and shift_value == "22":
                employees_on_duty.append(name)

    return employees_on_duty


def get_today_shift(day_offset: int = 0, data: list | None = None) -> str:
    """Смена на один день (сегодня / вчера / завтра)."""
    if data is None:
        result = _load_sheet_data()
        if isinstance(result, tuple):
            return result[1]
        data = result

    target_date = datetime.now() + timedelta(days=day_offset)
    employees = _find_employees_for_date(target_date, data)

    if day_offset == 0:
        day_label = "сегодня"
    elif day_offset == -1:
        day_label = "вчера"
    elif day_offset == 1:
        day_label = "завтра"
    else:
        day_label = target_date.strftime("%d.%m.%Y")

    if not employees:
        return f"📅 На {day_label} ({target_date.strftime('%d.%m.%Y')}) в смене (22 часа) никого нет."

    result = f"📅 **Смена на {day_label} ({target_date.strftime('%d.%m.%Y')}):**\n\n"
    result += "\n".join(f"✅ {name}" for name in employees)
    return result


def get_week_shifts(data: list | None = None) -> str:
    """Возвращает смены с понедельника по воскресенье текущей недели."""
    if data is None:
        result = _load_sheet_data()
        if isinstance(result, tuple):
            return result[1]
        data = result

    today = datetime.now()
    monday = today - timedelta(days=today.weekday())

    weekdays_ru = {
        0: "Понедельник",
        1: "Вторник",
        2: "Среда",
        3: "Четверг",
        4: "Пятница",
        5: "Суббота",
        6: "Воскресенье",
    }

    lines = []
    lines.append(
        f"📅 **Смены на неделю** "
        f"({monday.strftime('%d.%m')} – {(monday + timedelta(days=6)).strftime('%d.%m.%Y')}):\n"
    )

    for i in range(7):
        day = monday + timedelta(days=i)
        employees = _find_employees_for_date(day, data)

        day_name = weekdays_ru[i]
        date_str = day.strftime("%d.%m")

        if employees:
            names = ", ".join(employees)
            lines.append(f"**{day_name} ({date_str}):** {names}")
        else:
            lines.append(f"**{day_name} ({date_str}):** —")

    return "\n".join(lines)


async def set_commands():
    """Регистрирует команды в меню Telegram."""
    commands = [
        BotCommand(command="today", description="Кто сегодня в смене"),
        BotCommand(command="yesterday", description="Кто был в смене вчера"),
        BotCommand(command="tomorrow", description="Кто будет в смене завтра"),
        BotCommand(command="week", description="Смены на текущую неделю"),
        BotCommand(command="help", description="Справка"),
    ]
    await bot.set_my_commands(commands)


@dp.message(Command("start", "help"))
async def cmd_start(message: Message):
    help_text = (
        "👋 Привет! Я бот для проверки графика смен 1-й линии.\n\n"
        "Доступные команды:\n"
        "/today — кто сегодня в смене (22 часа)\n"
        "/yesterday — кто был в смене вчера\n"
        "/tomorrow — кто будет в смене завтра\n"
        "/week — смены на всю текущую неделю (пн–вс)\n"
        "/help — показать это сообщение"
    )
    await message.answer(help_text)


@dp.message(Command("today"))
async def cmd_today(message: Message):
    await message.answer("⏳ Проверяю актуальный график...")
    result_text = get_today_shift(day_offset=0)
    await message.answer(result_text, parse_mode="Markdown")


@dp.message(Command("yesterday"))
async def cmd_yesterday(message: Message):
    await message.answer("⏳ Проверяю график за вчера...")
    result_text = get_today_shift(day_offset=-1)
    await message.answer(result_text, parse_mode="Markdown")


@dp.message(Command("tomorrow"))
async def cmd_tomorrow(message: Message):
    await message.answer("⏳ Проверяю график на завтра...")
    result_text = get_today_shift(day_offset=1)
    await message.answer(result_text, parse_mode="Markdown")


@dp.message(Command("week"))
async def cmd_week(message: Message):
    await message.answer("⏳ Собираю смены на неделю...")
    result_text = get_week_shifts()
    await message.answer(result_text, parse_mode="Markdown")


async def main():
    await set_commands()
    print("✅ Бот успешно запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())