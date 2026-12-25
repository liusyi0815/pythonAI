# ui/api_client.py
import json
from pathlib import Path

import requests

BASE_URL = "http://localhost:8000"


def error_text(error: Exception) -> str:
    """把連線錯誤轉成使用者看得懂的說明。"""
    if isinstance(error, requests.Timeout):
        return "後端回應太久，請稍後再試"
    if isinstance(error, requests.ConnectionError):
        return "連不到後端，請先執行 python -m api.main，出現「伺服器就緒」後再試一次"
    if isinstance(error, requests.HTTPError) and error.response is not None:
        try:
            detail = error.response.json().get("detail")
        except ValueError:
            detail = None
        if isinstance(detail, str):
            return detail
        if error.response.status_code == 422:
            return "輸入的格式不正確，請檢查後再試一次"
        return f"後端發生錯誤（{error.response.status_code}），請查看後端視窗的訊息"
    return str(error)


class MenuAPIClient:
    def recognize_image(self, image_path: str) -> list[str]:
        with open(image_path, "rb") as f:
            resp = requests.post(
                f"{BASE_URL}/recognize/image",
                files={"file": (Path(image_path).name, f, "image/jpeg")},
                timeout=30,
            )
        resp.raise_for_status()
        data = resp.json()
        return [item["name"] for item in data["ingredients"]]

    def recommend_menu(self, user_id: int, ingredients: list[str]) -> dict:
        resp = requests.post(
            f"{BASE_URL}/recommend/menu",
            json={"user_id": user_id, "ingredients": ingredients},
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json()

    def recommend_week(
        self, user_id: int, ingredients: list[str], dishes_per_day: int, avoid: list[str]
    ) -> dict:
        resp = requests.post(
            f"{BASE_URL}/recommend/week",
            json={
                "user_id": user_id,
                "ingredients": ingredients,
                "dishes_per_day": dishes_per_day,
                "avoid": avoid,
            },
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json()

    def get_festivals(self) -> list[dict]:
        resp = requests.get(f"{BASE_URL}/recommend/festivals", timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_festival_menu(self, user_id: int, name: str) -> dict:
        resp = requests.get(
            f"{BASE_URL}/recommend/festival/{user_id}", params={"name": name}, timeout=10
        )
        resp.raise_for_status()
        return resp.json()

    def get_profile(self, user_id: int) -> dict:
        resp = requests.get(f"{BASE_URL}/profile/{user_id}", timeout=10)
        resp.raise_for_status()
        return resp.json()

    def update_profile(
        self,
        user_id: int,
        diet: str,
        goal: str,
        allergies: list[str],
    ) -> dict:
        resp = requests.put(
            f"{BASE_URL}/profile/{user_id}",
            json={
                "diet": diet,
                "goal": goal,
                "allergies": allergies,
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

    def save_history(self, user_id: int, recipe_id: str, recipe_name: str):
        resp = requests.post(
            f"{BASE_URL}/history/save",
            json={
                "user_id": user_id,
                "recipe_id": recipe_id,
                "recipe_name": recipe_name,
            },
            timeout=10,
        )
        resp.raise_for_status()

    def get_history(self, user_id: int) -> list[dict]:
        resp = requests.get(
            f"{BASE_URL}/history/{user_id}?limit=27",
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()["items"]

    def delete_history(self, user_id: int, history_id: int):
        resp = requests.delete(
            f"{BASE_URL}/history/{user_id}/{history_id}",
            timeout=10,
        )
        resp.raise_for_status()

    def get_fridge(self, user_id: int) -> list[dict]:
        resp = requests.get(f"{BASE_URL}/fridge/{user_id}", timeout=10)
        resp.raise_for_status()
        return resp.json()["items"]

    def add_fridge_items(self, user_id: int, items: list[str], expires_on: str | None) -> str:
        """回傳需要提醒使用者的訊息，沒有則為空字串。"""
        resp = requests.post(
            f"{BASE_URL}/fridge/add",
            json={"user_id": user_id, "items": items, "expires_on": expires_on},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json().get("message", "")

    def delete_fridge_item(self, user_id: int, item_id: int):
        resp = requests.delete(f"{BASE_URL}/fridge/{user_id}/{item_id}", timeout=10)
        resp.raise_for_status()

    def get_recipe_repo(self) -> list[dict]:
        with open("data/recipes.json", encoding="utf-8-sig") as f:
            return json.load(f)


client = MenuAPIClient()
