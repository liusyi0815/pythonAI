from datetime import date
from typing import Optional

from pydantic import BaseModel


class IngredientItem(BaseModel):
    name: str
    confidence: float
    bbox: list[int]


class RecognizeResponse(BaseModel):
    ingredients: list[IngredientItem]
    raw_image_size: list[int]


class RecommendRequest(BaseModel):
    user_id: int
    ingredients: list[str]


class NutritionInfo(BaseModel):
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carb_g: Optional[float] = None
    fat_g: Optional[float] = None
    gi_index: Optional[int] = None


class ShoppingItem(BaseModel):
    name: str
    amount: str = ""


class RecipeResult(BaseModel):
    id: str
    name: str
    emoji: str = "🍽️"
    time_min: int
    tags: list[str]
    nutrition: NutritionInfo
    required_ingredients: list[str]
    optional_ingredients: list[str]
    steps: list[str]
    servings_base: int = 1
    match_ratio: float
    missing_ingredients: list[ShoppingItem] = []
    seasonings: list[str] = []
    uses_expiring: list[str] = []


class RecommendResponse(BaseModel):
    recipes: list[RecipeResult]
    profile_used: dict
    message: str = ""


class ProfileUpdateRequest(BaseModel):
    diet: str = "omnivore"
    goal: str = "none"
    allergies: list[str] = []
    servings: int = 1


class ProfileResponse(BaseModel):
    user_id: int
    diet: str
    goal: str
    allergies: list[str]
    servings: int


class AddFridgeRequest(BaseModel):
    user_id: int
    items: list[str]
    expires_on: Optional[date] = None


class FridgeItem(BaseModel):
    id: int
    name: str
    quantity: str = ""
    expires_on: Optional[str] = None
    days_left: Optional[int] = None


class FridgeResponse(BaseModel):
    items: list[FridgeItem]


class SaveHistoryRequest(BaseModel):
    user_id: int
    recipe_id: str
    recipe_name: str


class HistoryItem(BaseModel):
    id: int
    recipe_id: str
    recipe_name: str
    eaten_at: str


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
    total: int