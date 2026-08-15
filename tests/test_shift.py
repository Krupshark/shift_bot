import pytest
from datetime import datetime, timedelta
from unittest.mock import patch
from bot import (
    get_today_shift,
    get_week_shifts,
    normalize_date,
    _find_employees_for_date,
)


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
    ["", "01.авг.", "2.авг", "3.авг.", "10.авг.", "11.авг.", "12.авг.", "13.авг.", "14.авг.", "15.авг.", "16.авг.", "31.авг."],
    ["Колонистов", "22", "", "", "22", "", "22", "", "", "", "", ""],
    ["Илялетдинов", "", "22", "", "", "22", "", "22", "", "", "", "22"],
    ["Зейналли", "", "", "22", "", "", "", "", "22", "", "", ""],
    ["Матвеев", "", "", "", "", "", "", "", "", "22", "", ""],
    ["Крупнов", "22", "", "", "", "", "", "", "", "", "22", ""],
    ["Карасев", "", "22", "", "22", "", "22", "", "", "", "", ""],
    ["Артамонов", "", "", "", "", "", "", "", "", "", "", "22"],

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
# Тесты смены на один день
# ======================
@pytest.mark.parametrize("year, month, day, expected_names", [
    # Июль
    (2026, 7, 1,  ["Колонистов", "Матвеев"]),
    (2026, 7, 2,  ["Илялетдинов", "Матвеев"]),
    (2026, 7, 3,  ["Колонистов", "Крупнов"]),
    (2026, 7, 15, ["Илялетдинов", "Карасев"]),
    (2026, 7, 31, ["Колонистов", "Артамонов"]),

    # Август
    (2026, 8, 1,  ["Колонистов", "Крупнов"]),
    (2026, 8, 2,  ["Илялетдинов", "Карасев"]),
    (2026, 8, 3,  ["Зейналли"]),
    (2026, 8, 12, ["Колонистов", "Карасев"]),
    (2026, 8, 31, ["Илялетдинов", "Артамонов"]),

    # Сентябрь
    (2026, 9, 1,  ["Илялетдинов"]),
    (2026, 9, 2,  ["Колонистов"]),
    (2026, 9, 3,  []),          # никого нет
    (2026, 9, 15, ["Илялетдинов"]),
])
def test_get_shift_for_date(year, month, day, expected_names):
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(year, month, day)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_today_shift(day_offset=0, data=SAMPLE_DATA)

    if expected_names:
        for name in expected_names:
            assert name in result
    else:
        assert "никого нет" in result


def test_no_one_on_shift():
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 9, 3)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_today_shift(day_offset=0, data=SAMPLE_DATA)

    assert "никого нет" in result


def test_month_not_found():
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 12, 1)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_today_shift(day_offset=0, data=SAMPLE_DATA)

    assert "Не нашел раздел" in result or "никого нет" in result


def test_day_offset_yesterday_tomorrow():
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 8, 2)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result_yesterday = get_today_shift(day_offset=-1, data=SAMPLE_DATA)
        result_tomorrow = get_today_shift(day_offset=1, data=SAMPLE_DATA)

    assert "Колонистов" in result_yesterday
    assert "Крупнов" in result_yesterday
    assert "Зейналли" in result_tomorrow


# ======================
# Тесты недели (/week)
# ======================
def test_week_shifts_structure():
    """Проверяем, что неделя формируется корректно (пн–вс)"""
    # Зафиксируем "сегодня" = пятница 14 августа 2026
    # Тогда неделя: 10.08 (пн) – 16.08 (вс)
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 8, 14)  # пятница
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_week_shifts(data=SAMPLE_DATA)

    assert "Смены на неделю" in result
    assert "Понедельник" in result
    assert "Воскресенье" in result
    assert "10.08" in result
    assert "16.08" in result


def test_week_shifts_content():
    """Проверяем содержимое смен на неделе 10–16 августа 2026"""
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 8, 14)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_week_shifts(data=SAMPLE_DATA)

    # 10.08 — Колонистов, Карасев
    assert "Колонистов" in result
    assert "Карасев" in result

    # 11.08 — Илялетдинов
    assert "Илялетдинов" in result

    # 12.08 — Колонистов, Карасев
    # 13.08 — Илялетдинов
    # 14.08 — Зейналли
    assert "Зейналли" in result

    # 15.08 — Матвеев
    assert "Матвеев" in result

    # 16.08 — Крупнов
    assert "Крупнов" in result


def test_week_contains_all_days():
    """В выводе должны быть все 7 дней недели"""
    with patch("bot.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(2026, 8, 12)
        mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

        result = get_week_shifts(data=SAMPLE_DATA)

    for day_name in ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]:
        assert day_name in result