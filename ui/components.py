import re
from fractions import Fraction

from models.recommender.ingredients import has_scalable_amount, scale_amount, scale_ingredient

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
    recipe: dict, idx: int, servings: int = 0, shopping_only: bool = False
) -> str:
    """
    Format one recommended recipe for Gradio Markdown.
    servings 為用餐人數，0 表示照食譜原量；shopping_only 只換算買菜清單。
    """
    factor = Fraction(servings, recipe.get("servings_base") or 1) if servings else None
    recipe_factor = Fraction(1) if factor is None or shopping_only else factor
    stars = "⭐" * round(recipe.get("match_ratio", 0) * 5)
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
## {recipe.get('emoji', '')} {recipe['name']}
{stars} 食材符合度：{recipe.get('match_ratio', 0) * 100:.0f}%{expiring_line}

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
