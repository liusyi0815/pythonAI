# api/routes/fridge.py
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from api.schemas import AddFridgeRequest, FridgeItem, FridgeResponse
from api.dependencies import get_fridge_repo, get_predictor
from data.repository import FridgeRepo
from models.recommender.ingredients import main_ingredients, split_amount
from models.recommender.input_check import suggestion
from models.recommender.predictor import MenuPredictor
from models.recommender.vocab import find_known

router = APIRouter(prefix="/fridge", tags=["fridge"])

@router.get("/{user_id}", response_model=FridgeResponse)
async def get_fridge(
    user_id: int,
    fridge_repo: FridgeRepo = Depends(get_fridge_repo),
):
    return FridgeResponse(items=[FridgeItem(**i) for i in fridge_repo.get_all(user_id)])

@router.post("/add", response_model=FridgeResponse)
async def add_items(
    body: AddFridgeRequest,
    fridge_repo: FridgeRepo = Depends(get_fridge_repo),
    predictor: MenuPredictor = Depends(get_predictor),
):
    # 「雞蛋 6顆」→ 名稱「雞蛋」、份量「6顆」
    parsed = [split_amount(item) for item in body.items]
    parsed = [(name, amount) for name, amount in parsed if name]
    if not parsed:
        raise HTTPException(status_code=400, detail="請輸入食材名稱")
    for name, amount in parsed:
        fridge_repo.add(body.user_id, name, amount, body.expires_on)

    # 照樣加入，但提醒可能打錯的地方
    messages = []
    if body.expires_on and body.expires_on < date.today():
        messages.append(f"到期日 {body.expires_on} 已經過了，請確認日期有沒有選錯。")
    vocab = predictor.ingredient_vocab
    unknown = [n for n in main_ingredients([name for name, _ in parsed]) if not find_known(n, vocab)]
    if unknown:
        usage = predictor.recipe_repo.ingredient_usage()
        hints = " ".join(filter(None, (suggestion(name, vocab, usage) for name in unknown)))
        messages.append(f"食譜庫沒有用到「{'、'.join(unknown)}」，推薦時不會用到。{hints}")
    response = await get_fridge(body.user_id, fridge_repo)
    response.message = " ".join(messages)
    return response

@router.delete("/{user_id}/{item_id}")
async def delete_item(
    user_id: int,
    item_id: int,
    fridge_repo: FridgeRepo = Depends(get_fridge_repo),
):
    if not fridge_repo.delete(user_id, item_id):
        raise HTTPException(status_code=404, detail="找不到要移除的食材")
    return {"status": "ok"}
