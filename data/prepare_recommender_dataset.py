import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from models.recommender.ingredients import PARENTS, main_ingredients
from models.recommender.profile_encoder import encode_profile
from models.recommender.vocab import (
    build_ingredient_vocab,
    save_ingredient_vocab,
    tokenize_ingredients,
)

RECIPE_PATH = Path("data/recipes.json")
OUTPUT_PATH = Path("data/recommender_train.json")

DIET_OPTIONS = ["omnivore", "vegan", "vegetarian", "ovo", "lacto"]
GOAL_OPTIONS = ["none", "lose_fat", "gain_muscle", "blood_sugar", "low_sodium"]
ALLERGY_OPTIONS = ["", "peanut", "seafood", "gluten", "dairy", "nuts", "egg"]


def generate_samples(n_samples: int = 75000) -> list[dict]:
    with open(RECIPE_PATH, encoding="utf-8-sig") as f:
        recipes = json.load(f)

    vocab = build_ingredient_vocab(RECIPE_PATH)
    save_ingredient_vocab(vocab)

    recipe_ids = [recipe["id"] for recipe in recipes]
    all_ingredients = list(vocab.keys())[1:]
    samples = []

    for _ in range(n_samples):
        target_recipe = random.choice(recipes)
        target_idx = recipe_ids.index(target_recipe["id"])

        required = main_ingredients(target_recipe.get("required_ingredients", []))
        n_extra = random.randint(0, 3)
        extra_candidates = [item for item in all_ingredients if item not in required]
        extra = random.sample(extra_candidates, min(n_extra, len(extra_candidates)))

        # 使用者通常只有部分食材：隨機保留四成到全部，至少一樣
        keep = random.uniform(0.4, 1.0)
        owned = [item for item in required if random.random() < keep]
        owned = owned or [random.choice(required)]
        # 有時只會輸入統稱，例如用「雞肉」代替「雞胸肉」
        owned = [
            PARENTS[item] if item in PARENTS and random.random() < 0.2 else item
            for item in owned
        ] + extra
        random.shuffle(owned)

        user_profile = {
            "diet": random.choice(target_recipe.get("diet") or DIET_OPTIONS),
            "goal": random.choice(GOAL_OPTIONS),
            "allergies": random.choice(ALLERGY_OPTIONS),
        }

        allergy_set = {item for item in user_profile["allergies"].split(",") if item}
        if allergy_set & set(target_recipe.get("allergens", [])):
            continue

        samples.append({
            "ingredient_ids": tokenize_ingredients(owned, vocab),
            "profile_vec": encode_profile(user_profile),
            "label": target_idx,
        })

    return samples


if __name__ == "__main__":
    print("Generating recommender training data...")
    samples = generate_samples(75000)
    OUTPUT_PATH.write_text(
        json.dumps(samples, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Generated {len(samples)} samples -> {OUTPUT_PATH}")