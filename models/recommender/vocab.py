import json
from pathlib import Path

from models.recommender.ingredients import PARENTS, main_ingredients

VOCAB_PATH = Path("data/ingredient_vocab.json")
RECIPE_PATH = Path("data/recipes.json")
MAX_INGREDIENTS = 20


def build_ingredient_vocab(recipe_path: Path = RECIPE_PATH) -> dict[str, int]:
    with open(recipe_path, encoding="utf-8-sig") as f:
        recipes = json.load(f)

    ingredients = set()
    for recipe in recipes:
        for key in ("required_ingredients", "optional_ingredients"):
            ingredients.update(main_ingredients(recipe.get(key, [])))
    # 統稱也要有編號，使用者只輸入「雞肉」時模型才認得
    ingredients.update(PARENTS[name] for name in list(ingredients) if name in PARENTS)

    vocab = {"<PAD>": 0}
    for idx, ingredient in enumerate(sorted(ingredients), start=1):
        vocab[ingredient] = idx
    return vocab


def save_ingredient_vocab(vocab: dict[str, int], path: Path = VOCAB_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(vocab, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_ingredient_vocab(path: Path = VOCAB_PATH) -> dict[str, int]:
    if not path.exists():
        vocab = build_ingredient_vocab()
        save_ingredient_vocab(vocab, path)
        return vocab

    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_known(name: str, vocab: dict[str, int]) -> str | None:
    """詞彙表裡對應的名稱；沒有細項時退回統稱（五花肉 → 豬肉），都沒有則回傳 None。"""
    if name in vocab:
        return name
    parent = PARENTS.get(name)
    return parent if parent in vocab else None


def tokenize_ingredients(
    ingredients: list[str],
    vocab: dict[str, int] | None = None,
    max_len: int = MAX_INGREDIENTS,  # 前面有宣告MAX_INGREDIENTS = 20
) -> list[int]:
    vocab = vocab or load_ingredient_vocab()
    # 調味料與不認得的食材直接略過，不佔位置
    known = [find_known(name, vocab) for name in main_ingredients(ingredients)]
    ids = [vocab[name] for name in dict.fromkeys(known) if name][:max_len]
    return ids + [0] * (max_len - len(ids))
