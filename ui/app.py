# ui/app.py
# 框架：Gradio
# 配色：白色 × 米色 × 淺黃

import html
import re
import os         
import base64 
import sys

# 直接執行 python ui/app.py 時，讓 Python 找得到專案根目錄的 ui、models
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gradio as gr
from models.recommender.ingredients import split_ingredients
from ui.api_client import client, error_text
from ui.components import (
    dish_title,
    festival_label,
    festival_to_markdown,
    fridge_to_dataframe,
    history_to_dataframe,
    recipe_to_markdown,
    short_date,
    week_shopping_markdown,
    week_to_markdown,
)

USER_ID = 1
SERVING_CHOICES = [("依食譜原量", 0)] + [(f"{n} 人", n) for n in range(1, 11)]

# ============================================================
# Logo 設定
# ============================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(SCRIPT_DIR, "logo.png")

def make_banner():
    """生成頂部 Banner HTML（含 Logo）"""
    logo_html = ""
    if os.path.isfile(LOGO_PATH):
        with open(LOGO_PATH, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        logo_html = f'<img src="data:image/png;base64,{b64}" style="max-height:130px; margin: 0 auto; display:block;">'
    else:
        logo_html = '<div style="font-size:3rem; margin-bottom:0.5rem;">🍽️</div>'

    return f"""
    <div class="banner-wrap" style="
        background: linear-gradient(135deg, #244D82 0%, #2A5580 100%) !important;
        background-image: linear-gradient(135deg, #244D82 0%, #2A5580 100%) !important;
        border-radius: 16px; padding: 2rem 1.5rem; text-align: center;
        margin-bottom: 1rem; box-shadow: 0 4px 15px rgba(26, 53, 80, 0.3);
    ">
        {logo_html}
        <div style="color: #FFCE39 !important; font-size: 2.2rem; font-weight: bold;
                    letter-spacing: 0.3rem; margin: 0.5rem 0 0.3rem 0;">
            菜單推薦器
        </div>
        <div style="color: #B0BEC5 !important; font-size: 1rem;">
            上傳冰箱照片或輸入食材，為你推薦出相似度最高的三道料理
        </div>
    </div>
    """


def make_theme():
    """
    整個介面只設計了淺色配色，所以讓深色模式沿用淺色的顏色。
    不要改用「.dark span { color: ... !important }」這類規則，會蓋掉紅框白字等個別指定的顏色。
    """
    theme = gr.themes.Soft().set(
        block_title_text_color="#000000",  # 欄位標題，預設是紫色
        color_accent="#244D82",            # 分頁底線、表格選取框，預設是紫色
    )
    for name in list(vars(theme)):
        if name.endswith("_dark"):
            setattr(theme, name, getattr(theme, name.removesuffix("_dark")))
    return theme


CHINESE_ANIME_CSS = """

/* ============================================
   固定淺色配色（深色模式的顏色由 make_theme 處理）
   ============================================ */
:root, .dark, .gr-theme-soft.dark {
    --background-fill-primary: #F8FAFF !important;
    --background-fill-secondary: #F8FAFF !important;
    --block-background-fill: #F8FAFF !important;
    --block-border-color: #B0BEC5 !important;
    --body-background-fill: #F8FAFF !important;
    --body-text-color: #000000 !important;
    --input-background-fill: #F8FAFF !important;
    --input-border-color: #B0BEC5 !important;
    --panel-background-fill: #F8FAFF !important;
    --block-label-background-fill: #F8FAFF !important;
    --block-label-text-color: #000000 !important;
    --checkbox-background-color: #F8FAFF !important;
    --checkbox-label-background-fill: #F8FAFF !important;
    --color-accent-soft: #FFF3D0 !important;
    --neutral-50: #F8FAFF !important;
    --neutral-100: #F8FAFF !important;
    --neutral-200: #D6DCE0 !important;
    --neutral-700: #000000 !important;
    --neutral-800: #000000 !important;
}

/* ====== 整體背景 ====== */
body, .gradio-container {
    background: linear-gradient(180deg, #F8FAFF 0%, #F8FAFF 100%) !important;
    color: #000000 !important;
    font-family: "Microsoft JhengHei", "Noto Sans TC", sans-serif !important;
}

/* ====== 區塊面板（白底 + 金黃框） ====== */
.gr-block, .gr-box, .gr-panel, .gr-form, .gr-group {
    background-color: #F8FAFF !important;
    border: 2px solid #FFCE39 !important;
    border-radius: 12px !important;
}

/* 料理標籤（淺黃底、深藍字） */
.gradio-container .prose :not(pre) > code {
    background: #FFF3D0 !important;
    color: #254f81 !important;
    border: 1px solid #FFCE39 !important;
}

/* ====== HTML 卡片 ====== */
.gr-html, .gr-html div, .gr-html h4, .gr-html p,
.prose h4, .prose p {
    background: transparent !important;
    background-image: none !important;
    color: #000000 !important;
    border-radius: 8px !important;
}

/* ====== Label 標籤 ====== */
label, .gr-label, span.svelte-1gfkn6j,
.label-wrap, .block-label,
div[data-testid="block-label"] {
    background-color: transparent !important;
    background-image: none !important;
    color: #000000 !important;
    font-weight: bold !important;
}

/* ====== 輸入框容器 ====== */
.gr-input-container, .gr-text-input-container,
.gr-image-container, .gr-file-container,
div[data-testid="textbox"], div[data-testid="image"] {
    background-color: #F8FAFF !important;
    background-image: none !important;
}

/* ====== 主按鈕（金黃色） ====== */
button.primary, .gr-button-primary {
    background: #244D82 !important;
    background-image: none !important;
    color: #FFFFFF !important;
    border: none !important;
    font-weight: bold !important;
    font-size: 1.05em !important;
    border-radius: 10px !important;
    box-shadow: 0 4px 12px rgba(36, 77, 130, 0.3) !important;
    transition: all 0.3s ease !important;
}
button.primary:hover, .gr-button-primary:hover {
    background: #1C3D6A !important;
    box-shadow: 0 6px 18px rgba(36, 77, 130, 0.45) !important;
}

/* ====== 一般按鈕 ====== */
button, .gr-button {
    background: #F8FAFF !important;
    background-image: none !important;
    color: #000000 !important;
    border: 2px solid #FFCE39 !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: all 0.3s ease !important;
}
button:hover, .gr-button:hover {
    background: #FFFAED !important;
    border-color: #E6B800 !important;
}

/* ====== 停止/刪除按鈕 ====== */
button.stop, .gr-button-stop {
    background: #C0392B !important;
    color: #FFFFFF !important;
    border: none !important;
}

/* ====== 輸入框（白底 + 金黃邊框） ====== */
textarea, input, .gr-input, .gr-text-input {
    background-color: #F8FAFF !important;
    background-image: none !important;
    color: #000000 !important;
    border: 2px solid #FFCE39 !important;
    border-radius: 8px !important;
}
textarea:focus, input:focus {
    border-color: #E6B800 !important;
    box-shadow: 0 0 8px rgba(36, 77, 130, 0.3) !important;
}

/* ====== 圖片上傳區（白底 + 深藍框） ====== */
.upload-container, .gr-image, .gr-file,
div[data-testid="image"] .wrap,
div[data-testid="image"] .upload-area {
    border: 2px solid #244D82 !important;
    background-color: #F8FAFF !important;
    background-image: none !important;
    border-radius: 12px !important;
}

/* ====== Tab 標籤 ====== */
.tab-nav button {
    background: #F8FAFF !important;
    color: #000000 !important;
    border: 1px solid #FFCE39 !important;
    border-radius: 8px 8px 0 0 !important;
    font-weight: bold !important;
}
.tab-nav button.selected {
    background: #FFFAED !important;
    color: #FFCE39 !important;
    border-bottom: 3px solid #FFCE39 !important;
    font-weight: bold !important;
}

/* ====== 標題文字（深藍色） ====== */
h1, h2, h3, h4 {
    color: #000000 !important;
    background: transparent !important;
}

/* ====== 表格 ====== */
.gr-dataframe, table {
    background-color: #F8FAFF !important;
    color: #000000 !important;
    border: 2px solid #FFCE39 !important;
    border-radius: 8px !important;
}
table th {
    background-color: #244D82 !important;
    color: #FFF3D0 !important;
    font-weight: bold !important;
}
table tr:hover {
    background-color: #FFFAED !important;
}

/* ====== Markdown ====== */
.markdown-text, .gr-markdown {
    color: #000000 !important;
    background: transparent !important;
}

/* ====== Slider ====== */
input[type="range"] {
    accent-color: #FFCE39 !important;
}

/* ====== 強制清除所有漸層（排除 Banner） ====== */
*:not(.banner-wrap):not(.banner-wrap *),
*:not(.banner-wrap):not(.banner-wrap *)::before,
*:not(.banner-wrap):not(.banner-wrap *)::after {
    background-image: none !important;
}

/* ====== 區塊容器（白底 + 金黃邊） ====== */
.gr-block, .gr-box, .gr-group, .gr-form,
.block, .form, .panel,
div[class*="block"], div[class*="form"] {
    background-color: #F8FAFF !important;
    border-color: #FFCE39 !important;
}

/* ====== 圖片上傳區整塊統一 ====== */
div[data-testid="image"],
div[data-testid="image"] > div,
div[data-testid="image"] .wrap,
div[data-testid="image"] .upload-area,
div[data-testid="image"] .image-container,
div[data-testid="image"] .center,
div[data-testid="image"] button,
div[data-testid="image"] .icon-wrap,
.image-upload, .upload-container,
.gr-image, .gr-file {
    background-color: #F8FAFF !important;
    border: none !important;
    box-shadow: none !important;
}
div[data-testid="image"] {
    border: 2px solid #244D82 !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}

/* ====== Label 標籤背景 ====== */
.label-wrap, .block-label,
div[data-testid="block-label"],
label {
    background-color: #F8FAFF !important;
}

/* ====== 區塊不溢出 ====== */
.gradio-container, .main, .wrap, .contain,
.gr-block, .block, .row, .column {
    overflow: hidden !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
}
.row > .column, .gr-row > .gr-column {
    min-width: 0 !important;
    overflow: hidden !important;
}

/* ====== 個人化設定卡片 ====== */
.pref-card {
    background: #F8FAFF !important;
    border: 2px solid #FFCE39 !important;
    border-radius: 12px !important;
    padding: 1rem 1.2rem !important;
}
/* ====== 所有按鈕統一深藍色（含 hover） ====== */
button.primary,
button.primary:hover,
button.primary:focus,
button.primary:active,
button.lg.primary,
button.lg.primary:hover,
button.lg.primary:focus,
button.lg.primary:active,
button.secondary,
button.secondary:hover,
button.secondary:focus,
button.secondary:active,
button.lg.secondary,
button.lg.secondary:hover,
button.lg.secondary:focus,
button.lg.secondary:active {
    background: #244D82 !important;
    color: #FFFFFF !important;
    border: none !important;
    font-weight: bold !important;
    border-radius: 10px !important;
    box-shadow: 0 4px 12px rgba(36, 77, 130, 0.3) !important;
}

/* ====== Radio 選取時填滿深藍色圓圈 ====== */
input[type="radio"] {
    appearance: none !important;
    -webkit-appearance: none !important;
    width: 18px !important;
    height: 18px !important;
    border: 2px solid #254f81 !important;
    border-radius: 50% !important;
    background: #FFFFFF !important;
    cursor: pointer !important;
    position: relative !important;
    vertical-align: middle !important;
}

input[type="radio"]:checked {
    background: #254f81 !important;
    border: 2px solid #254f81 !important;
    box-shadow: inset 0 0 0 3px #FFFFFF !important;
}

/* 儲存後選取狀態也保持顏色 */
input[type="radio"]:checked:focus,
input[type="radio"]:checked:active,
input[type="radio"]:checked:hover {
    background: #254f81 !important;
    border: 2px solid #254f81 !important;
    box-shadow: inset 0 0 0 3px #FFFFFF !important;
    outline: none !important;
}

/* ====== Checkbox 選取時填滿深藍色 ====== */
input[type="checkbox"] {
    appearance: none !important;
    -webkit-appearance: none !important;
    width: 18px !important;
    height: 18px !important;
    border: 2px solid #254f81 !important;
    border-radius: 50% !important;
    background: #FFFFFF !important;
    cursor: pointer !important;
    position: relative !important;
    vertical-align: middle !important;
}

input[type="checkbox"]:checked {
    background: #254f81 !important;
    border: 2px solid #254f81 !important;
    box-shadow: inset 0 0 0 3px #FFFFFF !important;
}

input[type="checkbox"]:checked:focus,
input[type="checkbox"]:checked:active,
input[type="checkbox"]:checked:hover {
    background: #254f81 !important;
    border: 2px solid #254f81 !important;
    box-shadow: inset 0 0 0 3px #FFFFFF !important;
    outline: none !important;
}

:is(#history-table, #fridge-table),
:is(#history-table, #fridge-table),
:is(#history-table, #fridge-table) table,
:is(#history-table, #fridge-table) thead,
:is(#history-table, #fridge-table) tbody,
:is(#history-table, #fridge-table) tr,
:is(#history-table, #fridge-table) td,
:is(#history-table, #fridge-table) .table-wrap,
:is(#history-table, #fridge-table) .cell-wrap,
:is(#history-table, #fridge-table) [class="svelte-"] {
    background-color: #F8FAFF !important;
    background: #F8FAFF !important;
    background-image: none !important;
    color: #000000 !important;
}

/* 表頭維持深藍底白字（.cell-wrap 蓋在 th 上面，要一起指定） */
:is(#history-table, #fridge-table) thead,
:is(#history-table, #fridge-table) thead tr,
:is(#history-table, #fridge-table) thead th,
:is(#history-table, #fridge-table) thead .cell-wrap {
    background-color: #244D82 !important;
    background: #244D82 !important;
    color: #FFF3D0 !important;
}

/* hover 高亮 /
:is(#history-table, #fridge-table) tbody tr:hover,
:is(#history-table, #fridge-table) tbody tr:hover,
:is(#history-table, #fridge-table) tbody tr:hover td {
    background-color: #FFFAED !important;
    background: #FFFAED !important;
}

/* 攔截系統深色模式 /
@media (prefers-color-scheme: dark) {
    :is(#history-table, #fridge-table),
    :is(#history-table, #fridge-table),
    :is(#history-table, #fridge-table) tr,
    :is(#history-table, #fridge-table) td {
        background-color: #F8FAFF !important;
        background: #F8FAFF !important;
        color: #000000 !important;
    }
    :is(#history-table, #fridge-table) thead,
    :is(#history-table, #fridge-table) thead ,
    :is(#history-table, #fridge-table) thead th {
        background-color: #244D82 !important;
        color: #FFF3D0 !important;
    }
}

/ 覆蓋 Gradio 內部的 CSS 變數 */
:is(#history-table, #fridge-table) {
    --table-row-focus-background-fill: #FFFAED !important;
    --table-even-background-fill: #F8FAFF !important;
    --table-odd-background-fill: #F8FAFF !important;
    --table-text-color: #000000 !important;
    --table-border-color: #FFCE39 !important;
    --background-fill-primary: #F8FAFF !important;
    --background-fill-secondary: #F8FAFF !important;
    --body-background-fill: #F8FAFF !important;
}
"""

# ============================================================
# 輔助函式
# ============================================================
def run_image_recognition(image):
    if image is None:
        return gr.skip(), "請先上傳圖片"        # 保留已經輸入的食材
    try:
        names = client.recognize_image(image)
        ingredient_str = "、".join(names)
        return ingredient_str, f"辨識到 {len(names)} 種食材：{ingredient_str}"
    except Exception as e:
        return gr.skip(), f"辨識失敗：{error_text(e)}"

def render_menu(result: dict, servings: int, shopping_only: bool) -> list[str]:
    """把推薦結果轉成三個分頁的內容，份量依用餐人數換算。"""
    profile = result["profile_used"]
    profile_note = (
        f"> 使用設定：{profile['diet']}，目標：{profile['goal']}\n\n"
    )
    # 部分食材不認得時，在菜單上方提醒
    if result.get("message"):
        profile_note = f"> ⚠️ {result['message']}\n>\n" + profile_note
    # 加上獎牌排名
    medals = ["🥇 至尊料理", "🥈 絕品料理", "🥉 佳品料理"]
    outputs = [
        profile_note + f"### {medal}\n\n" + recipe_to_markdown(recipe, i, servings, shopping_only)
        for i, (medal, recipe) in enumerate(zip(medals, result["recipes"]))
    ]
    return outputs + [""] * (3 - len(outputs))

def generate_menu(ingredient_str: str, servings: int, shopping_only: bool):
    """回傳三個分頁的內容，以及推薦結果（換人數時直接重算，不用重新推薦）"""
    if not ingredient_str.strip():
        return "請先輸入食材，用頓號分開，例如：番茄、雞蛋", "", "", None
    try:
        result = client.recommend_menu(USER_ID, split_ingredients(ingredient_str))
        if not result["recipes"]:
            message = result.get("message") or "目前找不到適合的推薦菜單，請調整食材或個人化設定。"
            return message, "", "", None
        return *render_menu(result, servings, shopping_only), result
    except Exception as e:
        return f"推薦失敗：{error_text(e)}", "", "", None

def change_servings(result: dict | None, servings: int, shopping_only: bool):
    if not result:
        return gr.skip(), gr.skip(), gr.skip()
    return tuple(render_menu(result, servings, shopping_only))

def save_recipe(recipe_md: str, recipe_idx: int, ingredient_str: str):
    if not recipe_md:
        return "目前沒有可儲存的菜單"
    try:
        name_line = next(
            (
                line
                for line in recipe_md.splitlines()
                if re.match(r"^##(?!#)\s+", line)
            ),
            "",
        )
        display_name = re.sub(r"^##\s+", "", name_line).strip()
        if not display_name:
            return "目前沒有可儲存的菜單"   # 畫面上是提示訊息，不是菜單
        recipe_id = f"recipe_{abs(hash(display_name)) % 10000:04d}"
        client.save_history(USER_ID, recipe_id, display_name)
        return f"✅ 已收錄：{display_name}"
    except Exception as e:
        return f"儲存失敗：{error_text(e)}"

def load_profile():
    try:
        profile = client.get_profile(USER_ID)
        # 確保 allergies 是 list，且過濾掉空字串
        raw_allergies = profile.get("allergies", []) or []
        if isinstance(raw_allergies, str):
            raw_allergies = [a.strip() for a in raw_allergies.split(",") if a.strip()]
        # 只保留 CheckboxGroup 認得的選項
        valid_choices = {"seafood", "peanut", "gluten", "dairy", "nuts", "egg"}
        allergy_values = [a for a in raw_allergies if a in valid_choices]
        
        return (
            profile["diet"],
            profile["goal"],
            allergy_values,        # ← 一定是 list，不會有空字串
            "個人化設定已載入",
        )
    except Exception as e:
        return "omnivore", "none", [], f"載入失敗：{error_text(e)}"

def save_profile(diet, goal, allergies):
    clean_allergies = allergies if isinstance(allergies, list) else []  # 飲食習慣的
    # CheckboxGroup 回傳 list
    clean_allergies = allergies if isinstance(allergies, list) else []  # 過敏原的
    # 過濾掉空字串
    clean_allergies = [a for a in clean_allergies if a]
    try:
        client.update_profile(USER_ID, diet, goal, clean_allergies)
        return "個人化設定已儲存"
    except Exception as e:
        return f"儲存失敗：{error_text(e)}"

def load_history():
    try:
        items = client.get_history(USER_ID)
        if not items:
            return [], "目前沒有歷史菜單", []
        return history_to_dataframe(items), f"共 {len(items)} 筆紀錄", items
    except Exception as e:
        return [], f"載入失敗：{error_text(e)}", []


def reload_history():
    rows, status, items = load_history()
    return rows, status, items, None

def normalize_recipe_name(name: str) -> str:
    name = re.sub(r"\s+", " ", str(name)).strip()
    name = re.sub(r"^[^\w\u4e00-\u9fff]+", "", name).strip()
    return name

def find_recipe_by_history_name(recipe_name: str) -> dict | None:
    saved_name = normalize_recipe_name(recipe_name)
    recipes = client.get_recipe_repo()
    for recipe in recipes:
        data_name = normalize_recipe_name(recipe.get("name", ""))
        display_name = normalize_recipe_name(
            f"{recipe.get('emoji', '')} {recipe.get('name', '')}"
        )
        if saved_name in {data_name, display_name}:
            return recipe
        if saved_name.endswith(data_name) or data_name.endswith(saved_name):
            return recipe
    return None

def show_history_detail(history_items, evt: gr.SelectData):
    try:
        if not history_items:
            return "<p style='color:#555555;'>目前沒有可查看的歷史菜單。</p>", None
        # 用該列的內容比對，不用列號：表格排序後列號會對不上，可能刪到別筆
        recipe_name, eaten_on = (str(value or "") for value in evt.row_value[:2])
        selected_id = next(
            (
                item["id"] for item in history_items
                if item["recipe_name"] == recipe_name and item["eaten_at"][:10] == eaten_on
            ),
            None,
        )
        recipe = find_recipe_by_history_name(recipe_name)
        if not recipe:
            safe_name = html.escape(str(recipe_name))
            return f"<p style='color:#FFCE39;'>找不到「{safe_name}」的詳細食譜資料。</p>", selected_id

        n = recipe.get("nutrition", {})
        tags = "".join(
            f"<span class='tag'>{html.escape(str(tag))}</span> "
            for tag in recipe.get("tags", [])
        )
        required_items = "".join(
            f"<li style='color:#254f81; margin-bottom:6px;'>{html.escape(str(ing))}</li>"
            for ing in recipe.get("required_ingredients", [])
        )
        optional_items = "".join(        
            f"<li style='color:#254f81; margin-bottom:6px;'>{html.escape(str(ing))} <span style=\"color:#999; font-size:12px;\">可選</span></li>"
            for ing in recipe.get("optional_ingredients", [])
        )
        step_items = "".join(         
            f"<li style='color:#254f81; margin-bottom:8px; border-left:3px solid #FFCE39; padding-left:10px;'>{html.escape(str(step))}</li>"
            for step in recipe.get("steps", [])
        )
        gi_text = n.get("gi_index")
        gi_cell = (  
            f"<div style='background:#DD380A;border:none;border-radius:8px;padding:10px;text-align:center;'>"
            f"<b style='color:#FFFFFF;display:block;'>GI 值</b>"
            f"<span style='color:#FFFFFF;margin-top:4px;display:block;'>{gi_text}</span></div>"
        ) if gi_text is not None else ""

        detail_html = f"""
<div class="recipe-detail" style="
    border: 2px solid #FFCE39;
    border-radius: 14px;
    padding: 22px;
    background: #F8FAFF;
    color: #254f81;
">
  <h3 style="color:#FFCE39; font-size:22px; margin:0 0 8px 0;">
    <span>{html.escape(str(recipe.get('emoji', '🍽️')))}</span>
    {html.escape(str(recipe.get('name', '')))}
  </h3>

  <div style="display:flex; flex-wrap:wrap; gap:6px; margin:10px 0 16px;">
    {tags}
  </div>

  <div style="
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
      gap: 8px; margin: 0 0 18px 0;
  ">
    <div style="background:#DD380A;border:none;border-radius:8px;padding:10px;text-align:center;">
      <b style="color:#FFFFFF;display:block;">時間</b>
      <span style="color:#FFFFFF;margin-top:4px;display:block;">{recipe.get('time_min', '-')} 分鐘</span>
    </div>
    <div style="background:#DD380A;border:none;border-radius:8px;padding:10px;text-align:center;">
      <b style="color:#FFFFFF;display:block;">熱量</b>
      <span style="color:#FFFFFF;margin-top:4px;display:block;">{n.get('calories', '-')} kcal</span>
    </div>
    <div style="background:#DD380A;border:none;border-radius:8px;padding:10px;text-align:center;">
      <b style="color:#FFFFFF;display:block;">蛋白質</b>
      <span style="color:#FFFFFF;margin-top:4px;display:block;">{n.get('protein_g', '-')} g</span>
    </div>
    <div style="background:#DD380A;border:none;border-radius:8px;padding:10px;text-align:center;">
      <b style="color:#FFFFFF;display:block;">碳水</b>
      <span style="color:#FFFFFF;margin-top:4px;display:block;">{n.get('carb_g', '-')} g</span>
    </div>
    <div style="background:#DD380A;border:none;border-radius:8px;padding:10px;text-align:center;">
      <b style="color:#FFFFFF;display:block;">脂肪</b>
      <span style="color:#FFFFFF;margin-top:4px;display:block;">{n.get('fat_g', '-')} g</span>
    </div>
    {gi_cell}
  </div>

  <h4 style="color:#FFCE39; margin:16px 0 8px; border-bottom:1px solid #254f81; padding-bottom:6px;">
    🥕 所需食材
  </h4>
  <ul style="padding-left:20px; margin:0 0 16px 0;">{required_items}{optional_items}</ul>

  <h4 style="color:#FFCE39; margin:16px 0 8px; border-bottom:1px solid #254f81; padding-bottom:6px;">
    👨‍🍳 料理步驟
  </h4>
  <ol style="padding-left:20px; margin:0;">{step_items}</ol>
</div>
"""
        return detail_html, selected_id
    except Exception as e:
        return f"<p style='color:#FFCE39;'>載入詳細內容失敗：{html.escape(error_text(e))}</p>", None


def delete_selected_history(selected_history_id):
    if not selected_history_id:
        rows, status, items = load_history()
        return (
            rows,
            "請先點選一筆要刪除的歷史菜單",
            "<p style='color:#555555;'>請點選左側食譜名稱查看詳細內容。</p>",
            None,
            items,
        )
    try:
        client.delete_history(USER_ID, int(selected_history_id))
        rows, status, items = load_history()
        return (
            rows,
            f"已刪除，{status}",
            "<p style='color:#555555;'>已刪除選取的歷史菜單。</p>",
            None,
            items,
        )
    except Exception as e:
        rows, status, items = load_history()
        return (
            rows,
            f"刪除失敗：{error_text(e)}",
            "<p style='color:#FFCE39;'>刪除失敗，請重新選取後再試一次。</p>",
            None,
            items,
        )


# ── 我的冰箱 ──
def load_fridge(note: str = ""):
    """回傳 (表格, 狀態文字, 食材資料, 清空選取)"""
    try:
        items = client.get_fridge(USER_ID)
    except Exception as e:
        return [], f"載入失敗：{error_text(e)}", [], None
    summary = f"冰箱裡有 {len(items)} 樣食材" if items else "冰箱目前是空的"
    expired = [i["name"] for i in items if i["days_left"] is not None and i["days_left"] < 0]
    if expired:
        summary += f"　⚠️ 已過期：{'、'.join(expired)}，請確認後移除"
    return fridge_to_dataframe(items), f"{note}{summary}", items, None

def add_to_fridge(names: str, expires_on):
    items = split_ingredients(names or "")
    if not items:
        return (*load_fridge("請先輸入食材名稱。"), names, expires_on)
    try:
        warning = client.add_fridge_items(USER_ID, items, str(expires_on)[:10] if expires_on else None)
    except Exception as e:
        return (*load_fridge(f"加入失敗：{error_text(e)}　"), names, expires_on)
    # 清空名稱與日期，避免下一樣食材誤用同一個到期日
    return (*load_fridge(f"✅ 已加入 {len(items)} 樣。" + (f"⚠️ {warning}　" if warning else "")), "", None)

def select_fridge_item(fridge_items, evt: gr.SelectData):
    # 用該列的內容比對，不用列號：表格被點標題排序後，列號會對不上
    selected = [str(value or "") for value in evt.row_value[:3]]
    for item in fridge_items or []:
        if selected == [item["name"], item["quantity"], item["expires_on"] or ""]:
            return item["id"], f"已選取：{' '.join(filter(None, selected))}"
    return None, "請重新選取"

def remove_fridge_item(selected_id):
    if selected_id is None:
        return load_fridge("請先在表格點選一樣食材。")
    try:
        client.delete_fridge_item(USER_ID, int(selected_id))
        return load_fridge("✅ 已移除。")
    except Exception as e:
        return load_fridge(f"移除失敗：{error_text(e)}　")

def fill_from_fridge(ingredient_str: str):
    """把冰箱食材併入清單，快過期的在前；已過期的不帶入。"""
    try:
        items = client.get_fridge(USER_ID)
    except Exception as e:
        return ingredient_str, f"載入失敗：{error_text(e)}"
    names = split_ingredients(ingredient_str or "")
    usable = [i for i in items if i["days_left"] is None or i["days_left"] >= 0]
    expired = [i["name"] for i in items if i not in usable]
    added = [n for n in dict.fromkeys(i["name"] for i in usable) if n not in names]
    status = f"已帶入 {len(added)} 樣冰箱食材" if added else "冰箱沒有其他可帶入的食材"
    if expired:
        status += f"（已過期未帶入：{'、'.join(expired)}）"
    return "、".join(names + added), status


# ── 週菜單 ──
def pick_dish(result: dict | None, key: str | None) -> dict | None:
    """選單的值是「第幾天-第幾道」。"""
    if not result or not key:
        return None
    day, dish = (int(part) for part in key.split("-"))
    return result["days"][day]["dishes"][dish]["recipe"]

def show_week_dish(result: dict | None, key: str | None, servings: int) -> str:
    recipe = pick_dish(result, key)
    if not recipe:
        return ""
    return recipe_to_markdown(recipe, 0, servings, show_match=result["has_owned"])

def make_week(ingredient_str: str, dishes_per_day: int, servings: int, avoid: list[str] = ()):
    """回傳 (總表, 買菜清單, 菜色選單, 做法, 菜單資料)"""
    empty = gr.Dropdown(choices=[], value=None)
    items = split_ingredients(ingredient_str)
    try:
        result = client.recommend_week(USER_ID, items, dishes_per_day, list(avoid))
    except Exception as e:
        return f"產生失敗：{error_text(e)}", "", empty, "", None
    if not result["days"]:
        return result["message"], "", empty, "", None
    result["has_owned"] = bool(items)
    result["shown"] = list(avoid) + [d["recipe"]["id"] for day in result["days"] for d in day["dishes"]]
    choices = [
        (f"{short_date(day['date'])} {dish_title(dish['recipe'])}", f"{i}-{j}")
        for i, day in enumerate(result["days"]) for j, dish in enumerate(day["dishes"])
    ]
    first = choices[0][1]
    return (
        week_to_markdown(result), week_shopping_markdown(result, servings),
        gr.Dropdown(choices=choices, value=first), show_week_dish(result, first, servings), result,
    )

def reroll_week(result: dict | None, ingredient_str: str, dishes_per_day: int, servings: int):
    """換一批：盡量避開已經出現過的菜。"""
    return make_week(ingredient_str, dishes_per_day, servings, result["shown"] if result else [])

def change_week_servings(result: dict | None, key: str | None, servings: int):
    if not result:
        return gr.skip(), gr.skip()
    return week_shopping_markdown(result, servings), show_week_dish(result, key, servings)


# ── 節慶菜單 ──
def festival_hint() -> str:
    """七天內有節日時，在首頁提醒。"""
    try:
        nearest = client.get_festivals()[0]
    except Exception:
        return ""                     # 只是提示，後端沒開時不必在這裡報錯
    if nearest["days_left"] > 7:
        return ""
    when = f"{nearest['name']}到了" if nearest["days_left"] == 0 else f"再 {nearest['days_left']} 天就是{nearest['name']}"
    return f"🏮 {when}！到「節慶菜單」看看應景料理。"

def show_festival_dish(result: dict | None, index: int | None, servings: int) -> str:
    if not result or index is None:
        return ""
    return recipe_to_markdown(result["recipes"][index], 0, servings)

def show_festival(name: str | None, servings: int):
    """回傳 (總表, 菜色選單, 做法, 菜單資料)"""
    empty = gr.Dropdown(choices=[], value=None)
    if not name:
        return "", empty, "", None
    try:
        result = client.get_festival_menu(USER_ID, name)
    except Exception as e:
        return f"載入失敗：{error_text(e)}", empty, "", None
    if not result["recipes"]:
        return festival_to_markdown(result), empty, "", None
    choices = [(dish_title(recipe), i) for i, recipe in enumerate(result["recipes"])]
    return (
        festival_to_markdown(result), gr.Dropdown(choices=choices, value=0),
        show_festival_dish(result, 0, servings), result,
    )

def open_festival_tab(name: str | None, servings: int):
    """節日依日期由近到遠排列；第一次打開時選最近的節日。"""
    try:
        festivals = client.get_festivals()
    except Exception as e:
        empty = gr.Dropdown(choices=[], value=None)
        return empty, f"載入失敗：{error_text(e)}", empty, "", None
    choices = [(festival_label(f), f["name"]) for f in festivals]
    name = name or festivals[0]["name"]
    return gr.Dropdown(choices=choices, value=name), *show_festival(name, servings)


# ============================================================
# 建立 Gradio 介面
# ============================================================
with gr.Blocks(

    title="菜單推薦器",
    theme=make_theme(),
    css=CHINESE_ANIME_CSS,
) as demo:
    
    gr.HTML(make_banner())
    festival_hint_md = gr.Markdown("")

    # ── Tab 1：生成今日菜單 ──
    with gr.Tab("生成今日菜單"):
        with gr.Row():
            with gr.Column(scale=1):
                gr.HTML("""
                    <h4 style="text-align:center; color:#B22222; margin:0;">📷 上傳冰箱照片</h4>
                    <p style="text-align:center; color:#B22222; margin:0; font-size:0.9em;">支援 JPG / PNG</p>
                """)
                image_input = gr.Image(
                    type="filepath",
                    label="上傳食材照片",
                    height=200,
                )
                recognize_btn    = gr.Button("食材清單", variant="secondary")
                recognize_status = gr.Markdown("")
                gr.HTML("""                
                <h4 style="text-align:center; color:#B22222; margin:0;">📝 食材清單</h4>
                <p style="text-align:center; color:#B22222; margin:0; font-size:0.9em;">可自行輸入或修改</p>
                """)
                ingredient_input = gr.Textbox(
                    label="食材清單",
                    placeholder="例如：雞胸肉、番茄、雞蛋",
                    lines=4,
                )
                fridge_fill_btn = gr.Button("🧊 帶入冰箱食材", variant="secondary")
                fridge_fill_status = gr.Markdown("")
                servings_input = gr.Dropdown(
                    choices=SERVING_CHOICES,
                    value=0,
                    label="用餐人數",
                )
                shopping_only_input = gr.Checkbox(label="只換算買菜清單（食譜用量不變）")
                generate_btn = gr.Button("開始進行推薦！", variant="primary")
                menu_state   = gr.State(None)

            with gr.Column(scale=2):
                gr.HTML("""
                <div style="text-align:center; padding:6px 0;">
                    <div style="font-size:0.8em; color:#E6B800; letter-spacing:6px;">
                        ── 特級廚師鑑定完畢 ──
                    </div>
                    <h2 style="font-size:1.6em; margin:4px 0;"> 推薦料理排行 </h2>
                </div>""")
                with gr.Tabs():
                    with gr.Tab("Top 1 至尊料理"):
                        recipe_out_1 = gr.Markdown("")
                        save_btn_1   = gr.Button("💾 收錄此料理", size="sm")
                    with gr.Tab("Top 2 絕品料理"):
                        recipe_out_2 = gr.Markdown("")
                        save_btn_2   = gr.Button("💾 收錄此料理", size="sm")
                    with gr.Tab("Top 3 佳品料理"):
                        recipe_out_3 = gr.Markdown("")
                        save_btn_3   = gr.Button("💾 收錄此料理", size="sm")
                save_status = gr.Markdown("")

        recognize_btn.click(fn=run_image_recognition, inputs=[image_input], outputs=[ingredient_input, recognize_status])
        fridge_fill_btn.click(fn=fill_from_fridge, inputs=[ingredient_input], outputs=[ingredient_input, fridge_fill_status])
        recipe_outputs = [recipe_out_1, recipe_out_2, recipe_out_3]
        generate_btn.click(fn=generate_menu, inputs=[ingredient_input, servings_input, shopping_only_input], outputs=[*recipe_outputs, menu_state])
        for serving_control in (servings_input, shopping_only_input):
            serving_control.change(fn=change_servings, inputs=[menu_state, servings_input, shopping_only_input], outputs=recipe_outputs)
        save_btn_1.click(fn=lambda md, ing: save_recipe(md, 0, ing), inputs=[recipe_out_1, ingredient_input], outputs=[save_status])
        save_btn_2.click(fn=lambda md, ing: save_recipe(md, 1, ing), inputs=[recipe_out_2, ingredient_input], outputs=[save_status])
        save_btn_3.click(fn=lambda md, ing: save_recipe(md, 2, ing), inputs=[recipe_out_3, ingredient_input], outputs=[save_status])

    # ── Tab 2：週菜單 ──
    with gr.Tab("📅 週菜單"):
        gr.HTML("""
        <div style="text-align:center; padding:10px 0;">
            <h2 style="font-size:1.8em;">📅 週菜單</h2>
        </div>""")
        gr.Markdown("從今天起安排七天，先用掉快過期和現有的食材，並避免連兩天吃一樣的")
        week_state = gr.State(None)
        with gr.Row():
            with gr.Column(scale=1):
                week_ingredients = gr.Textbox(
                    label="現有食材（可不填）",
                    placeholder="例如：雞胸肉、番茄、雞蛋",
                    lines=3,
                )
                week_fridge_btn = gr.Button("🧊 帶入冰箱食材", variant="secondary")
                week_fridge_status = gr.Markdown("")
                week_dishes = gr.Radio(
                    choices=[("一道主菜或主食", 1), ("再加一道配菜或湯", 2)],
                    value=2,
                    label="每天幾道菜",
                )
                week_servings = gr.Dropdown(choices=SERVING_CHOICES, value=0, label="用餐人數")
                week_btn = gr.Button("📅 產生週菜單", variant="primary")
                reroll_btn = gr.Button("🔄 換一批菜色", variant="secondary")
            with gr.Column(scale=2):
                week_table = gr.Markdown("")
                week_shopping = gr.Markdown("")
                week_pick = gr.Dropdown(choices=[], label="查看做法")
                week_recipe = gr.Markdown("")
                week_save_btn = gr.Button("💾 收錄此料理", size="sm")
                week_save_status = gr.Markdown("")

        week_outputs = [week_table, week_shopping, week_pick, week_recipe, week_state]
        week_fridge_btn.click(fn=fill_from_fridge, inputs=[week_ingredients], outputs=[week_ingredients, week_fridge_status])
        week_btn.click(fn=make_week, inputs=[week_ingredients, week_dishes, week_servings], outputs=week_outputs)
        reroll_btn.click(fn=reroll_week, inputs=[week_state, week_ingredients, week_dishes, week_servings], outputs=week_outputs)
        week_servings.input(fn=change_week_servings, inputs=[week_state, week_pick, week_servings], outputs=[week_shopping, week_recipe])
        week_pick.input(fn=show_week_dish, inputs=[week_state, week_pick, week_servings], outputs=[week_recipe])
        week_save_btn.click(fn=lambda md: save_recipe(md, 0, ""), inputs=[week_recipe], outputs=[week_save_status])

    # ── Tab 3：節慶菜單 ──
    with gr.Tab("🏮 節慶菜單") as festival_tab:
        gr.HTML("""
        <div style="text-align:center; padding:10px 0;">
            <h2 style="font-size:1.8em;">🏮 節慶菜單</h2>
        </div>""")
        gr.Markdown("依您的飲食類型和過敏原列出應景料理，符合度以冰箱裡的食材計算")
        festival_state = gr.State(None)
        with gr.Row():
            with gr.Column(scale=1):
                festival_pick = gr.Dropdown(choices=[], label="節日")
                festival_servings = gr.Dropdown(choices=SERVING_CHOICES, value=0, label="用餐人數")
            with gr.Column(scale=2):
                festival_table = gr.Markdown("")
                festival_dish = gr.Dropdown(choices=[], label="查看做法")
                festival_recipe = gr.Markdown("")
                festival_save_btn = gr.Button("💾 收錄此料理", size="sm")
                festival_save_status = gr.Markdown("")

        festival_outputs = [festival_table, festival_dish, festival_recipe, festival_state]
        festival_tab.select(fn=open_festival_tab, inputs=[festival_pick, festival_servings], outputs=[festival_pick, *festival_outputs])
        festival_pick.input(fn=show_festival, inputs=[festival_pick, festival_servings], outputs=festival_outputs)
        for festival_control in (festival_dish, festival_servings):
            festival_control.input(fn=show_festival_dish, inputs=[festival_state, festival_dish, festival_servings], outputs=[festival_recipe])
        festival_save_btn.click(fn=lambda md: save_recipe(md, 0, ""), inputs=[festival_recipe], outputs=[festival_save_status])

    # ── Tab 4：我的冰箱 ──
    with gr.Tab("🧊 我的冰箱") as fridge_tab:
        gr.HTML("""
        <div style="text-align:center; padding:10px 0;">
            <h2 style="font-size:1.8em;">🧊 我的冰箱</h2>
        </div>""")
        gr.Markdown("記錄食材和到期日，推薦時會優先用掉 3 天內到期的食材")
        fridge_items_state = gr.State([])
        selected_fridge_id = gr.State(None)
        with gr.Row():
            with gr.Column(scale=1):
                fridge_names = gr.Textbox(
                    label="食材",
                    placeholder="例如：雞蛋 6顆、牛奶 1瓶",
                    info="可一次輸入多樣，會使用同一個到期日",
                    lines=2,
                )
                fridge_expires = gr.DateTime(
                    label="到期日（可不填，格式 2026-01-31）",
                    include_time=False,
                    type="string",
                )
                add_fridge_btn = gr.Button("➕ 加入冰箱", variant="primary")
            with gr.Column(scale=2):
                fridge_table = gr.Dataframe(
                    headers=["食材", "份量", "到期日", "狀態"],
                    datatype=["str", "str", "str", "str"],
                    interactive=False,
                    wrap=True,
                    label="冰箱食材",
                    elem_id="fridge-table",
                )
                fridge_status_md = gr.Markdown("")
                remove_fridge_btn = gr.Button("🗑️ 用完了，移除選取的食材", variant="stop")

        fridge_outputs = [fridge_table, fridge_status_md, fridge_items_state, selected_fridge_id]
        fridge_tab.select(fn=load_fridge, outputs=fridge_outputs)
        add_fridge_btn.click(fn=add_to_fridge, inputs=[fridge_names, fridge_expires], outputs=[*fridge_outputs, fridge_names, fridge_expires])
        fridge_table.select(fn=select_fridge_item, inputs=[fridge_items_state], outputs=[selected_fridge_id, fridge_status_md])
        remove_fridge_btn.click(fn=remove_fridge_item, inputs=[selected_fridge_id], outputs=fridge_outputs)

    # ── Tab 5：個人化設定 ──
    with gr.Tab("個人化設定"):
        gr.HTML("""     
        <div style="background-color:#FFFAED; padding:12px; border-radius:10px; text-align:center;">
        <span style="color:#B22222; font-weight:bold; font-size:1.05em;">
        設定您的專屬口味
        </span>
        </div>
        """)
        with gr.Row():
            with gr.Column():
                diet_radio = gr.Radio(
                    choices=[
                        ("葷食(omnivore)", "omnivore"),
                        ("全素(vegan)", "vegan"),
                        ("蛋奶素(vegetarian)", "vegetarian"),
                        ("蛋素(ovo)", "ovo"),
                        ("奶素(lacto)", "lacto"),
                        ],
                    label="🥩 飲食類型",
                    value="omnivore",
                )
                goal_radio = gr.Radio(
                    choices=[                      
                        ("無目標(none)", "none"),
                        ("減脂(lose_fat)", "lose_fat"),
                        ("增肌(gain_muscle)", "gain_muscle"),
                        ("控血糖(blood_sugar)", "blood_sugar"),
                        ("低鈉(low_sodium)", "low_sodium"),
                        ],
                    label="💪 健康目標",
                    value="none",
                )
            with gr.Column():
                allergy_check = gr.CheckboxGroup(
                    choices=[("海鮮(seafood)","seafood"),
                             ("花生(peanut)","peanut"),
                             ("麩質 (gluten)", "gluten"),
                             ("乳製品 (dairy)", "dairy"),
                             ("堅果 (nuts)", "nuts"),
                             ("蛋 (egg)", "egg"),
                            ],
                        label="過敏食材（可複選）",
                        value=[],        
                )
        profile_status = gr.Markdown("")
        with gr.Row():
            load_profile_btn = gr.Button("📜 載入設定")
            save_profile_btn = gr.Button("🔥 儲存設定", variant="primary")

        load_profile_btn.click(fn=load_profile, outputs=[diet_radio, goal_radio, allergy_check, profile_status])
        save_profile_btn.click(fn=save_profile, inputs=[diet_radio, goal_radio, allergy_check], outputs=[profile_status])

    # ── Tab 6：歷史菜單 ──
    with gr.Tab("📜 歷史菜單") as history_tab:
        gr.HTML("""
        <div style="text-align:center; padding:10px 0;">
            <h2 style="font-size:1.8em;">📜 歷史菜單</h2>
            <div style="font-size:0.9em; color:#E6B800; letter-spacing:3px;">
                ── 特級廚師的料理紀錄簿 ──
            </div>
        </div>""")
        gr.Markdown("點選左側任一列查看詳細做法與營養資訊")
        with gr.Row():
            with gr.Column(scale=1):
                history_items_state = gr.State([])
                selected_history_id = gr.State(None)
                history_table = gr.Dataframe(
                    headers=["食譜名稱", "日期"],
                    datatype=["str", "str"],
                    interactive=False,
                    wrap=True,
                    label="歷史紀錄",
                    elem_id="history-table"             # 6/19深色模式修正
                )
                history_status = gr.Markdown("")
                refresh_btn = gr.Button("🔄 重新載入")
                delete_history_btn = gr.Button("🗑️ 刪除選取菜單", variant="stop")
            with gr.Column(scale=2):
                history_detail = gr.HTML(
                    "<div style='text-align:center;padding:60px 20px;'>"
                    "<div style='font-size:3em;'>🏮</div>"
                    "<p style='color:#555555;margin-top:10px;'>請點選左側食譜名稱<br>查看詳細內容</p>"
                    "</div>"
                )

        refresh_btn.click(
            fn=reload_history,
            outputs=[
                history_table,
                history_status,
                history_items_state,
                selected_history_id,
            ],
        )
        history_tab.select(
            fn=reload_history,
            outputs=[
                history_table,
                history_status,
                history_items_state,
                selected_history_id,
            ],
        )
        history_table.select(
            fn=show_history_detail,
            inputs=[history_items_state],
            outputs=[history_detail, selected_history_id],
        )
        delete_history_btn.click(
            fn=delete_selected_history,
            inputs=[selected_history_id],
            outputs=[
                history_table,
                history_status,
                history_detail,
                selected_history_id,
                history_items_state,
            ],
        )

    demo.load(
        fn=reload_history,
        outputs=[
            history_table,
            history_status,
            history_items_state,
            selected_history_id,
        ],
    )
    demo.load(fn=festival_hint, outputs=[festival_hint_md])


if __name__ == "__main__":
    demo.queue(max_size=2)
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=True,
    )