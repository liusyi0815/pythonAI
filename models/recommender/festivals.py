# models/recommender/festivals.py
"""節日日期：節慶菜單和週菜單用來判斷今天、這週有沒有節日。"""
from datetime import date, timedelta

# 農曆節日對應的國曆日期（由 Windows 內建農曆算出）。2036 年以後需要再補。
LUNAR_DATES = {
    2026: {"春節": (2, 17), "元宵節": (3, 3), "端午節": (6, 19), "中秋節": (9, 25)},
    2027: {"春節": (2, 6), "元宵節": (2, 20), "端午節": (6, 9), "中秋節": (9, 15)},
    2028: {"春節": (1, 26), "元宵節": (2, 9), "端午節": (5, 28), "中秋節": (10, 3)},
    2029: {"春節": (2, 13), "元宵節": (2, 27), "端午節": (6, 16), "中秋節": (9, 22)},
    2030: {"春節": (2, 3), "元宵節": (2, 17), "端午節": (6, 5), "中秋節": (9, 12)},
    2031: {"春節": (1, 23), "元宵節": (2, 6), "端午節": (6, 24), "中秋節": (10, 1)},
    2032: {"春節": (2, 11), "元宵節": (2, 25), "端午節": (6, 12), "中秋節": (9, 19)},
    2033: {"春節": (1, 31), "元宵節": (2, 14), "端午節": (6, 1), "中秋節": (9, 8)},
    2034: {"春節": (2, 19), "元宵節": (3, 5), "端午節": (6, 20), "中秋節": (9, 27)},
    2035: {"春節": (2, 8), "元宵節": (2, 22), "端午節": (6, 10), "中秋節": (9, 16)},
    2036: {"春節": (1, 28), "元宵節": (2, 11), "端午節": (5, 30), "中秋節": (10, 4)},
}
FESTIVALS = ["春節", "元宵節", "清明節", "端午節", "中秋節", "冬至", "聖誕節"]
# 節日前後也算在內的天數：春節從除夕到初四，聖誕節從平安夜開始
_BEFORE = {"春節": 1, "聖誕節": 1}
_AFTER = {"春節": 3}


def _solar_term(year: int, constant: float) -> int:
    """清明、冬至是節氣，用 21 世紀的近似公式算日期。"""
    y = year % 100
    return int(y * 0.2422 + constant) - y // 4


def festival_date(name: str, year: int) -> date | None:
    if name == "清明節":
        return date(year, 4, _solar_term(year, 4.81))
    if name == "冬至":
        return date(year, 12, _solar_term(year, 21.94))
    if name == "聖誕節":
        return date(year, 12, 25)
    month_day = LUNAR_DATES.get(year, {}).get(name)
    return date(year, *month_day) if month_day else None


def festival_on(day: date) -> str | None:
    """這一天是什麼節日；不是節日則回傳 None。"""
    for name in FESTIVALS:
        main = festival_date(name, day.year)
        if main and (main - timedelta(_BEFORE.get(name, 0))
                     <= day <= main + timedelta(_AFTER.get(name, 0))):
            return name
    return None


def upcoming_festivals(today: date) -> list[dict]:
    """每個節日下一次的日期，由近到遠。days_left 為 0 代表正在過節。"""
    result = []
    for name in FESTIVALS:
        for year in (today.year, today.year + 1):
            main = festival_date(name, year)
            if main and main + timedelta(_AFTER.get(name, 0)) >= today:
                now = festival_on(today) == name
                result.append({
                    "name": name,
                    "date": main.isoformat(),
                    "days_left": 0 if now else (main - today).days,
                })
                break
    return sorted(result, key=lambda item: (item["days_left"], item["date"]))
