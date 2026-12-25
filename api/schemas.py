from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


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
    course: str = ""
    match_ratio: float
    missing_ingredients: list[ShoppingItem] = []
    seasonings: list[str] = []
    uses_expiring: list[str] = []
    note: str = ""


class RecommendResponse(BaseModel):
    recipes: list[RecipeResult]
    profile_used: dict
    message: str = ""


class WeekRequest(BaseModel):
    user_id: int
    ingredients: list[str] = []
    dishes_per_day: int = Field(2, ge=1, le=2)
    avoid: list[str] = []


class WeekDish(BaseModel):
    recipe: RecipeResult
    uses: list[str] = []


class WeekDay(BaseModel):
    date: str
    festival: Optional[str] = None
    dishes: list[WeekDish]


class WeekResponse(BaseModel):
    days: list[WeekDay]
    profile_used: dict
    message: str = ""


class Festival(BaseModel):
    name: str
    date: str
    days_left: int


class FestivalMenuResponse(BaseModel):
    recipes: list[RecipeResult]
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
    message: str = ""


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