"""Where do you want to go? -- MOCK implementation (string matching).

The LLM module replaces resolve_destination(); this matcher stays as its non-AI fallback.
Any node it returns is an existing node id of the campus (AI may only pick from candidates).
"""
from services.campus_store import Campus
from services.matching import campus_categories, normalize, rank_nodes
from services.text import all_langs

# Words that mean "I need a step-free route".
ACCESSIBLE_KEYWORDS = (
    "wheelchair", "accessible", "no stairs", "can't climb", "cannot climb", "can't use stairs",
    "crutches", "injured", "injury", "trolley", "stroller", "pram", "luggage",
    "轮椅", "无障碍", "不能走楼梯", "不能爬楼梯", "受伤", "拐杖", "推车", "行李",
    "kerusi roda", "tidak boleh naik tangga", "cedera", "troli", "bagasi", "mesra oku",
)

# Extra words for common categories (the category key itself always matches too).
CATEGORY_WORDS = {
    "toilet": ("toilet", "restroom", "washroom", "bathroom", "厕所", "洗手间", "卫生间", "tandas"),
    "canteen": ("canteen", "food", "eat", "lunch", "食堂", "饭堂", "吃饭", "kantin", "makan"),
    "atm": ("atm", "cash", "取钱", "取款", "wang tunai"),
    "library": ("library", "图书馆", "perpustakaan"),
    "lecture_hall": ("lecture hall", "讲堂", "dewan kuliah"),
    "office": ("office", "办公室", "pejabat"),
    "lab": ("lab", "laboratory", "实验室", "电脑室", "makmal"),
    "clinic": ("clinic", "doctor", "诊所", "医务室", "klinik"),
    "parcel": ("parcel", "包裹", "快递", "bungkusan"),
    "prayer_room": ("prayer room", "surau", "祈祷室"),
}

CLARIFY_WHICH = {"zh": "你指的是哪一个？", "en": "Which one do you mean?", "ms": "Yang mana satu anda maksudkan?"}
CLARIFY_WHERE = {
    "zh": "没找到这个地方。你想去下面哪里？",
    "en": "I couldn't find that place. Where would you like to go?",
    "ms": "Tempat itu tidak dijumpai. Ke mana anda mahu pergi?",
}


def wants_accessible(text: str) -> bool:
    t = normalize(text)
    return any(k in t for k in ACCESSIBLE_KEYWORDS)


def match_category(campus: Campus, text: str) -> str | None:
    t = normalize(text)
    for cat in sorted(campus_categories(campus)):
        words = {cat, cat.replace("_", " "), *CATEGORY_WORDS.get(cat, ())}
        if any(w and w in t for w in words):
            return cat
    return None


def resolve_destination(campus: Campus, text: str, lang: str, current_node: str | None) -> dict:
    accessible = wants_accessible(text)
    named = [n for n in campus.nodes.values() if n.get("name") and n["id"] != current_node]
    ranked = rank_nodes(campus, text, named)

    # 1) one clearly best named place
    if ranked and ranked[0][0] >= 0.8 and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]):
        return {"type": "node", "node_id": ranked[0][1]["id"], "accessible": accessible}
    # 2) a category ("nearest toilet")
    category = match_category(campus, text)
    if category:
        return {"type": "category", "category": category, "accessible": accessible}
    # 3) several possible places: ask which one
    if ranked:
        return {
            "type": "clarify",
            "question": dict(CLARIFY_WHICH),
            "options": [n["id"] for _, n in ranked[:3]],
            "accessible": accessible,
        }
    # 4) nothing matched: offer a few landmarks
    return {
        "type": "clarify",
        "question": all_langs(lambda l: CLARIFY_WHERE[l]),
        "options": [lm["node_id"] for lm in campus.landmarks[:3]],
        "accessible": accessible,
    }
