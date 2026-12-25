# api/routes/recommend.py
from fastapi import APIRouter, Depends, HTTPException
from api.schemas import (RecommendRequest, RecommendResponse,
                          RecipeResult, NutritionInfo)
from api.dependencies import get_predictor, get_user_repo
from models.recommender.ingredients import match_ratio, usage_ratio
from models.recommender.predictor import MenuPredictor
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

    # 2. 推薦
    recipes = predictor.predict(
        owned_ingredients=body.ingredients,
        user_profile=user,
        top_k=50,
    )

    if not recipes:
        return RecommendResponse(
            recipes=[],
            profile_used={
                "diet":      user["diet"],
                "goal":      user["goal"],
                "allergies": user["allergies"],
                "servings":  user["servings"],
            },
        )


    # 3. 依「食材符合度 + 用掉現有食材的比例」排序，同分時維持模型的順序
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
    )
    for recipe in recipes
    ]

    return RecommendResponse(
        recipes=results,
        profile_used={
            "diet":      user["diet"],
            "goal":      user["goal"],
            "allergies": user["allergies"],
            "servings":  user["servings"],
        },
    )