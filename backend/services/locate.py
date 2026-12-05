"""Where am I? -- MOCK implementation.

locate_text: keyword match on names and aliases (stays as the non-AI fallback later).
locate_image: returns 3 random landmarks (the CLIP module replaces this).
Response format is final: {source, candidates: [{node_id, landmark_id, name, score, ref_image}], low_confidence}.
"""
import random

from api import campus_file_url
from services.campus_store import Campus
from services.matching import rank_nodes

MAX_CANDIDATES = 3
LOW_CONFIDENCE_BELOW = 0.5
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def ref_image_url(campus: Campus, landmark_id: str | None) -> str | None:
    """URL of the first reference image of a landmark, or None."""
    if not landmark_id:
        return None
    folder = campus.pack_dir / "landmark_refs" / landmark_id
    if not folder.is_dir():
        return None
    files = sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    return campus_file_url(campus, "image", f"landmark_refs/{landmark_id}/{files[0]}") if files else None


def candidate(campus: Campus, node: dict, score: float) -> dict:
    landmark_id = node.get("landmark_id") if node.get("type") == "landmark" else None
    name = node.get("name")
    if name is None and landmark_id:
        name = campus.landmarks_by_id[landmark_id]["name"]
    return {
        "node_id": node["id"],
        "landmark_id": landmark_id,
        "name": name,
        "score": round(max(0.0, min(1.0, score)), 3),
        "ref_image": ref_image_url(campus, landmark_id),
    }


def locate_text(campus: Campus, text: str, lang: str) -> dict:
    named = [n for n in campus.nodes.values() if n.get("name")]
    ranked = rank_nodes(campus, text, named)
    # Landmarks are what people describe most often: small bonus, then re-sort.
    ranked = [(min(1.0, s + (0.05 if n["type"] == "landmark" else 0.0)), n) for s, n in ranked]
    ranked.sort(key=lambda sn: -sn[0])
    candidates = [candidate(campus, n, s) for s, n in ranked[:MAX_CANDIDATES]]
    low = not candidates or candidates[0]["score"] < LOW_CONFIDENCE_BELOW
    return {"source": "text", "candidates": candidates, "low_confidence": low}


def locate_image(campus: Campus, image_bytes: bytes) -> dict:
    """MOCK: ignores the image and picks 3 random landmarks with descending fake scores."""
    picks = random.sample(campus.landmarks, k=min(MAX_CANDIDATES, len(campus.landmarks)))
    candidates = []
    for i, lm in enumerate(picks):
        node = campus.nodes[lm["node_id"]]
        candidates.append(candidate(campus, node, 0.45 - 0.1 * i))
    return {"source": "image", "candidates": candidates, "low_confidence": True}
