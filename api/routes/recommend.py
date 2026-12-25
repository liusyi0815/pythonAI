# api/routes/recommend.py
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from api.schemas import (Festival, FestivalMenuResponse, NutritionInfo,
                          RecipeResult, RecommendRequest, RecommendResponse,
                          WeekDay, WeekDish, WeekRequest, WeekResponse)
from api.dependencies import get_predictor, get_user_repo, get_fridge_repo
from models.recommender.ingredients import (
    is_covered,
    main_ingredients,
    match_ratio,
    missing_ingredients,
    required_seasonings,
    usage_ratio,
)
from models.recommender.festivals import FESTIVALS, upcoming_festivals
from models.recommender.input_check import (
    GOAL_NAMES,
    conflict_message,
    empty_message,
    settings_text,
    unknown_message,
)
from models.recommender.planner import plan_week
from models.recommender.predictor import GOAL_FILTERS, MenuPredictor, recipe_allowed
from models.recommender.vocab import find_known
from data.repository import FridgeRepo, UserRepo

router = APIRouter(prefix="/recommend", tags=["recommend"])


def clean_nutrition(nutrition: dict) -> dict:
    cleaned = {}
    for key in ("calories", "protein_g", "carb_g", "fat_g", "gi_index"):
        value = nutrition.get(key)
        if isinstance(value, (int, float)) or value is None:
            cleaned[key] = value
        else:
            cleaned[key] = None
    if not cleaned["calories"]:       # 熱量 0 代表這道食譜沒有營養資料，不是真的 0 大卡
        cleaned = dict.fromkeys(cleaned)
    return cleaned


def to_result(recipe: dict, owned: list[str], uses_expiring: list[str] = [], note: str = "") -> RecipeResult:
    """食譜轉成回傳格式，附上食材符合度與買菜清單。"""
    required = recipe["required_ingredients"]
    return RecipeResult(
        **{k: v for k, v in recipe.items()
           if k in RecipeResult.model_fields and k != "nutrition"},
        nutrition=NutritionInfo(**clean_nutrition(recipe.get("nutrition", {}))),
        match_ratio=match_ratio(required, owned) if owned else 0.0,
        missing_ingredients=missing_ingredients(required, owned),
        seasonings=required_seasonings(required),
        uses_expiring=uses_expiring,
        note=note,
    )


def get_user(user_id: int, user_repo: UserRepo) -> tuple[dict, dict]:
    """使用者資料，以及畫面上顯示用的設定。"""
    user = user_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="找不到使用者")
    return user, {key: user[key] for key in ("diet", "goal", "allergies", "servings")}


def days_text(days: int) -> str:
    return "今天到期" if days == 0 else f"剩 {days} 天"

@router.post("/menu", response_model=RecommendResponse)
async def recommend_menu(
    body:      RecommendRequest,
    predictor: MenuPredictor = Depends(get_predictor),
    user_repo: UserRepo      = Depends(get_user_repo),
    fridge_repo: FridgeRepo  = Depends(get_fridge_repo),
):
    # 1. 取出使用者設定
    user, profile_used = get_user(body.user_id, user_repo)

    # 2. 檢查食材：都不認得時直接說明，不要硬推無關的菜
    owned = main_ingredients(body.ingredients)
    unknown = [i for i in owned if not find_known(i, predictor.ingredient_vocab)]
    messages = []
    if unknown:
        messages.append(unknown_message(
            unknown, len(unknown) == len(owned),
            predictor.ingredient_vocab, predictor.recipe_repo.ingredient_usage(),
        ))
    if len(unknown) == len(owned):        # 沒有輸入食材，或全部都不認得
        return RecommendResponse(
            recipes=[], profile_used=profile_used,
            message=messages[0] if unknown else empty_message(body.ingredients),
        )
    conflict = conflict_message(body.ingredients, user)
    if conflict:
        messages.append(conflict)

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

    # 4. 這次輸入的食材中，冰箱裡快過期的（名稱 → 剩幾天，get_expiring 已由急到緩排序）
    expiring = {}
    not_listed = []
    for item in fridge_repo.get_expiring(body.user_id):
        for name in main_ingredients([item["name"]]):
            if is_covered(name, owned):
                expiring.setdefault(name, item["days_left"])
            elif item["name"] not in not_listed:
                not_listed.append(item["name"])

    def expiring_used(recipe: dict) -> list[str]:
        used = main_ingredients(recipe["required_ingredients"] + recipe["optional_ingredients"])
        return [name for name in expiring if is_covered(name, used)]

    def expiring_score(recipe: dict) -> float:
        # 越快過期權重越高：今天到期 1，剩 1 天 1/2，剩 2 天 1/3…
        weights = {name: 1 / (days + 1) for name, days in expiring.items()}
        total = sum(weights.values())
        return sum(weights[name] for name in expiring_used(recipe)) / total if total else 0.0

    # 5. 依「食材符合度 + 用掉現有食材的比例 + 用掉快過期食材的比例」排序，
    #    同分時維持模型的順序
    def rank_score(recipe: dict) -> float:
        required = recipe["required_ingredients"]
        return (
            match_ratio(required, body.ingredients)
            + usage_ratio(body.ingredients, required + recipe["optional_ingredients"])
            + expiring_score(recipe)
        )

    recipes = sorted(recipes, key=rank_score, reverse=True)[:3]

    results = [
        to_result(recipe, body.ingredients,
                  [f"{name}（{days_text(expiring[name])}）" for name in expiring_used(recipe)])
        for recipe in recipes
    ]

    if not results:
        settings = settings_text(user)
        messages.append(
            f"食譜庫沒有同時符合「{settings}」設定和這些食材的菜，請加入其他食材或調整個人化設定。"
            if settings else "目前找不到適合的菜，請加入其他食材。"
        )
    if not_listed:
        messages.append(f"冰箱裡的「{'、'.join(not_listed)}」快過期了，但不在這次的食材清單裡。")

    return RecommendResponse(
        recipes=results,
        profile_used=profile_used,
        message=" ".join(messages),
    )


@router.post("/week", response_model=WeekResponse)
async def recommend_week(
    body:      WeekRequest,
    predictor: MenuPredictor = Depends(get_predictor),
    user_repo: UserRepo      = Depends(get_user_repo),
    fridge_repo: FridgeRepo  = Depends(get_fridge_repo),
):
    """從今天起七天的菜單。食材可以不填，有填就優先用掉。"""
    user, profile_used = get_user(body.user_id, user_repo)
    vocab = predictor.ingredient_vocab
    listed = main_ingredients(body.ingredients)
    owned = [name for name in listed if find_known(name, vocab)]
    unknown = [name for name in listed if name not in owned]

    # 冰箱裡有記到期日的食材，過期之後的那幾天就不能再用
    use_by: dict[str, int] = {}
    fridge = [i for i in fridge_repo.get_all(body.user_id) if i["days_left"] is None or i["days_left"] >= 0]
    for item in fridge:
        for name in main_ingredients([item["name"]]):
            if name in owned and item["days_left"] is not None:
                use_by[name] = max(use_by.get(name, 0), item["days_left"])
    for item in fridge:                   # 同一種食材還有一份沒設到期日的，就不限制
        if item["days_left"] is None:
            for name in main_ingredients([item["name"]]):
                use_by.pop(name, None)

    recipes = predictor.predict(body.ingredients, user, top_k=None)
    # 「增肌」看的是蛋白質，由主菜達成；配菜和湯不受這個目標限制
    side_user = {**user, "goal": "none"} if user["goal"] == "gain_muscle" else user
    sides = predictor.predict(body.ingredients, side_user, top_k=None)
    plan = plan_week(recipes, sides, owned, use_by, date.today(), body.dishes_per_day, set(body.avoid))

    messages = []
    if unknown:
        messages.append(unknown_message(unknown, len(unknown) == len(listed), vocab, predictor.recipe_repo.ingredient_usage()))
    if body.ingredients and not listed:
        messages.append(empty_message(body.ingredients))
    conflict = conflict_message(body.ingredients, user)
    if conflict:
        messages.append(conflict)
    settings = settings_text(user)
    dishes = [dish for day in plan for dish in day["dishes"]]
    if not dishes:
        messages.append(f"食譜庫沒有符合「{settings}」設定的菜，請調整個人化設定。")
        plan = []
    elif any(dish["repeated"] for dish in dishes):
        messages.append(f"符合「{settings}」設定的菜不夠排滿一週，部分菜色會重複。")

    return WeekResponse(
        days=[
            WeekDay(
                date=day["date"].isoformat(),
                festival=day["festival"],
                dishes=[
                    WeekDish(recipe=to_result(dish["recipe"], dish["owned"]), uses=dish["uses"])
                    for dish in day["dishes"]
                ],
            )
            for day in plan
        ],
        profile_used=profile_used,
        message=" ".join(messages),
    )


@router.get("/festivals", response_model=list[Festival])
async def list_festivals():
    """節日清單，離今天最近的在最前面。"""
    return upcoming_festivals(date.today())


@router.get("/festival/{user_id}", response_model=FestivalMenuResponse)
async def festival_menu(
    user_id: int,
    name:    str,
    predictor: MenuPredictor = Depends(get_predictor),
    user_repo: UserRepo      = Depends(get_user_repo),
    fridge_repo: FridgeRepo  = Depends(get_fridge_repo),
):
    """節慶菜單。飲食類型與過敏原一定要符合；健康目標不擋，只註明，符合的排前面。"""
    if name not in FESTIVALS:
        raise HTTPException(status_code=404, detail=f"沒有「{name}」這個節日")
    user, _ = get_user(user_id, user_repo)
    dishes = [r for r in predictor.recipe_repo.get_all() if name in r.get("festivals", [])]
    allowed = [r for r in dishes if recipe_allowed(r, user, check_goal=False)]

    goal_filter = GOAL_FILTERS.get(user["goal"], lambda recipe: True)
    order = ["主菜", "主食", "湯品", "配菜", "點心"]
    allowed.sort(key=lambda r: (not goal_filter(r), order.index(r["course"]) if r["course"] in order else 9))

    owned = [i["name"] for i in fridge_repo.get_all(user_id) if i["days_left"] is None or i["days_left"] >= 0]
    messages = []
    if len(allowed) < len(dishes):
        hidden = settings_text({**user, "goal": "none"})
        messages.append(f"依您的設定（{hidden}），有 {len(dishes) - len(allowed)} 道{name}料理沒有列出。")
    return FestivalMenuResponse(
        recipes=[
            to_result(r, owned, note="" if goal_filter(r) else f"這道菜不符合您的「{GOAL_NAMES[user['goal']]}」目標")
            for r in allowed
        ],
        message=" ".join(messages),
    )
