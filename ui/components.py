import re
from datetime import date
from fractions import Fraction

from models.recommender.ingredients import (
    has_scalable_amount,
    parse_ingredients,
    scale_amount,
    scale_ingredient,
    total_amount,
)

# 做法裡提到用量的寫法，例如「加入 2大匙醬油」
STEP_AMOUNT = re.compile(r"[\d½¼¾一二兩三四五半]\s*(?:克|g\b|毫升|cc|大匙|小匙|茶匙|湯匙|匙|顆|杯|碗)", re.I)


def format_nutrition(value, unit: str = "") -> str:
    if value is None:
        return "估算不足"
    return f"{value}{unit}" if isinstance(value, (int, float)) else str(value)


def shopping_list_markdown(recipe: dict, factor: Fraction | None = None) -> str:
    """買菜清單：缺少的主要食材與份量，並提醒確認調味料。有選人數（factor）時才換算。"""
    missing = recipe.get("missing_ingredients", [])
    if missing:
        amounts = [
            item["amount"] if factor is None else scale_amount(item["amount"], factor, whole=True)
            for item in missing
        ]
        lines = [
            f"- **{item['name']}**　{amount or '（食譜未標示份量）'}"
            for item, amount in zip(missing, amounts)
        ]
    else:
        lines = ["主要食材都有了，不用另外買！"]
    seasonings = recipe.get("seasonings", [])
    if seasonings:
        lines += ["", f"調味料請確認家裡有：{'、'.join(seasonings)}"]
    return "\n".join(lines)


def servings_text(recipe: dict, servings: int, shopping_only: bool) -> str:
    base = f"約 {recipe.get('servings_base', 1)} 人份"
    items = recipe.get("required_ingredients", []) + recipe.get("optional_ingredients", [])
    if not has_scalable_amount(items):
        return f"{base}（食譜未標示用量，無法換算）"
    if not servings:
        return f"{base}（食譜原量）"
    if shopping_only:
        return f"買菜清單 {servings} 人份，食譜用量{base}"
    return f"{servings} 人份（食譜原量{base}）"


def recipe_to_markdown(
    recipe: dict, idx: int, servings: int = 0, shopping_only: bool = False,
    show_match: bool = True,
) -> str:
    """
    Format one recommended recipe for Gradio Markdown.
    servings 為用餐人數，0 表示照食譜原量；shopping_only 只換算買菜清單。
    show_match 為 False 時不顯示符合度（使用者沒有提供現有食材）。
    """
    factor = Fraction(servings, recipe.get("servings_base") or 1) if servings else None
    recipe_factor = Fraction(1) if factor is None or shopping_only else factor
    ratio = recipe.get("match_ratio", 0)
    match_line = f"\n{'⭐' * round(ratio * 5)} 食材符合度：{ratio * 100:.0f}%" if show_match else ""
    note_line = f"\n\n⚠️ {recipe['note']}" if recipe.get("note") else ""
    n = recipe["nutrition"]

    required_lines = "\n".join(
        f"- {scale_ingredient(ing, recipe_factor)}" for ing in recipe.get("required_ingredients", [])
    )
    optional_lines = "\n".join(
        f"- {scale_ingredient(ing, recipe_factor)} (可選)" for ing in recipe.get("optional_ingredients", [])
    )
    step_lines = "\n".join(
        f"{i + 1}. {step}" for i, step in enumerate(recipe.get("steps", []))
    )
    tags = " ".join(f"`{tag}`" for tag in recipe.get("tags", []))
    steps_note = nutrition_note = ""
    if recipe_factor != 1:
        nutrition_note = "\n\n營養數值是食譜原本的估算，不隨人數換算。"
        if STEP_AMOUNT.search("".join(recipe.get("steps", []))):
            steps_note = "做法裡提到的用量是食譜原量，請以上方的食材用量為準。\n\n"
    expiring = recipe.get("uses_expiring", [])
    expiring_line = f"\n\n⏰ 會用掉快過期的：{'、'.join(expiring)}" if expiring else ""

    return f"""
## {recipe.get('emoji', '')} {recipe['name']}{match_line}{expiring_line}{note_line}

| 項目 | 數值 |
|------|------|
| 份量 | {servings_text(recipe, servings, shopping_only)} |
| 時間 | {recipe.get('time_min', '-')} 分鐘 |
| 熱量 | {format_nutrition(n.get('calories'), ' kcal')} |
| 蛋白質 | {format_nutrition(n.get('protein_g'), ' g')} |
| 碳水 | {format_nutrition(n.get('carb_g'), ' g')} |
| 脂肪 | {format_nutrition(n.get('fat_g'), ' g')} |
| 升糖指數(GI) | {n.get('gi_index') if n.get('gi_index') else '—'} |{nutrition_note}

**標籤：** {tags}

### 🛒 買菜清單
{shopping_list_markdown(recipe, factor)}

### 需要食材
{required_lines}
{optional_lines}

### 做法
{steps_note}{step_lines}
"""


# ── 週菜單、節慶菜單 ──
def short_date(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day.month}/{day.day}（{'一二三四五六日'[day.weekday()]}）"


def dish_title(recipe: dict) -> str:
    return f"{recipe.get('emoji', '')} {recipe['name'].strip()}".strip()


def table_cell(text: str) -> str:
    """菜名裡的「|」會被當成表格分隔線，換成全形。"""
    return text.replace("|", "｜")


def calories_text(recipes: list[dict]) -> str:
    values = [recipe["nutrition"].get("calories") for recipe in recipes]
    return f"{sum(values):.0f} kcal" if values and all(values) else "資料不足"


def week_to_markdown(result: dict) -> str:
    """一週菜單總表。"""
    lines = [f"> ⚠️ {result['message']}", ""] if result.get("message") else []
    lines += ["| 日期 | 菜色 | 熱量 | 會用掉的現有食材 |", "|------|------|------|------|"]
    for day in result["days"]:
        recipes = [dish["recipe"] for dish in day["dishes"]]
        uses = list(dict.fromkeys(name for dish in day["dishes"] for name in dish["uses"]))
        festival = f"<br>🏮 {day['festival']}" if day.get("festival") else ""
        lines.append(
            f"| {short_date(day['date'])}{festival} "
            f"| {'<br>'.join(table_cell(dish_title(r)) for r in recipes)} "
            f"| {calories_text(recipes)} | {'、'.join(uses) or '—'} |"
        )
    return "\n".join(lines) + "\n\n熱量是每人份的估算，包含當天列出的菜。"


def week_shopping_markdown(result: dict, servings: int) -> str:
    """整週的買菜清單：相同食材加總，並標出哪幾天要用。"""
    items: dict[str, dict] = {}
    seasonings: list[str] = []
    for day in result["days"]:
        for dish in day["dishes"]:
            recipe = dish["recipe"]
            factor = Fraction(servings, recipe.get("servings_base") or 1) if servings else Fraction(1)
            for missing in recipe["missing_ingredients"]:
                name = "、".join(parse_ingredients(missing["name"])) or missing["name"]
                item = items.setdefault(name, {"parts": [], "days": [], "unknown": False})
                item["parts"].append((missing["amount"], factor))
                item["unknown"] |= not missing["amount"]
                label = short_date(day["date"]).split("（")[0]
                if label not in item["days"]:
                    item["days"].append(label)
            seasonings += [s for s in recipe["seasonings"] if s not in seasonings]
    lines = ["### 🛒 本週買菜清單"]
    for name, item in items.items():
        amount = total_amount(item["parts"])
        if item["unknown"]:
            amount = f"{amount}，另有食譜未標示份量" if amount else "（食譜未標示份量）"
        lines.append(f"- **{name}**　{amount}　`{'、'.join(item['days'])}`")
    if not items:
        lines.append("主要食材都有了，不用另外買！")
    if seasonings:
        lines += ["", f"調味料請確認家裡有：{'、'.join(seasonings)}"]
    return "\n".join(lines + ["", "已經有的食材沒有列入，請確認份量夠不夠用一週。"])


def festival_label(festival: dict) -> str:
    if festival["days_left"] == 0:
        return f"{festival['name']}（就是現在）"
    return f"{festival['name']}（{short_date(festival['date']).split('（')[0]}，還有 {festival['days_left']} 天）"


def festival_to_markdown(result: dict) -> str:
    """節慶料理總表。"""
    lines = [f"> ⚠️ {result['message']}", ""] if result.get("message") else []
    if not result["recipes"]:
        return "\n".join(lines + ["目前沒有符合您飲食設定的料理。"])
    lines += ["| 料理 | 類別 | 時間 | 熱量 | 冰箱已有的食材 |", "|------|------|------|------|------|"]
    lines += [
        f"| {table_cell(dish_title(r))} | {r['course']} | {r['time_min']} 分鐘 "
        f"| {calories_text([r])} | {r['match_ratio'] * 100:.0f}% |"
        for r in result["recipes"]
    ]
    return "\n".join(lines)


def fridge_status(days_left: int | None) -> str:
    if days_left is None:
        return "未設定到期日"
    if days_left < 0:
        return f"⚠️ 已過期 {-days_left} 天"
    if days_left == 0:
        return "⏰ 今天到期"
    return f"⏰ 剩 {days_left} 天" if days_left <= 3 else f"剩 {days_left} 天"


def fridge_to_dataframe(items: list[dict]) -> list[list]:
    """Convert API fridge items into rows for a Gradio Dataframe."""
    return [
        [item["name"], item["quantity"], item["expires_on"] or "", fridge_status(item["days_left"])]
        for item in items
    ]


def history_to_dataframe(items: list[dict]) -> list[list]:
    """Convert API history items into rows for a Gradio Dataframe."""
    return [
        [item["recipe_name"], item["eaten_at"][:10]]
        for item in items
    ]
