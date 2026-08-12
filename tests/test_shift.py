import pytest
from datetime import datetime
from unittest.mock import patch
from bot import get_today_shift, normalize_date


# ======================
# Тестовые данные таблицы
# ======================
SAMPLE_DATA = [
    # ===== ИЮЛЬ =====
    ["Июль"],
    ["", "1.июл.", "2.июл.", "3.июл.", "15.июл.", "31.июл."],
    ["Колонистов", "22", "", "22", "", "22"],
    ["Илялетдинов", "", "22", "", "22", ""],
    ["Зейналли", "", "", "", "", ""],
    ["Матвеев", "22", "22", "", "", ""],
    ["Крупнов", "", "", "22", "", ""],
    ["Карасев", "", "", "", "22", ""],
    ["Артамонов", "", "", "", "", "22"],

    # ===== АВГУСТ =====
    ["Август"],
    ["", "01.авг.", "2.авг", "3.авг.", "12.авг.", "31.авг."],  # разные форматы специально
    ["Колонистов", "22", "", "", "22", ""],
    ["Илялетдинов", "", "22", "", "", "22"],
    ["Зейналли", "", "", "22", "", ""],
    ["Матвеев", "", "", "", "", ""],
    ["Крупнов", "22", "", "", "", ""],
    ["Карасев", "", "22", "", "22", ""],
    ["Артамонов", "", "", "", "", "22"],

    # ===== СЕНТЯБРЬ =====
    # ===== СЕНТЯБРЬ =====
    ["Сентябрь"],
    ["", "1.сен.", "2.сент", "3.сен.", "15.сентября"],
    ["Колонистов", "", "22", "", ""],
    ["Илялетдинов", "22", "", "", "22"],
    ["Зейналли", "", "", "", ""],
    ["Матвеев", "", "", "", ""],
    ["Крупнов", "", "", "", ""],
    ["Карасев", "", "", "", ""],
    ["Артамонов", "", "", "", ""],
]


# ======================
# Тесты нормализации
# ======================
@pytest.mark.parametrize("raw, expected", [
    ("1.авг.", "1.авг"),
    ("01.авг.", "1.авг"),
    ("1.авг", "1.авг"),
    (" 01.авг. ", "1.авг"),
    ("1.мая", "1.мая"),
    ("01.мая.", "1.мая"),
    ("15.июл.", "15.июл"),
])
def test_normalize_date(raw, expected):
    assert normalize_date(raw) == expected


# ======================
# Основные тесты поиска смен
# ======================
@pytest.mark.parametrize("year, month, day, expected_names", [
    # Июль
    (2026, 7, 1,  ["Колонистов", "Матвеев"]),
    (2026, 7, 2,  ["Илялетдинов", "Матвеев"]),
    (2026, 7, 3,  ["Колонистов", "Крупнов"]),
    (2026, 7, 15, ["Илялетдинов", "Карасев"]),
    (2026, 7, 31, ["Колонистов", "Артамонов"]),

    # Август (разные форматы дат)
    (2026, 8, 1,  ["Колонистов", "Крупнов"]),          # 01.авг.
    (2026, 8, 2,  ["Илялетдинов", "Карасев"]),         # 2.авг (без точки)
    (2026, 8, 3,  ["Зейналли"]),
    (2026, 8, 12, ["Колонистов", "Карасев"]),
    (2026, 8, 31, ["Илялетдинов", "Артамонов"]),

    # Сентябрь (разные написания месяца)
    (2026, 9, 1,  ["Илялетдинов"]),
    (2026, 9, 2,  ["Колонистов"]),
    (2026, 9, 15, ["Илялетдинов"]),
])
def test_get_shift_for_date(year, month, day, expected_names):
    """Проверяем поиск смены на конкретную дату"""
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(year, month, day)
        # чтобы timedelta тоже работал нормально
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_today_shift(day_offset=0, data=SAMPLE_DATA)

    for name in expected_names:
        assert name in result, f"Ожидали увидеть {name} в результате:\n{result}"

    # Проверяем, что лишних людей нет
    for emp in ["Колонистов", "Илялетдинов", "Зейналли", "Матвеев",
                "Крупнов", "Карасев", "Артамонов"]:
        if emp not in expected_names:
            assert emp not in result


def test_no_one_on_shift():
    """Когда дата есть, но никого нет в смене"""
    with patch("bot.datetime") as mock_datetime:
        # 3 сентября теперь есть в данных, и смена пустая
        mock_datetime.now.return_value = datetime(2026, 9, 3)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_today_shift(day_offset=0, data=SAMPLE_DATA)

    assert "никого нет" in result


def test_month_not_found():
    """Когда месяц отсутствует в таблице"""
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 12, 1)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_today_shift(day_offset=0, data=SAMPLE_DATA)

    assert "Не нашел раздел" in result


def test_day_offset_yesterday_tomorrow():
    """Проверяем day_offset = -1 и +1"""
    with patch("bot.datetime") as mock_datetime:
        # "сегодня" = 2 августа → вчера = 1 августа, завтра = 3 августа
        mock_datetime.now.return_value = datetime(2026, 8, 2)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result_yesterday = get_today_shift(day_offset=-1, data=SAMPLE_DATA)
        result_tomorrow = get_today_shift(day_offset=1, data=SAMPLE_DATA)

    assert "Колонистов" in result_yesterday
    assert "Крупнов" in result_yesterday
    assert "Зейналли" in result_tomorrow