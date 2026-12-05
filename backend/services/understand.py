"""Understand free text about places -- MOCK implementation (string matching).

role="destination": where do you want to go?  -> a node, a category, or a clarifying question.
role="start":       where are you now?         -> a node or a clarifying question (never a category).

The starting point is always chosen by the user (search, a click on a building, a common starting
point, or a sentence like "I'm at the library entrance"); there is no GPS and the app never pretends
there is one.

Prompt 6 replaces understand() with an LLM; this matcher stays as its non-AI fallback.
Every node it returns is an existing node id of the campus (AI may only pick from candidates).
"""
import re

from services.campus_store import Campus
from services.matching import campus_categories, normalize, rank_places
from services.text import all_langs

ROLES = ("destination", "start")
MAX_OPTIONS = 3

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
    "cafe": ("cafe", "café", "coffee", "咖啡", "kopi"),
    "atm": ("atm", "cash", "取钱", "取款", "wang tunai"),
    "library": ("library", "图书馆", "perpustakaan"),
    "lecture_hall": ("lecture hall", "讲堂", "dewan kuliah"),
    "office": ("office", "办公室", "pejabat"),
    "lab": ("lab", "laboratory", "实验室", "电脑室", "makmal"),
    "clinic": ("clinic", "doctor", "诊所", "医务室", "klinik"),
    "parcel": ("parcel", "包裹", "快递", "bungkusan"),
    "prayer_room": ("prayer room", "surau", "祈祷室"),
    "bus_stop": ("bus stop", "bus", "巴士站", "公交", "hentian bas"),
    "parking": ("car park", "parking", "停车场", "tempat letak kereta"),
}

# "I'm at ...", "我在...", "saya di ..." -- stripped before matching a starting point.
START_PREFIX = re.compile(
    r"^(i am|i'm|im|i’m)\s+(now\s+)?(at|in|near|beside|next to|outside|inside|by)\s+(the\s+)?"
    r"|^(我(现在)?(在|位于|站在))"
    r"|^(saya\s+(sekarang\s+)?(di|berada di|dekat))\s+",
    re.IGNORECASE,
)
START_SUFFIX = re.compile(r"(旁边|附近|门口|这里|这边)$")

CLARIFY_WHICH = {"zh": "你指的是哪一个？", "en": "Which one do you mean?", "ms": "Yang mana satu anda maksudkan?"}
CLARIFY_WHERE = {
    "zh": "没找到这个地方。你想去下面哪里？",
    "en": "I couldn't find that place. Where would you like to go?",
    "ms": "Tempat itu tidak dijumpai. Ke mana anda mahu pergi?",
}
CLARIFY_START = {
    "zh": "没认出你在哪。请从常用起点中选一个，或在地图上点一栋建筑。",
    "en": "I couldn't tell where you are. Pick a common starting point, or click a building on the map.",
    "ms": "Lokasi anda tidak dikenal pasti. Pilih titik mula biasa, atau klik bangunan pada peta.",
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


def _clear_winner(ranked: list[tuple[float, dict]]) -> dict | None:
    """The one clearly best match (score >= 0.8 and better than the runner-up), else None."""
    if ranked and ranked[0][0] >= 0.8 and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]):
        return ranked[0][1]
    return None


def _fallback_options(campus: Campus, ids: list[str], exclude: str | None) -> list[str]:
    """Nodes to offer when nothing matched: the given list, else the first named rooms / facilities."""
    options = [i for i in ids if i != exclude]
    if not options:
        options = [n["id"] for n in campus.nodes.values()
                   if n.get("name") and n["type"] in ("room", "facility") and n["id"] != exclude]
    return options[:MAX_OPTIONS]


def resolve_destination(campus: Campus, text: str, lang: str, current_node: str | None) -> dict:
    accessible = wants_accessible(text)
    ranked = rank_places(campus, text, exclude=current_node)

    # 1) one clearly best named place
    best = _clear_winner(ranked)
    if best is not None:
        return {"type": "node", "node_id": best["id"], "accessible": accessible}
    # 2) a category ("nearest toilet")
    category = match_category(campus, text)
    if category:
        return {"type": "category", "category": category, "accessible": accessible}
    # 3) several possible places: ask which one
    if ranked:
        return {
            "type": "clarify",
            "question": dict(CLARIFY_WHICH),
            "options": [n["id"] for _, n in ranked[:MAX_OPTIONS]],
            "accessible": accessible,
        }
    # 4) nothing matched: offer the campus's popular destinations
    return {
        "type": "clarify",
        "question": all_langs(lambda l: CLARIFY_WHERE[l]),
        "options": _fallback_options(campus, campus.highlight_ids, current_node),
        "accessible": accessible,
    }


def strip_start_phrase(text: str) -> str:
    """'I'm at the library entrance' -> 'library entrance'; '我在图书馆门口' -> '图书馆'."""
    t = normalize(text)
    t = START_PREFIX.sub("", t).strip()
    t = START_SUFFIX.sub("", t).strip()
    return t or normalize(text)


def resolve_start(campus: Campus, text: str, lang: str) -> dict:
    accessible = wants_accessible(text)
    ranked = rank_places(campus, strip_start_phrase(text), prefer_start_points=True)

    best = _clear_winner(ranked)
    if best is not None:
        return {"type": "node", "node_id": best["id"], "accessible": accessible}
    if ranked:
        return {
            "type": "clarify",
            "question": dict(CLARIFY_WHICH),
            "options": [n["id"] for _, n in ranked[:MAX_OPTIONS]],
            "accessible": accessible,
        }
    # nothing matched: offer the common starting points
    return {
        "type": "clarify",
        "question": all_langs(lambda l: CLARIFY_START[l]),
        "options": _fallback_options(campus, campus.start_point_ids, None),
        "accessible": accessible,
    }


def understand(campus: Campus, text: str, lang: str, role: str, current_node: str | None) -> dict:
    """Entry point of POST /api/understand (and the old /api/destination alias)."""
    if role == "start":
        return resolve_start(campus, text, lang)
    return resolve_destination(campus, text, lang, current_node)
