"""Plain string matching over campus names / aliases / categories.

Used by the locate and destination mocks, and kept afterwards as the non-AI fallback
when the LLM / CLIP modules fail (every AI feature needs a fallback).
"""
import re
import unicodedata
from typing import Iterable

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


def rank_nodes(campus: Campus, query: str, nodes: Iterable[dict]) -> list[tuple[float, dict]]:
    """(score, node) pairs with score > 0, best first; ties keep campus order."""
    scored = [(score_node(query, n), n) for n in nodes]
    scored = [(s, n) for s, n in scored if s > 0]
    scored.sort(key=lambda sn: -sn[0])
    return scored


def campus_categories(campus: Campus) -> set[str]:
    return {n["category"] for n in campus.nodes.values() if n.get("category")}
