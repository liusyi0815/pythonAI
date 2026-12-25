# models/recommender/planner.py
"""
週菜單：依序替每一天挑菜。先用掉快過期和現有的食材，
同時避免重複，並讓前幾天買的食材後面也用得到，減少剩食。
"""
from collections import Counter
from datetime import date, timedelta

from models.recommender.festivals import festival_on
from models.recommender.ingredients import PARENTS, is_covered, main_ingredients

DAYS = 7
MAIN_COURSES = {"主食", "主菜"}
SIDE_COURSES = {"配菜", "湯品"}

# 主要蛋白質來源，用來避免連兩天吃一樣的；肉和海鮮優先於蛋、豆
_PROTEINS = [
    ("雞", {"雞肉", "火雞絞肉", "雞骨"}), ("豬", {"豬肉", "香腸", "培根", "貢丸"}), ("牛", {"牛肉"}),
    ("海鮮", {"魚肉", "鮪魚", "鯖魚", "蝦", "章魚", "蛤蜊", "魚豆腐"}),
    ("豆", {"豆腐", "豆干", "豆皮", "天貝", "毛豆", "鷹嘴豆", "紅扁豆"}), ("蛋", {"雞蛋", "皮蛋", "鹹蛋"}),
]


def _protein(names: list[str]) -> str | None:
    groups = {PARENTS.get(name, name) for name in names} | set(names)
    return next((label for label, members in _PROTEINS if groups & members), None)


def _dish_key(recipe: dict) -> str:
    """食譜庫有同名的菜，用名稱判斷是不是同一道。"""
    return "".join(recipe["name"].split())


def plan_week(
    recipes: list[dict],
    side_recipes: list[dict],
    owned: list[str],
    use_by: dict[str, int],
    start: date,
    dishes_per_day: int = 2,
    avoid: set[str] = frozenset(),
) -> list[dict]:
    """
    recipes、side_recipes：已依設定過濾、依模型分數排序的食譜。
    owned：現有食材的標準名稱；use_by：食材 → 還能放幾天，沒列到的視為一週內都能用。
    avoid：想換掉的食譜 id（換一批時使用），沒有別的選擇才會再出現。
    """
    mains = [r for r in recipes if r.get("course") in MAIN_COURSES]
    if len({_dish_key(r) for r in mains}) < DAYS:          # 限制較多時，早餐類也拿來當正餐
        mains += [r for r in recipes if r.get("course") == "早餐"]
    sides = [r for r in side_recipes
             if r.get("course") in SIDE_COURSES or (r.get("course") == "點心" and r.get("festivals"))]

    unused, bought = set(owned), []
    last_day: dict[str, int] = {}
    times_used: Counter = Counter()        # 現有食材已經排進幾道菜
    protein_days: Counter = Counter()
    yesterday: set[str] = set()
    plan = []

    for offset in range(DAYS):
        day = start + timedelta(offset)
        festival = festival_on(day)
        fresh = [name for name in owned if use_by.get(name, DAYS) >= offset]
        dishes: list[dict] = []
        today: set[str] = set()

        def score(ranked: tuple[int, dict]) -> float:
            rank, recipe = ranked
            needed = main_ingredients(recipe["required_ingredients"])
            used = [n for n in unused if n in fresh and is_covered(n, needed)]
            to_buy = [n for n in needed if not is_covered(n, fresh)]
            # 符合度；同一種食材用過越多次，份量可能越不夠，也容易吃膩，所以逐次打折
            value = sum(
                max((1 / (1 + times_used[have]) for have in fresh if is_covered(n, [have])), default=0)
                for n in needed
            ) / max(len(needed), 1)
            value += 1.5 * len(used) / len(owned) if owned else 0.0
            value += sum(1 / (use_by[n] - offset + 1) for n in used if n in use_by)      # 越急越優先
            value += 0.3 * sum(is_covered(n, bought) for n in to_buy) / max(len(to_buy), 1)
            value -= 0.05 * sum(not is_covered(n, bought) for n in to_buy)              # 少買幾樣
            if festival and festival in recipe.get("festivals", []):
                value += 3
            protein = _protein(needed)
            if protein:
                value -= 0.5 * (protein in yesterday | today) + 0.15 * protein_days[protein]
            key = _dish_key(recipe)
            if key in last_day:                                   # 真的不夠才重複，而且隔越久越好
                value -= 5 - 0.1 * (offset - last_day[key])
            if recipe["id"] in avoid:
                value -= 4
            return value - 0.001 * rank

        for pool in (mains, sides)[:dishes_per_day]:
            choices = [
                (rank, r) for rank, r in enumerate(pool)
                if (r.get("course") != "點心" or festival in r.get("festivals", []))
                and all(_dish_key(r) != _dish_key(d["recipe"]) for d in dishes)
            ]
            if not choices:
                continue
            recipe = max(choices, key=score)[1]
            needed = main_ingredients(recipe["required_ingredients"])
            key = _dish_key(recipe)
            dishes.append({
                "recipe": recipe,
                "owned": fresh,
                "uses": [n for n in fresh if is_covered(n, needed)],
                "repeated": key in last_day,
            })
            last_day[key] = offset
            unused -= {n for n in fresh if is_covered(n, needed)}
            times_used.update(n for n in fresh if is_covered(n, needed))
            bought += [n for n in needed if not is_covered(n, fresh) and n not in bought]
            protein = _protein(needed)
            if protein:
                protein_days[protein] += 1
                today.add(protein)

        yesterday = today
        plan.append({"date": day, "festival": festival, "dishes": dishes})
    return plan
