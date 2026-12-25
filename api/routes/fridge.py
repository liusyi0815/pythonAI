# api/routes/fridge.py
from fastapi import APIRouter, Depends, HTTPException
from api.schemas import AddFridgeRequest, FridgeItem, FridgeResponse
from api.dependencies import get_fridge_repo
from data.repository import FridgeRepo
from models.recommender.ingredients import split_amount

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
):
    # 「雞蛋 6顆」→ 名稱「雞蛋」、份量「6顆」
    parsed = [split_amount(item) for item in body.items]
    parsed = [(name, amount) for name, amount in parsed if name]
    if not parsed:
        raise HTTPException(status_code=400, detail="請輸入食材名稱")
    for name, amount in parsed:
        fridge_repo.add(body.user_id, name, amount, body.expires_on)
    return await get_fridge(body.user_id, fridge_repo)

@router.delete("/{user_id}/{item_id}")
async def delete_item(
    user_id: int,
    item_id: int,
    fridge_repo: FridgeRepo = Depends(get_fridge_repo),
):
    if not fridge_repo.delete(user_id, item_id):
        raise HTTPException(status_code=404, detail="找不到要移除的食材")
    return {"status": "ok"}
