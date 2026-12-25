# data/repository.py
import sqlite3, json
from collections import Counter
from datetime import date
from pathlib import Path

from models.recommender.ingredients import PARENTS, main_ingredients

DB_PATH = "data/users.db"
RECIPE_PATH = "data/recipes.json"
EXPIRING_DAYS = 3   # 剩幾天以內算「快過期」

class UserRepo:
    def get(self, user_id: int) -> dict:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM users WHERE id=?", (user_id,)
            ).fetchone()
            return dict(row) if row else None

    def update_profile(self, user_id: int, diet: str,
                       goal: str, allergies: list[str]):
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("""
                UPDATE users
                SET diet=?, goal=?, allergies=?
                WHERE id=?
            """, (diet, goal, ",".join(allergies), user_id))

class HistoryRepo:
    def save(self, user_id: int, recipe_id: str, recipe_name: str):
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("""
                INSERT INTO history (user_id, recipe_id, recipe_name, saved)
                VALUES (?, ?, ?, 1)
            """, (user_id, recipe_id, recipe_name))

    def get_recent(self, user_id: int, limit=27) -> list[dict]:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT id, recipe_id, recipe_name, eaten_at
                FROM history
                WHERE user_id=?
                ORDER BY eaten_at DESC LIMIT ?
            """, (user_id, limit)).fetchall()
            return [dict(r) for r in rows]

    def delete(self, user_id: int, history_id: int) -> bool:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.execute("""
                DELETE FROM history
                WHERE user_id=? AND id=?
            """, (user_id, history_id))
            return cursor.rowcount > 0

class FridgeRepo:
    def add(self, user_id: int, name: str, quantity: str, expires_on: date | None):
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("""
                INSERT INTO fridge (user_id, name, quantity, expires_on)
                VALUES (?, ?, ?, ?)
            """, (user_id, name, quantity, expires_on.isoformat() if expires_on else None))

    def get_all(self, user_id: int) -> list[dict]:
        """快到期的在前，沒設定到期日的在最後；days_left 為負數代表已過期。"""
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT id, name, quantity, expires_on
                FROM fridge
                WHERE user_id=?
                ORDER BY expires_on IS NULL, expires_on, id
            """, (user_id,)).fetchall()
        items = [dict(r) for r in rows]
        for item in items:
            item["quantity"] = item["quantity"] or ""
            item["days_left"] = (
                (date.fromisoformat(item["expires_on"]) - date.today()).days
                if item["expires_on"] else None
            )
        return items

    def get_expiring(self, user_id: int) -> list[dict]:
        """快過期但還沒過期的食材。已過期的不算，不鼓勵拿來煮。"""
        return [
            item for item in self.get_all(user_id)
            if item["days_left"] is not None and 0 <= item["days_left"] <= EXPIRING_DAYS
        ]

    def delete(self, user_id: int, item_id: int) -> bool:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.execute(
                "DELETE FROM fridge WHERE user_id=? AND id=?", (user_id, item_id)
            )
            return cursor.rowcount > 0

class RecipeRepo:
    def __init__(self):
        with open(RECIPE_PATH, encoding="utf-8-sig") as f:
            data = json.load(f)
        # 用 dict 讓查詢 O(1)
        self._recipes = {r["id"]: r for r in data}

    def get_all(self) -> list[dict]:
        return list(self._recipes.values())

    def ingredient_usage(self) -> Counter:
        """每種食材被幾道食譜用到，錯字建議時優先提示常用的。"""
        usage = Counter(
            name for recipe in self._recipes.values()
            for name in main_ingredients(recipe["required_ingredients"])
        )
        for name, count in list(usage.items()):        # 「板豆腐」也算進統稱「豆腐」
            if name in PARENTS:
                usage[PARENTS[name]] += count
        return usage

    def get_by_id(self, recipe_id: str) -> dict:
        return self._recipes.get(recipe_id)

    def filter_by_diet(self, diet: str) -> list[dict]:
        return [r for r in self._recipes.values()
                if diet in r["diet"]]

    def filter_by_ingredients(self,
                               owned: list[str],
                               threshold: float = 0.5) -> list[dict]:
        """至少 threshold 比例的必要食材已擁有才回傳"""
        result = []
        owned_set = set(owned)
        for r in self._recipes.values():
            req = set(r["required_ingredients"])
            if not req:
                continue
            match_ratio = len(req & owned_set) / len(req)
            if match_ratio >= threshold:
                result.append((match_ratio, r))
        result.sort(reverse=True, key=lambda x: x[0])
        return [r for _, r in result]
