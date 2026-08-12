import logging
import re
from datetime import datetime, timedelta
import gspread
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Message

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "8680637200:AAEr4DjhlqrIuLhrvIcn1oeLgIMFVJx4MYA"
SHEET_ID = "15eGpTgEP2lomgsObBQSj58uDuSVsFtzUUjp77mvZPRo"
SHEET_NAME = "Лист1"

# ВСЕ фамилии из таблицы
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
    """
    Приводит значение ячейки/искомой даты к единому виду:
    - убирает пробелы
    - убирает ведущий ноль у дня (01 → 1)
    - убирает точку в конце сокращения месяца
    - приводит к нижнему регистру
    """
    if not value:
        return ""
    value = str(value).strip().lower().replace(" ", "")
    # убираем ведущий ноль: 01.авг → 1.авг
    value = re.sub(r"^0(\d)", r"\1", value)
    # убираем точку в самом конце (если есть)
    value = re.sub(r"\.$", "", value)
    return value


def get_today_shift(day_offset: int = 0, data: list | None = None) -> str:
    """
    Читает Google Таблицу и ищет сотрудников со сменой 22.
    day_offset: 0 — сегодня, -1 — вчера, +1 — завтра.
    data: можно передать готовые данные (для тестов), иначе читает из Google.
    """
    if data is None:
        try:
            gc = gspread.service_account(filename="credentials.json")
            sheet = gc.open_by_key(SHEET_ID).worksheet(SHEET_NAME)
            data = sheet.get_all_values()
        except Exception as e:
            return f"❌ Ошибка подключения к таблице: {e}"

    today = datetime.now() + timedelta(days=day_offset)
    month_num = today.month
    day = today.day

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
        return f"⚠️ Не нашел раздел '{current_month_name}' в таблице."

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
        return (
            f"⚠️ Не нашел колонку с датой '{day}.{short}' "
            f"в разделе '{current_month_name}'."
        )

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

    # Формируем ответ
    if day_offset == 0:
        day_label = "сегодня"
    elif day_offset == -1:
        day_label = "вчера"
    elif day_offset == 1:
        day_label = "завтра"
    else:
        day_label = today.strftime("%d.%m.%Y")

    if not employees_on_duty:
        return f"📅 На {day_label} ({today.strftime('%d.%m.%Y')}) в смене (22 часа) никого нет."

    result = f"📅 **Смена на {day_label} ({today.strftime('%d.%m.%Y')}):**\n\n"
    result += "\n".join(f"✅ {name}" for name in employees_on_duty)
    return result


@dp.message(Command("start", "help"))
async def cmd_start(message: Message):
    help_text = (
        "👋 Привет! Я бот для проверки графика смен 1-й линии.\n\n"
        "Доступные команды:\n"
        "/today — узнать, кто сегодня в смене (22 часа)\n"
        "/yesterday — кто был в смене вчера\n"
        "/tomorrow — кто будет в смене завтра\n"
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


async def main():
    print("✅ Бот успешно запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())