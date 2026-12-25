def format_nutrition(value, unit: str = "") -> str:
    if value is None:
        return "估算不足"
    return f"{value}{unit}" if isinstance(value, (int, float)) else str(value)


def shopping_list_markdown(recipe: dict) -> str:
    """買菜清單：缺少的主要食材與份量，並提醒確認調味料。"""
    missing = recipe.get("missing_ingredients", [])
    if missing:
        lines = [
            f"- **{item['name']}**　{item['amount'] or '（食譜未標示份量）'}"
            for item in missing
        ]
    else:
        lines = ["主要食材都有了，不用另外買！"]
    seasonings = recipe.get("seasonings", [])
    if seasonings:
        lines += ["", f"調味料請確認家裡有：{'、'.join(seasonings)}"]
    return "\n".join(lines)


def recipe_to_markdown(recipe: dict, idx: int) -> str:
    """Format one recommended recipe for Gradio Markdown."""
    stars = "⭐" * round(recipe.get("match_ratio", 0) * 5)
    n = recipe["nutrition"]

    required_lines = "\n".join(
        f"- {ing}" for ing in recipe.get("required_ingredients", [])
    )
    optional_lines = "\n".join(
        f"- {ing} (可選)" for ing in recipe.get("optional_ingredients", [])
    )
    step_lines = "\n".join(
        f"{i + 1}. {step}" for i, step in enumerate(recipe.get("steps", []))
    )
    tags = " ".join(f"`{tag}`" for tag in recipe.get("tags", []))
    expiring = recipe.get("uses_expiring", [])
    expiring_line = f"\n\n⏰ 會用掉快過期的：{'、'.join(expiring)}" if expiring else ""

    return f"""
## {recipe.get('emoji', '')} {recipe['name']}
{stars} 食材符合度：{recipe.get('match_ratio', 0) * 100:.0f}%{expiring_line}

| 項目 | 數值 |
|------|------|
| 時間 | {recipe.get('time_min', '-')} 分鐘 |
| 熱量 | {format_nutrition(n.get('calories'), ' kcal')} |
| 蛋白質 | {format_nutrition(n.get('protein_g'), ' g')} |
| 碳水 | {format_nutrition(n.get('carb_g'), ' g')} |
| 脂肪 | {format_nutrition(n.get('fat_g'), ' g')} |
| 升糖指數(GI) | {n.get('gi_index') if n.get('gi_index') else '—'} |

**標籤：** {tags}

### 🛒 買菜清單
{shopping_list_markdown(recipe)}

### 需要食材
{required_lines}
{optional_lines}

### 做法
{step_lines}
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
