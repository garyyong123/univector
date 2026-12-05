"""Plain string matching over campus names / aliases / categories.

Used by the understand mock (destination and starting point), and kept afterwards as the
non-AI fallback when the LLM fails (every AI feature needs a fallback).
"""
import re
import unicodedata
from typing import Optional

from services.campus_store import Campus


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"\s+", " ", text).strip()


def node_terms(node: dict) -> list[str]:
    """Every searchable string of a node: names in all languages, aliases, room number."""
    terms: list[str] = []
    name = node.get("name") or {}
    terms.extend(v for v in name.values() if isinstance(v, str))
    terms.extend(a for a in (node.get("aliases") or []) if isinstance(a, str))
    if node.get("room_number"):
        terms.append(str(node["room_number"]))
    return [normalize(t) for t in terms if t and t.strip()]


def term_score(query: str, term: str) -> float:
    """1.0 exact; 0.8 term inside query (e.g. "near the fountain"); 0.6 query inside term."""
    if not query or not term:
        return 0.0
    if query == term:
        return 1.0
    if len(term) >= 2 and term in query:
        return 0.8
    if len(query) >= 2 and query in term:
        return 0.6
    return 0.0


def score_node(query: str, node: dict) -> float:
    q = normalize(query)
    return max((term_score(q, t) for t in node_terms(node)), default=0.0)


def building_terms(building: dict) -> list[str]:
    name = building.get("name") or {}
    terms = [v for v in name.values() if isinstance(v, str)] + [building["id"]]
    return [normalize(t) for t in terms if t and t.strip()]


def rank_places(
    campus: Campus,
    query: str,
    exclude: Optional[str] = None,
    prefer_start_points: bool = False,
) -> list[tuple[float, dict]]:
    """Rank named nodes for a free-text place description, best first.

    Besides node names / aliases, a building name or id ("Block A1", "D6") matches that building's
    named entrances (slightly below an exact node match). With prefer_start_points, common starting
    points get a small bonus (used for "where am I?").
    """
    q = normalize(query)
    scores: dict[str, float] = {}
    for n in campus.nodes.values():
        if n.get("name") and n["id"] != exclude:
            s = score_node(q, n)
            if s > 0:
                scores[n["id"]] = s
    for b in campus.buildings:
        # only "the query names this building" (exact / part of its name), not "the name appears in a longer query"
        s = max((x for x in (term_score(q, t) for t in building_terms(b)) if x in (1.0, 0.6)), default=0.0)
        if not s:
            continue
        for n in campus.nodes.values():
            if n.get("building") == b["id"] and n["type"] == "entrance" and n.get("name") and n["id"] != exclude:
                scores[n["id"]] = max(scores.get(n["id"], 0.0), round(s * 0.95, 3))
    if prefer_start_points:
        for nid in scores:
            if campus.nodes[nid].get("is_start_point"):
                scores[nid] = min(1.0, scores[nid] + 0.05)
    order = {nid: i for i, nid in enumerate(campus.nodes)}
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], order[kv[0]]))
    return [(s, campus.nodes[nid]) for nid, s in ranked]


def campus_categories(campus: Campus) -> set[str]:
    return {n["category"] for n in campus.nodes.values() if n.get("category")}
