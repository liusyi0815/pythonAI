# models/recommender/ingredients.py
"""
食材名稱處理：把「馬鈴薯 300克[食材]」拆成名稱與份量，並統一同義名稱。

訓練資料、推薦模型與食材符合度都用這裡的函式，三邊的食材名稱才會一致。
recipes.json 保留原始寫法，畫面上仍會顯示份量。
"""
import re
from fractions import Fraction
from math import ceil

# 標準名稱 → 視為相同食材的其他寫法
ALIASES = {
    # 蛋、奶
    "雞蛋": ["蛋", "雞蛋液", "蛋液", "溫泉蛋", "滷蛋", "茶葉蛋", "水煮蛋",
             "蒸蛋", "煎蛋", "荷包蛋", "太陽蛋", "溏心蛋", "炒蛋"],
    "鹹蛋": ["茶香鹹鴨蛋", "鹹鴨蛋", "鹹蛋黃"],
    "牛奶": ["鮮奶"],
    "起司": ["起司片", "起士", "起士片", "乳酪", "乳酪絲", "起司絲"],
    "奶油": ["無鹽奶油"],
    "優格": ["希臘式優格"],
    # 肉、海鮮
    "豬肉片": ["肉片", "梅花豬肉片"],
    "豬肉絲": ["肉絲"],
    "牛肉片": ["牛肉絲"],
    "豬絞肉": ["絞肉"],
    "雞胸肉": ["雞胸", "雞胸肉絲"],
    "雞腿肉": ["雞腿", "雞腿排", "去骨雞腿肉", "去骨雞腿排"],
    "烏骨雞": ["烏骨雞切塊"],
    "雞骨": ["剩下的雞骨", "雞頭"],
    "香腸": ["香腸切碎"],
    "魚肉": ["魚", "魚片"],
    "鯖魚罐頭": ["茄汁鯖魚罐頭"],
    "蝦": ["蝦子", "蝦仁", "鮮蝦"],
    "章魚": ["章魚乾"],
    "鱸魚": ["鱸魚片"],
    "鮭魚": ["鮭魚片"],
    "蛤蜊": ["蛤蠣", "蛤仔"],
    # 菇、豆製品
    "香菇": ["乾香菇", "香菇乾"],
    "洋菇": ["蘑菇"],
    "豆干": ["豆乾"],
    "腐竹": ["乾腐竹"],
    "豆皮": ["豆包", "生豆包"],
    "毛豆": ["毛豆仁"],
    "鷹嘴豆": ["雪蓮子"],
    "豆芽菜": ["豆芽", "綠豆芽"],
    # 蔬果
    "番茄": ["大番茄", "蕃茄", "牛番茄", "小番茄", "聖女番茄"],
    "洋蔥": ["大洋蔥", "中洋蔥", "洋蔥末", "洋蔥絲"],
    "紅蘿蔔": ["胡蘿蔔", "大紅蘿蔔", "澳洲紅蘿蔔", "紅蘿蔔絲", "紅蘿蔔丁"],
    "南瓜": ["小南瓜"],
    "馬鈴薯": ["薯", "洋芋", "土豆"],
    "花椰菜": ["綠花椰菜", "青花菜"],
    "蘆筍": ["綠蘆筍", "青蘆筍"],
    "竹筍": ["甜筍"],
    "櫛瓜": ["節瓜"],
    "苦瓜": ["山苦瓜"],
    "甜椒": ["彩椒", "紅彩椒", "黃彩椒", "紅椒", "黃椒", "青椒"],
    "芹菜": ["西洋芹", "西芹"],
    "芥菜": ["刈菜", "長年菜"],
    "黑木耳": ["木耳"],
    "青菜": ["蔬菜"],
    "菠菜": ["波菜"],                                   # 常見錯字
    "蔥": ["青蔥", "青蔥末", "蔥花", "蔥末", "蔥段"],
    "蒜頭": ["蒜", "大蒜", "蒜仁", "蒜末", "蒜泥", "蒜瓣", "蒜頭切末"],
    "蒜苗": ["青蒜", "青蒜蒜白", "青蒜蒜綠"],
    "薑": ["老薑", "嫩薑", "薑片", "薑末", "薑絲", "冷凍薑片切絲"],
    "辣椒": ["辣椒絲", "辣椒碎"],
    "檸檬": ["檸檬汁"],
    "鳳梨": ["鳯梨", "超市切片鳯梨"],
    "酪梨": ["牛油果"],
    "玉米": ["甜玉米", "玉米粒"],
    "草莓": ["冷凍草莓"],
    "藍莓": ["冷凍藍莓"],
    # 主食
    "白飯": ["米飯", "飯", "隔夜白飯"],
    "麵條": ["麵", "統一好勁道家常麵條", "統一好勁道月見雞蛋風味麵"],
    "米粉": ["新竹米粉"],
    "吐司": ["厚片吐司", "吐司框"],
    "糯米": ["長糯米", "圓糯米"],
    "湯圓": ["小湯圓"],
    "潤餅皮": ["春捲皮"],
    "黑芝麻": ["黑芝麻粉"],
    "燕麥": ["燕麥片"],
    "海帶": ["海帶片", "昆布"],
    "海苔": ["海苔片", "海苔絲", "壽司海苔", "紫菜"],
    "包子": ["大小包子"],
    "塔皮": ["現成塔皮"],
    "Pita餅": ["好市多Pita餅"],
    "蛋餅粉": ["水手牌粉漿蛋餅粉"],
    "咖哩塊": ["素食咖哩塊", "咖哩"],
    "叻沙醬": ["小磨坊-南洋叻沙醬"],
    "豆漿": ["統一陽光無加糖高纖豆漿", "無糖豆漿"],
    "胡麻醬": ["陶板屋原粒胡麻醬"],
    "麵粉": ["中筋麵粉", "低筋麵粉"],
    "咖啡": ["瓜地馬拉咖啡", "瓜地馬拉的薇薇特南果咖啡"],
    "巧克力": ["融化巧克力"],
    "火鍋料": ["剩下的火鍋料", "火鍋剩菜"],
    "鳳梨酒果渣": ["鳳梨發酵酒果渣"],
}

# 細項 → 統稱。有「雞胸肉」就能做需要「雞肉」的菜；
# 只輸入「雞肉」時，也視為符合需要「雞胸肉」的菜。
PARENTS = {
    "雞胸肉": "雞肉", "雞腿肉": "雞肉", "雞里肌肉": "雞肉", "雞翅": "雞肉",
    "雞絞肉": "雞肉", "烏骨雞": "雞肉",
    "豬肉片": "豬肉", "豬肉絲": "豬肉", "豬絞肉": "豬肉", "梅花肉": "豬肉",
    "夾心肉": "豬肉", "五花肉": "豬肉", "排骨": "豬肉",
    "牛肉片": "牛肉", "牛絞肉": "牛肉",
    "鮪魚罐頭": "鮪魚", "鯖魚罐頭": "鯖魚",
    "鱸魚": "魚肉", "鮭魚": "魚肉",
    "黃豆芽": "豆芽菜",
    "板豆腐": "豆腐", "嫩豆腐": "豆腐",
    "香菇": "菇類", "洋菇": "菇類", "金針菇": "菇類", "鴻禧菇": "菇類",
    "雪白菇": "菇類", "猴頭菇": "菇類", "蟲草菇": "菇類",
    "杏鮑菇": "菇類",
    "青江菜": "青菜", "小白菜": "青菜", "菠菜": "青菜", "大陸妹": "青菜",
    "塔菇菜": "青菜", "芥菜": "青菜", "茼蒿": "青菜",
    "蘿蔓菜": "生菜",
    "陽春麵": "麵條", "烏龍麵": "麵條", "義大利麵": "麵條",
    "米": "白飯",
    "吐司": "麵包",
    "蛋黃": "雞蛋",
}

# 調味料與廚房常備品：不計入符合度，也不當成模型的輸入。
# 蔥、薑、蒜、辣椒是生鮮，仍算食材。
SEASONINGS = {
    "水", "冷水", "熱水", "高湯",
    "鹽", "鹽巴", "玫瑰鹽", "喜馬拉亞岩鹽", "胡椒鹽",
    "糖", "砂糖", "細白砂", "二砂", "冰糖", "棕糖", "椰子糖", "蜂蜜",
    "油", "食用油", "植物油", "橄欖油", "葡萄籽油", "苦茶油", "豬油", "雞油",
    "香油", "麻油", "白麻油", "芝麻油", "花椒油", "辣油", "油蔥",
    "醬油", "薄鹽醬油", "醬油膏", "醬油-豆油伯", "生抽", "蠔油", "魚露",
    "味全日式和風醬油露鰹魚露", "味醂",
    "醋", "白醋", "烏醋", "糯米醋", "蘋果醋",
    "米酒", "料理米酒", "白酒", "福州特釀青紅",
    "胡椒", "胡椒粉", "白胡椒", "白胡椒粉", "黑胡椒", "黑胡椒粉", "黑胡椒粒",
    "粗黑胡椒粒", "現磨黑胡椒", "五香粉", "蒜粉",
    "味精", "味素", "雞粉", "雞精", "雞湯塊", "康寶排骨湯塊", "柴魚粉", "昆布粉",
    "康寶職人風味鰹魚口味", "鮮味炒手", "百勝廚",
    "太白粉", "玉米粉", "地瓜粉", "澱粉", "泡打粉",
    "番茄醬", "甜辣醬", "豆瓣醬", "辣豆瓣醬", "XO醬", "烤肉醬", "蜜汁烤肉醬",
    "日式燒肉醬", "貝里斯辣醬", "Alioli蒜味美乃滋", "美乃滋", "羅望子醬",
    "紅糟", "樸活紅麴釀", "梅粉", "味噌", "咖哩粉", "迷迭香",
    "月桂葉", "八角", "丁香", "山奈", "甘草", "桂皮", "陳皮", "草果", "白芷", "蒔蘿",
}

# 爬蟲留下的雜訊，不是食材
NOISE = {"", "調味料", "濃湯食材", "德國", "你家冰箱有的東西", "任何你喜歡的配料", "配料"}

# 一個名稱其實是兩種食材
COMBINED = {"紅白蘿蔔": ["紅蘿蔔", "白蘿蔔"], "番茄炒蛋": ["番茄", "雞蛋"]}

_UNITS = "顆個片條根把包盒罐支隻塊朵瓣份碗杯匙克斤兩匹尾株枚綑捆張串粒"
_AMOUNT = re.compile(
    r"\s*[\d½¼¾].*$"                                            # 雞蛋 3顆、雞蛋3顆
    r"|\s+(?:[一二兩三四五六七八九十半數各約]|少許|適量|適當|些許|根據|裝飾|隨意).*$"
    rf"|(?:[一二兩三四五六七八九十半數]+[{_UNITS}]|少許|適量|些許)$"  # 雞蛋兩顆
)
_CANONICAL = {alias: name for name, aliases in ALIASES.items() for alias in aliases}


def split_amount(text: str) -> tuple[str, str]:
    """拆開名稱與份量：'馬鈴薯 300克[食材]' → ('馬鈴薯', '300克')"""
    text = re.sub(r"\[.*$", "", str(text)).replace("]", "")   # [調味料] 之類的備註
    text = text.replace("XO 醬", "XO醬").strip()
    found = _AMOUNT.search(text)
    name = text[:found.start()] if found else text
    amount = found.group().strip() if found else ""
    name = re.sub(r"[（(].*?[）)]", "", name)                  # （乾或新鮮）之類的說明
    if amount in {"約", "一", "各"}:                           # 原始資料缺了數量
        amount = ""
    return name.strip(" :："), amount


# ── 份量換算 ──
_CHINESE_NUMBERS = {"半": Fraction(1, 2), "兩": 2} | {
    char: value for value, char in enumerate("一二三四五六七八九十", start=1)
}
_FRACTION_CHARS = {"½": Fraction(1, 2), "¼": Fraction(1, 4), "¾": Fraction(3, 4)}
_NUMBER = re.compile(
    r"\d+\s*/\s*\d+|\d+(?:\.\d+)?|[½¼¾]"
    r"|(?:(?<=^)|(?<=^[約各]))[半一二兩三四五六七八九十]"      # 國字只看開頭：一大匙、各兩顆
)
_UNIT = re.compile(r"\s*(?:[~～-]\s*[\d./]+\s*)?([A-Za-z]+|[大中小]?[\u4e00-\u9fff])")
_WEIGHTS = {"克", "g", "毫", "ml", "cc", ""}             # 只寫數字的（水 200）也當成克或毫升
_LARGE_WEIGHTS = {"公", "kg", "磅", "斤"}
_COUNTABLE = set("顆個片條根把包盒罐支隻塊朵瓣副尾株枚綑捆張串粒")
_NICE_FRACTIONS = [Fraction(1, 8), Fraction(1, 4), Fraction(1, 3), Fraction(1, 2),
                   Fraction(2, 3), Fraction(3, 4), Fraction(1)]


def _to_number(text: str) -> Fraction:
    if text in _FRACTION_CHARS:
        return _FRACTION_CHARS[text]
    if text in _CHINESE_NUMBERS:
        return Fraction(_CHINESE_NUMBERS[text])
    return Fraction(text.replace(" ", ""))


def _format_number(value: Fraction, unit: str, whole: bool) -> str:
    unit = unit.lower()
    if value == 0:
        return "0"
    if unit in _LARGE_WEIGHTS:
        return f"{float(value):.2f}".rstrip("0").rstrip(".")
    if unit in _WEIGHTS:
        return str(round(value)) if value >= 10 else f"{float(value):.1f}".removesuffix(".0")
    if whole and unit[-1] in _COUNTABLE:
        return str(ceil(value))
    if value < 1:                                        # 量匙好量的分數：1/3小匙、3/4顆
        return str(min(_NICE_FRACTIONS, key=lambda nice: abs(nice - value)))
    return f"{float(value):.1f}".removesuffix(".0")


def scale_amount(amount: str, factor: Fraction, whole: bool = False) -> str:
    """
    依倍數換算份量：('1.5大匙', 2) → '3大匙'；「適量」「少許」沒有數字，維持原樣。
    whole=True 用在買菜清單：雞蛋、洋蔥這類整顆買的無條件進位。
    """
    if factor == 1 and not whole:
        return amount

    def scale_one(text: str) -> str:
        def replace(found: re.Match) -> str:
            unit = _UNIT.match(text, found.end())
            if unit:
                unit_text = unit.group(1)
            else:                                        # 冬瓜 半 → 指半個；水 200 → 指毫升
                unit_text = "個" if found.group() in _CHINESE_NUMBERS else ""
            return _format_number(_to_number(found.group()) * factor, unit_text, whole)
        return _NUMBER.sub(replace, text)

    return " + ".join(scale_one(part) for part in amount.split(" + "))


def scale_ingredient(text: str, factor: Fraction) -> str:
    """換算食譜裡的一行食材，名稱與備註不變：'雞腿 1公斤[食材]' → '雞腿 2公斤[食材]'"""
    body, bracket, note = text.partition("[")
    found = _AMOUNT.search(body)
    if not found or not split_amount(text)[1]:
        return text
    spaces = found.group()[:len(found.group()) - len(found.group().lstrip())]
    return body[:found.start()] + spaces + scale_amount(found.group().strip(), factor) + bracket + note


def has_scalable_amount(items: list[str]) -> bool:
    """有沒有任何一項寫了可以換算的數量。"""
    return any(_NUMBER.search(split_amount(item)[1]) for item in items)


_SIMPLE_AMOUNT = re.compile(rf"^約?\s*({_NUMBER.pattern})\s*([A-Za-z]+|[\u4e00-\u9fff]+)$")
_SAME_UNITS = {"g": ("克", 1), "公克": ("克", 1), "公斤": ("克", 1000), "kg": ("克", 1000),
               "cc": ("毫升", 1), "ml": ("毫升", 1)}


def total_amount(parts: list[tuple[str, Fraction]]) -> str:
    """
    週菜單的買菜總量：[('1顆', 1/2), ('1顆', 1/2)] → '1顆'。
    單位相同才相加，加總後才進位；不能相加的用「 + 」相連。
    """
    totals: dict[str, Fraction] = {}
    others = []
    for amount, factor in parts:
        for piece in filter(None, amount.split(" + ")):
            found = _SIMPLE_AMOUNT.match(piece)
            if found:
                unit, scale = _SAME_UNITS.get(found.group(2).lower(), (found.group(2), 1))
                totals[unit] = totals.get(unit, 0) + _to_number(found.group(1)) * factor * scale
            else:
                others.append(scale_amount(piece, factor, whole=True))
    result = [
        _format_number(value, _UNIT.match(unit).group(1), whole=True) + unit
        for unit, value in totals.items()
    ]
    return " + ".join(result + list(dict.fromkeys(others)))


# ── 使用者輸入 ──
_AMOUNT_WORD = re.compile(
    rf"^(?:[約各]?[\d½¼¾]|[約各]?[一二兩三四五六七八九十半數]+[{_UNITS}公毫大小]"
    rf"|(?:[{_UNITS}]|公克|公斤|毫升|大匙|小匙|茶匙|湯匙|cc|ml|kg|g)$"
    r"|少許|適量|適當|些許|隨意)", re.I)


def split_ingredients(text: str) -> list[str]:
    """
    拆開使用者輸入的食材。頓號、逗號、分號、換行都可以；只用空白隔開也看得懂，
    但「雞蛋 6顆」的份量會留在同一項。
    """
    result = []
    for chunk in re.split(r"[,，、;；。+＋\r\n\t]+", text or ""):
        words: list[str] = []
        for word in re.sub(r"\b(XO|Pita)\s+", r"\1", chunk, flags=re.I).split():
            if words and _AMOUNT_WORD.match(word):
                words[-1] += f" {word}"
            else:
                words.append(word)
        result += words
    return list(dict.fromkeys(result))


def parse_ingredients(text: str) -> list[str]:
    """
    轉成標準食材名稱。通常只有一個；「薑片、蒜末、辣椒」會拆成三個，
    「米酒或水」這種擇一的寫法取第一個。
    """
    name, _ = split_amount(text)
    if name in COMBINED:
        return list(COMBINED[name])
    result = []
    for part in re.split(r"[、,，]", name):
        part = re.split(r"\s*/\s*|或", part)[0].strip()
        part = _CANONICAL.get(part, part)
        if part not in NOISE and part not in result:
            result.append(part)
    return result


def main_ingredients(items: list[str]) -> list[str]:
    """清單裡的主要食材：標準名稱、去重複、不含調味料。"""
    result = []
    for item in items:
        for name in parse_ingredients(item):
            if name not in SEASONINGS and name not in result:
                result.append(name)
    return result


def is_covered(needed: str, owned: list[str]) -> bool:
    """已有的食材能不能滿足食譜需要的這一項（兩邊都是標準名稱）。"""
    return any(
        needed == have
        or PARENTS.get(have) == needed
        or PARENTS.get(needed) == have
        for have in owned
    )


def match_ratio(required: list[str], owned: list[str]) -> float:
    """食材符合度：主要食材中已經有的比例，調味料不計。"""
    needed = main_ingredients(required)
    if not needed:
        return 1.0
    have = main_ingredients(owned)
    return round(sum(is_covered(n, have) for n in needed) / len(needed), 2)


def usage_ratio(owned: list[str], recipe_items: list[str]) -> float:
    """現有食材用掉的比例：避免只用一顆蛋的菜永遠排第一，剩下的食材沒人用。"""
    have = main_ingredients(owned)
    if not have:
        return 0.0
    used = main_ingredients(recipe_items)
    return round(sum(is_covered(item, used) for item in have) / len(have), 2)


def missing_ingredients(required: list[str], owned: list[str]) -> list[dict]:
    """買菜清單：還缺的主要食材與份量。同一種食材只列一次，份量以「+」相連。"""
    have = main_ingredients(owned)
    missing: dict[tuple, dict] = {}
    for item in required:
        names = parse_ingredients(item)
        lacking = [
            name for name in names
            if name not in SEASONINGS and not is_covered(name, have)
        ]
        if not lacking:
            continue
        text, amount = split_amount(item)
        entry = missing.setdefault(tuple(lacking), {
            "name": text if len(names) == 1 else "、".join(lacking),
            "amount": "",
        })
        if amount:
            entry["amount"] = f"{entry['amount']} + {amount}" if entry["amount"] else amount
    return list(missing.values())


def required_seasonings(required: list[str]) -> list[str]:
    """這道菜用到的調味料（不含水），提醒使用者確認家裡有沒有。"""
    result = []
    for item in required:
        for name in parse_ingredients(item):
            if name in SEASONINGS and name not in {"水", "冷水", "熱水"} and name not in result:
                result.append(name)
    return result
