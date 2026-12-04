"""LLM-backed text understanding. MOCK: simple keyword matching, no model calls yet.

Works on any campus pack: matching uses node names/aliases from the requested campus,
and every node_id returned is checked against its campus.json (campus.require_nodes).
"""
from services.locate_image import landmark_candidates

ACCESSIBLE_WORDS = ["wheelchair", "轮椅", "can't use stairs", "cannot use stairs", "不能走楼梯", "不能爬楼梯",
                    "injur", "受伤", "trolley", "推车", "kerusi roda", "cedera", "troli", "tak boleh naik tangga"]
CATEGORY_WORDS = {"toilet": ["toilet", "厕所", "洗手间", "卫生间", "tandas", "restroom", "washroom"]}
DESTINATION_TYPES = ("room", "facility", "landmark")

CLARIFY_QUESTION = {"zh": "你想去哪里？请选择一个地点。",
                    "en": "Where would you like to go? Please pick a place.",
                    "ms": "Ke mana anda mahu pergi? Sila pilih satu tempat."}


def _alias_hit(node, text):
    t = text.lower()
    words = list(node.get("aliases", [])) + list(node["name"].values())
    return any(w and w.lower() in t for w in words)


def locate_from_text(campus, text, lang):
    """MOCK: landmarks whose aliases/name appear in the text score high."""
    scored = []
    for lm in campus.all_landmarks():
        hit = _alias_hit(campus.get_node(lm["node_id"]), text)
        scored.append((lm["id"], 0.9 if hit else 0.2))
    return landmark_candidates(campus, scored, "text")


def parse_destination(campus, text, lang, current_node=None):
    t = text.lower()
    accessible = any(w in t for w in ACCESSIBLE_WORDS)

    for category, words in CATEGORY_WORDS.items():
        if any(w in t for w in words) and campus.nodes_by_category(category):
            return {"type": "category", "category": category, "accessible": accessible}

    for node in campus.all_nodes():
        if node["type"] in DESTINATION_TYPES and _alias_hit(node, text):
            campus.require_nodes([node["id"]])
            return {"type": "node", "node_id": node["id"], "accessible": accessible}

    # No match: offer the first few named destinations of this campus.
    options = [n["id"] for n in campus.all_nodes() if n["type"] in ("room", "facility")][:3]
    return {"type": "clarify", "question": CLARIFY_QUESTION,
            "options": campus.require_nodes(options), "accessible": accessible}
