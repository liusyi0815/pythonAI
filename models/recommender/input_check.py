# models/recommender/input_check.py
"""輸入錯誤提示：錯字建議、忘了加頓號，以及和個人化設定衝突的食材。"""
from collections import Counter
from difflib import SequenceMatcher

from models.recommender.ingredients import ALIASES, SEASONINGS, main_ingredients, parse_ingredients
from models.recommender.predictor import (
    DAIRY_KEYWORDS,
    DIET_FORBIDDEN,
    EGG_KEYWORDS,
    SEAFOOD_KEYWORDS,
    parse_allergies,
)
from models.recommender.vocab import find_known

DIET_NAMES = {"vegan": "全素", "vegetarian": "蛋奶素", "ovo": "蛋素", "lacto": "奶素"}
GOAL_NAMES = {"lose_fat": "減脂", "gain_muscle": "增肌", "blood_sugar": "控血糖", "low_sodium": "低鈉"}
ALLERGY_NAMES = {
    "seafood": "海鮮過敏", "peanut": "花生過敏", "gluten": "麩質過敏",
    "dairy": "乳製品過敏", "nuts": "堅果過敏", "egg": "蛋過敏",
}
ALLERGY_KEYWORDS = {
    "seafood": SEAFOOD_KEYWORDS,
    "peanut": {"花生"},
    "gluten": {"麵條", "麵粉", "麵包", "陽春麵", "烏龍麵", "義大利麵", "吐司", "饅頭",
               "包子", "水餃皮", "潤餅皮", "塔皮", "燕麥", "餅乾"},
    "dairy": DAIRY_KEYWORDS,
    "nuts": {"腰果", "核桃", "杏仁", "芝麻", "胡麻"},
    "egg": EGG_KEYWORDS,
}
# 食譜庫沒有細分的種類，建議改用統稱：秋刀魚 → 魚肉
GENERIC_ENDINGS = {"魚": "魚肉", "菇": "菇類", "菜": "青菜"}


def _known_names(vocab: dict[str, int]) -> dict[str, str]:
    """使用者可能輸入的名稱 → 詞彙表裡的標準名稱（含同義詞）。"""
    names = {name: name for name in vocab if name != "<PAD>"}
    for name, aliases in ALIASES.items():
        if find_known(name, vocab):
            names.update({alias: name for alias in aliases})
    return names


def split_joined(text: str, vocab: dict[str, int]) -> list[str]:
    """找出連在一起的食材名稱：「番茄雞蛋」→ ['番茄', '雞蛋']，由長到短比對。"""
    names = _known_names(vocab)
    found, i = [], 0
    while i < len(text):
        for size in range(min(6, len(text) - i), 1, -1):
            part = text[i:i + size]
            if part in names:
                found.append(part)
                i += size
                break
        else:
            i += 1
    return found


def similar_names(text: str, vocab: dict[str, int], usage: Counter) -> list[str]:
    """名稱相近的食材，最多三個；相近程度一樣時，食譜較常用到的排前面。"""
    scored = {}
    for name, standard in _known_names(vocab).items():
        if len(name) < 2 or abs(len(name) - len(text)) > 1:
            continue
        # 至少有一個字在相同位置；兩個字的只看第一個字，否則「薯條」會變成「麵條」
        if not any(a == b for a, b in zip(name[:1] if len(text) == 2 else name, text)):
            continue
        ratio = SequenceMatcher(None, text, name).ratio()
        if ratio >= 0.5:
            scored[standard] = max(scored.get(standard, 0), ratio)
    ranked = sorted(scored, key=lambda name: (-scored[name], -usage[name], name))
    return ranked[:3]


def suggestion(text: str, vocab: dict[str, int], usage: Counter) -> str:
    """不認得的食材該怎麼改；沒有把握時回傳空字串。"""
    parts = split_joined(text, vocab)
    if len(parts) > 1:
        return f"「{text}」請用頓號分開：{'、'.join(parts)}。"
    if parts:
        return f"「{text}」可以改成「{parts[0]}」。"
    names = similar_names(text, vocab, usage)
    if not names and len(text) > 1 and text[-1] in GENERIC_ENDINGS:
        names = [GENERIC_ENDINGS[text[-1]]]
    return f"「{text}」是不是{'或'.join(f'「{name}」' for name in names)}？" if names else ""


def unknown_message(unknown: list[str], all_unknown: bool, vocab: dict[str, int], usage: Counter) -> str:
    listed = "、".join(unknown)
    hints = " ".join(filter(None, (suggestion(name, vocab, usage) for name in unknown)))
    if not all_unknown:
        return f"不認得「{listed}」，這次沒有列入推薦。{hints}"
    if hints:
        return f"找不到「{listed}」。{hints}"
    return f"找不到「{listed}」：食譜庫沒有用到這些食材，請換個名稱或加入其他食材。"


def empty_message(items: list[str]) -> str:
    """清單裡沒有主要食材時的說明。"""
    seasonings = [name for item in items for name in parse_ingredients(item) if name in SEASONINGS]
    if seasonings:
        return f"「{'、'.join(seasonings)}」是調味料，請至少再輸入一種主要食材。"
    return "看不懂輸入的內容，請輸入食材名稱並用頓號分開，例如：番茄、雞蛋。"


def settings_text(user: dict) -> str:
    """目前會影響推薦的設定：「全素、增肌、蛋過敏」。"""
    names = [DIET_NAMES.get(user.get("diet")), GOAL_NAMES.get(user.get("goal"))]
    names += [ALLERGY_NAMES.get(a) for a in sorted(parse_allergies(user.get("allergies")))]
    return "、".join(filter(None, names))


def conflict_message(items: list[str], user: dict) -> str:
    """輸入的食材和飲食類型、過敏原衝突時提醒，避免使用者以為是系統漏掉。"""
    reasons, blocked = [], []

    def check(reason: str, keywords: set[str]) -> None:
        hit = [
            name for name in main_ingredients(items)
            if not name.startswith("素") and any(keyword in name for keyword in keywords)
        ]
        if hit:
            reasons.append(reason)
            blocked.extend(name for name in hit if name not in blocked)

    diet = user.get("diet")
    if diet in DIET_NAMES:
        check(DIET_NAMES[diet], DIET_FORBIDDEN[diet])
    for allergy in sorted(parse_allergies(user.get("allergies"))):
        if allergy in ALLERGY_KEYWORDS:
            check(ALLERGY_NAMES[allergy], ALLERGY_KEYWORDS[allergy])
    if not blocked:
        return ""
    return f"依您的設定（{'、'.join(reasons)}），用到「{'、'.join(blocked)}」的菜不會出現。"
