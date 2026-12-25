# models/recommender/predictor.py
from pathlib import Path
import re

import torch

from data.repository import RecipeRepo
from models.recommender.model import MenuRecommender
from models.recommender.profile_encoder import encode_profile
from models.recommender.vocab import (
    MAX_INGREDIENTS,
    load_ingredient_vocab,
    tokenize_ingredients,
)

SAVE_PATH = Path("models/recommender.pt")

# ============================================================
# 飲食類型禁止的食材
# ============================================================
MEAT_KEYWORDS = {
    "豬肉", "豬肉片", "豬絞肉", "梅花肉", "五花肉", "豬肋排", "排骨", "豬油",
    "牛肉", "牛肉片", "牛絞肉", "牛排",
    "雞肉", "雞胸肉", "雞腿肉", "雞翅", "雞絞肉", "烏骨雞", "去骨雞腿排",
    "火雞絞肉", "鴨肉", "羊肉", "蒜頭","韭菜", "蔥", "洋蔥","蒜苗",
    "培根", "香腸", "貢丸", "肉片", "肉絲", "絞肉",
}

SEAFOOD_KEYWORDS = {
    "魚", "魚肉", "鮪魚", "鮪魚罐頭", "鯖魚", "鯖魚罐頭", "鮭魚", "鯛魚",
    "蝦", "蝦子", "蝦米", "章魚", "章魚乾", "花枝", "透抽", "干貝",
    "魚豆腐", "蟳味棒", "蛤蜊",
}

EGG_KEYWORDS = {
    "雞蛋", "蛋", "蛋黃", "蛋白", "雞蛋液",
    "皮蛋", "鹹蛋", "溫泉蛋", "滷蛋", "茶葉蛋",
}

DAIRY_KEYWORDS = {
    "牛奶", "鮮奶", "起司", "起士", "奶油", "鮮奶油",
    "優格", "希臘式優格", "乳酪絲",
}

DIET_FORBIDDEN = {
    "omnivore":   set(),
    "vegetarian": MEAT_KEYWORDS | SEAFOOD_KEYWORDS,
    "ovo":        MEAT_KEYWORDS | SEAFOOD_KEYWORDS | DAIRY_KEYWORDS,
    "lacto":      MEAT_KEYWORDS | SEAFOOD_KEYWORDS | EGG_KEYWORDS,
    "vegan":      MEAT_KEYWORDS | SEAFOOD_KEYWORDS | EGG_KEYWORDS | DAIRY_KEYWORDS,
}
# 健康目標過濾規則
GOAL_FILTERS = {
    "lose_fat":     lambda r: (r.get("nutrition", {}).get("calories") or 999) < 400,
    "gain_muscle":  lambda r: (r.get("nutrition", {}).get("protein_g") or 0) > 20,
    "blood_sugar":  lambda r: (r.get("nutrition", {}).get("gi_index") or 100) < 55,
    "low_sodium":   lambda r: "低鈉" in (r.get("tags") or []),
}


def parse_allergies(raw) -> set[str]:
    """過敏設定可能是清單，也可能是「egg,nuts」這樣的文字。"""
    items = raw if isinstance(raw, list) else str(raw or "").replace("、", ",").split(",")
    return {item.strip() for item in items if item.strip()}


def violates_diet(recipe: dict, forbidden: set[str]) -> bool:
    """檢查食譜的食材是否包含飲食禁止的食材"""
    for text in recipe.get("required_ingredients", []) + recipe.get("optional_ingredients", []):
        cleaned = re.sub(r"\[.*?\]", "", text).strip()
        cleaned = re.sub(r"\s*\d+.*$", "", cleaned).strip()
        if cleaned.startswith("素"):          # 素絞肉、素小蝦是素料，不是葷食
            continue
        if any(keyword in cleaned for keyword in forbidden):
            return True
    return False


def recipe_allowed(recipe: dict, user_profile: dict, check_goal: bool = True) -> bool:
    """符合飲食類型、過敏原與健康目標的食譜才能推薦。"""
    diet = user_profile.get("diet", "omnivore")
    if diet not in recipe["diet"] or violates_diet(recipe, DIET_FORBIDDEN.get(diet, set())):
        return False
    if parse_allergies(user_profile.get("allergies")) & set(recipe.get("allergens", [])):
        return False
    goal_filter = GOAL_FILTERS.get(user_profile.get("goal", "none"))
    return not (check_goal and goal_filter) or goal_filter(recipe)


class MenuPredictor:
    def __init__(self):
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.ingredient_vocab = load_ingredient_vocab()

        checkpoint = torch.load(SAVE_PATH, map_location=device)
        vocab_size = checkpoint["ingredient_emb.weight"].shape[0]
        num_recipes = checkpoint["head.3.weight"].shape[0]

        self.model = MenuRecommender(
            vocab_size=vocab_size,
            num_recipes=num_recipes,
        ).to(device)
        self.model.load_state_dict(checkpoint)
        self.model.eval()

        self.device = device
        self.recipe_repo = RecipeRepo()
        self.vocab_size = vocab_size

    def predict(self, owned_ingredients, user_profile, top_k=3):
        # 不過濾使用者輸入的食材，直接送進模型
        ids = tokenize_ingredients(
            owned_ingredients,
            vocab=self.ingredient_vocab,
            max_len=MAX_INGREDIENTS,
        )

        # ⭐ 安全檢查：避免 token ID 超過 vocab_size 範圍
        ids = [i if i < self.vocab_size else 0 for i in ids]

        ing_tensor = torch.tensor([ids], dtype=torch.long).to(self.device)

        profile = encode_profile(user_profile)
        prof_tensor = torch.tensor([profile], dtype=torch.float).to(self.device)

        with torch.no_grad():
            logits = self.model(ing_tensor, prof_tensor)
            scores = torch.softmax(logits, dim=1)[0]

        all_recipes = self.recipe_repo.get_all()

        candidates = [
            (scores[i].item(), recipe)
            for i, recipe in enumerate(all_recipes[:len(scores)])
            if recipe_allowed(recipe, user_profile)
        ]
        candidates.sort(reverse=True, key=lambda x: x[0])
        return [recipe for _, recipe in candidates[:top_k]]