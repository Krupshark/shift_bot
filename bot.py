import logging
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

def get_today_shift(day_offset=0):
    """Читает Google Таблицу и ищет сотрудников со сменой 22 в указанный день.
    day_offset: 0 — сегодня, -1 — вчера, +1 — завтра и т.д."""
    try:
        gc = gspread.service_account(filename='credentials.json')
        sheet = gc.open_by_key(SHEET_ID).worksheet(SHEET_NAME)
        data = sheet.get_all_values()
    except Exception as e:
        return f"❌ Ошибка подключения к таблице: {e}"

    today = datetime.now() + timedelta(days=day_offset)
    month_num = today.month
    day = today.day
    
    # Русские полные названия месяцев (для поиска раздела)
    months_ru_full = {
        1: 'Январь', 2: 'Февраль', 3: 'Март', 4: 'Апрель', 5: 'Май', 6: 'Июнь',
        7: 'Июль', 8: 'Август', 9: 'Сентябрь', 10: 'Октябрь', 11: 'Ноябрь', 12: 'Декабрь'
    }
    
    # Русские сокращения месяцев с точкой (КАК В GOOGLE ТАБЛИЦЕ: "19.июн.")
    months_ru_short = {
        1: 'янв.', 2: 'фев.', 3: 'мар.', 4: 'апр.', 5: 'май.', 6: 'июн.',
        7: 'июл.', 8: 'авг.', 9: 'сен.', 10: 'окт.', 11: 'ноя.', 12: 'дек.'
    }
    
    current_month_name = months_ru_full.get(month_num, '')
    month_str_short = months_ru_short.get(month_num, '')
    target_date = f"{day}.{month_str_short}"  # "19.июн."
    
    # Шаг 1: Ищем строку с названием текущего месяца
    month_row_idx = -1
    for i, row in enumerate(data):
        if row and row[0].strip() == current_month_name:
            month_row_idx = i
            break
    
    if month_row_idx == -1:
        return f"⚠️ Не нашел раздел '{current_month_name}' в таблице."
    
    # Шаг 2: Ищем дату в строках с заголовками (2-4 строки после названия месяца)
    date_col_idx = -1
    for row_idx in range(month_row_idx + 1, min(month_row_idx + 4, len(data))):
        for col_idx, cell_value in enumerate(data[row_idx]):
            if str(cell_value).strip() == target_date:
                date_col_idx = col_idx
                break
        if date_col_idx != -1:
            break
    
    if date_col_idx == -1:
        return f"⚠️ Не нашел колонку с датой '{target_date}' в разделе '{current_month_name}'."

    # Шаг 3: Ищем сотрудников со сменой 22 ТОЛЬКО в текущем месяце
    employees_on_duty = []
    
    # Ищем сотрудников СРАЗУ после строки с названием месяца
    for row_idx in range(month_row_idx + 1, len(data)):
        row = data[row_idx]
        if len(row) > 0 and len(row) > date_col_idx:
            name = str(row[0]).strip()
            shift_value = str(row[date_col_idx]).strip()
            
            # Проверяем, что это сотрудник и у него смена 22
            if name and any(emp in name for emp in KNOWN_EMPLOYEES) and shift_value == "22":
                employees_on_duty.append(name)
        
        # Если дошли до следующего месяца — останавливаемся
        if row and row[0].strip() in list(months_ru_full.values()):
            break

    if not employees_on_duty:
        return f"📅 На {today.strftime('%d.%m.%Y')} в смене (22 часа) никого нет."
    
    # Формируем подпись в зависимости от day_offset
    if day_offset == 0:
        day_label = "сегодня"
    elif day_offset == -1:
        day_label = "вчера"
    elif day_offset == 1:
        day_label = "завтра"
    else:
        day_label = today.strftime('%d.%m.%Y')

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