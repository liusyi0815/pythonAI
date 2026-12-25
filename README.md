# PythonAITest 食材辨識與菜單推薦系統

這是一個以 Python 開發的食材辨識與菜單推薦專案。使用者可以上傳食材照片或手動輸入食材，系統會辨識食材並依照使用者偏好推薦料理，也能儲存、查看與刪除歷史菜單。

## 功能

- 上傳圖片辨識食材
- 手動輸入食材清單
- 依照食材推薦菜單
- 每道推薦料理附買菜清單，列出還缺的食材與份量
- 可選用餐人數（1–10 人）換算食材用量與買菜清單，也可以只換算買菜清單
- 記錄冰箱食材與到期日，推薦時優先用掉 3 天內到期的食材
- 週菜單：從今天起安排七天，附整週合併的買菜清單，可以換一批菜色
- 節慶菜單：春節、元宵節、清明節、端午節、中秋節、冬至、聖誕節的應景料理
- 輸入錯誤提示：錯字建議、食材黏在一起、只輸入調味料、與飲食設定衝突、圖檔損壞、後端沒開
- 支援個人化設定，例如飲食類型、目標、過敏食材
- 儲存推薦菜單到歷史紀錄
- 查看歷史菜單的做法與營養資訊
- 刪除已儲存的歷史菜單

## 推薦模型

目前在`data/prepare_recommender_dataset.py`裡有產生各種個人偏好(飲食習慣、過敏原、健康目標)的訓練樣本
但在`models/recommender/predictor.py`也有針對一些常見的食材做硬性過濾，保證忌口的一定會被篩選掉

食材名稱統一由 `models/recommender/ingredients.py` 處理：把「馬鈴薯 300克」拆成名稱與份量，並合併同義名稱。
食材符合度只計算主要食材，不計調味料；推薦結果依「符合度 + 用掉現有食材的比例 + 用掉快過期食材的比例」排序。
新增食譜時，如果出現新的寫法或調味料，請一併補進該檔案的 `ALIASES` 或 `SEASONINGS`。

## 食譜資料

`data/recipes.json` 目前有 138 道食譜。新增時請加在檔案最後面，因為模型的輸出順序就是食譜順序，加完要重新訓練。

- `course`：主食、主菜、配菜、湯品、早餐或點心，週菜單用它來搭配每天的菜
- `festivals`：適合的節日（可省略），節慶菜單用它來挑菜
- `source` 為「自編」，或 `nutrition` 裡有 `_estimated` 的食譜，營養數值是依食材用量估算的每人份數值，僅供參考

農曆節日的日期列在 `models/recommender/festivals.py`，目前到 2036 年，之後需要再補。

## 技術架構

- Frontend: Gradio
- Backend: FastAPI
- Vision: CLIP 
- Transformer: PyTorch recommender model
- Database: SQLite
- Data: JSON recipes and ingredient vocabulary

## 專案結構

```text
PythonAITest/
├─ api/                    FastAPI 後端 API
│  ├─ main.py
│  ├─ dependencies.py
│  ├─ schemas.py
│  └─ routes/
│     ├─ recognize.py
│     ├─ recommend.py
│     ├─ profile.py
│     ├─ history.py
│     └─ fridge.py
├─ data/                   食譜、資料庫與資料處理程式
│  ├─ recipes.json
│  ├─ ingredient_vocab.json
│  ├─ database.py
│  ├─ repository.py
│  └─ prepare_recommender_dataset.py
├─ models/                 模型程式與推薦模型
│  ├─ recommender.pt
│  ├─ vision/
│  │  └─ recognizer.py
│  └─ recommender/
│     ├─ model.py
│     ├─ predictor.py
│     ├─ ingredients.py     食材名稱、份量拆解與符合度計算
│     ├─ input_check.py     輸入錯誤提示
│     ├─ planner.py         週菜單排法
│     ├─ festivals.py       節日日期
│     ├─ profile_encoder.py
│     ├─ train.py
│     └─ vocab.py
├─ ui/                     Gradio 前端
│  ├─ app.py
│  ├─ api_client.py
│  └─ components.py
├─ .gitignore
└─ README.md
```

## 不上傳到 Git 的內容

以下內容屬於本機環境、暫存資料、訓練資料或大型模型檔，不建議推上 GitHub/GitLab：

- `.venv/`
- `.gradio/`
- `__pycache__/`
- `data/users.db`
- `data/uploads/`
- `data/raw/`
- `data/classifier/`
- `runs/`
- `train/`
- `data/recommender_train.json`

目前 `.gitignore` 有保留 `models/recommender.pt`，因為它是推薦系統需要的小型模型檔。如果不想上傳任何模型權重，可以移除 `.gitignore` 裡的 `!models/recommender.pt`。

## 安裝套件

用Python 3.11，2.x以下版本目前不知道會發生什麼事

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install fastapi uvicorn gradio requests pillow torch torchvision transformers
```

## 啟動後端

```powershell
python -m api.main
```

後端啟動後會初始化 SQLite 資料庫，並載入圖片辨識模型與推薦模型。

會在：

```text
http://localhost:8000/docs
```

## 啟動前端

另開一個終端機：

```powershell
python ui/app.py
```

預設 Gradio 會在：

```text
http://localhost:7860
```

## 推薦模型訓練

如果修改了食譜或食材資料，需重新產生訓練資料並訓練推薦模型：

```powershell
python data/prepare_recommender_dataset.py     
python models/recommender/train.py
```

訓練完成後會產生：

```text
models/recommender.pt
```
然後就可以開後端了(`python -m api.main`)

## 注意事項

- `data/users.db` 是本機資料庫，不會上傳。其他人 clone 專案後，啟動後端時會自動建立。
- CLIP 模型會透過 Hugging Face Transformers 載入，第一次執行可能需要下載模型，會載在自己電腦的快取裡。
