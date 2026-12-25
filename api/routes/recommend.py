# api/routes/recommend.py
from fastapi import APIRouter, Depends, HTTPException
from api.schemas import (RecommendRequest, RecommendResponse,
                          RecipeResult, NutritionInfo)
from api.dependencies import get_predictor, get_user_repo
from models.recommender.ingredients import (
    main_ingredients,
    match_ratio,
    missing_ingredients,
    required_seasonings,
    usage_ratio,
)
from models.recommender.predictor import MenuPredictor
from models.recommender.vocab import find_known
from data.repository import UserRepo

router = APIRouter(prefix="/recommend", tags=["recommend"])


def clean_nutrition(nutrition: dict) -> dict:
    cleaned = {}
    for key in ("calories", "protein_g", "carb_g", "fat_g", "gi_index"):
        value = nutrition.get(key)
        if isinstance(value, (int, float)) or value is None:
            cleaned[key] = value
        else:
            cleaned[key] = None
    return cleaned

@router.post("/menu", response_model=RecommendResponse)
async def recommend_menu(
    body:      RecommendRequest,
    predictor: MenuPredictor = Depends(get_predictor),
    user_repo: UserRepo      = Depends(get_user_repo),
):
    # 1. 取出使用者設定
    user = user_repo.get(body.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="找不到使用者")

    profile_used = {
        "diet":      user["diet"],
        "goal":      user["goal"],
        "allergies": user["allergies"],
        "servings":  user["servings"],
    }

    # 2. 檢查食材：都不認得時直接說明，不要硬推無關的菜
    owned = main_ingredients(body.ingredients)
    unknown = [i for i in owned if not find_known(i, predictor.ingredient_vocab)]
    unknown_text = "、".join(unknown)
    if not owned:
        return RecommendResponse(
            recipes=[], profile_used=profile_used,
            message="請至少輸入一種主要食材，只有調味料無法推薦。",
        )
    if len(unknown) == len(owned):
        return RecommendResponse(
            recipes=[], profile_used=profile_used,
            message=f"找不到「{unknown_text}」：食譜庫沒有用到這些食材，請換個名稱或加入其他食材。",
        )

    # 3. 推薦
    recipes = predictor.predict(
        owned_ingredients=body.ingredients,
        user_profile=user,
        top_k=None,   # 不先截斷，否則少見食材的菜會被切掉；最後依食材排序再取前三
    )

    # 完全用不到現有食材的菜不列入
    recipes = [
        r for r in recipes
        if usage_ratio(body.ingredients, r["required_ingredients"] + r["optional_ingredients"]) > 0
    ]

    # 4. 依「食材符合度 + 用掉現有食材的比例」排序，同分時維持模型的順序
    def rank_score(recipe: dict) -> float:
        required = recipe["required_ingredients"]
        return (
            match_ratio(required, body.ingredients)
            + usage_ratio(body.ingredients, required + recipe["optional_ingredients"])
        )

    recipes = sorted(recipes, key=rank_score, reverse=True)[:3]

    results = [
    RecipeResult(
        **{k: v for k, v in recipe.items()
           if k in RecipeResult.model_fields
           and k != "nutrition"},        # 加這行排除 nutrition
        nutrition=NutritionInfo(**clean_nutrition(recipe.get("nutrition", {}))),
        match_ratio=match_ratio(recipe["required_ingredients"], body.ingredients),
        missing_ingredients=missing_ingredients(recipe["required_ingredients"], body.ingredients),
        seasonings=required_seasonings(recipe["required_ingredients"]),
    )
    for recipe in recipes
    ]

    return RecommendResponse(
        recipes=results,
        profile_used=profile_used,
        message=f"不認得「{unknown_text}」，這次沒有列入推薦。" if unknown else "",
    )