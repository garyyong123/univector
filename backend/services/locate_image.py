"""Photo localisation. MOCK: returns the campus's first landmarks with fixed scores, ignores the image."""

_MOCK_SCORES = [0.82, 0.41, 0.17]


def ref_image_url(campus, landmark_id):
    """URL of the first reference screenshot for a landmark, or None if none collected yet."""
    folder = campus.refs_dir / landmark_id
    files = sorted(folder.glob("*.png")) if folder.exists() else []
    return f"/api/refs/{landmark_id}/{files[0].name}?campus={campus.id}" if files else None


def landmark_candidates(campus, scored, source):
    """Build the contract response from [(landmark_id, score), ...]."""
    cands = []
    for lid, score in sorted(scored, key=lambda t: -t[1])[:3]:
        lm = campus.landmarks[lid]
        node_id = campus.require_nodes([lm["node_id"]])[0]
        cands.append({"node_id": node_id, "name": lm["name"], "score": round(score, 3),
                      "ref_image": ref_image_url(campus, lid)})
    top = cands[0]["score"] if cands else 0.0
    return {"source": source, "low_confidence": top < 0.5, "candidates": cands}


def locate(campus, image_bytes):
    landmarks = campus.all_landmarks()
    scored = [(lm["id"], s) for lm, s in zip(landmarks, _MOCK_SCORES)]
    return landmark_candidates(campus, scored, "image")
