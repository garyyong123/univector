"""Light-weight response-shape checks that mirror the API contract in CLAUDE.md."""
LANGS = {"zh", "en", "ms"}


def assert_error(resp, status: int, code: str) -> None:
    assert resp.status_code == status, resp.get_data(as_text=True)
    body = resp.get_json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def assert_multilingual(obj) -> None:
    assert isinstance(obj, dict) and obj, obj
    assert set(obj) <= LANGS
    assert all(isinstance(v, str) for v in obj.values())


def assert_locate(body: dict, source: str) -> None:
    assert set(body) == {"source", "candidates", "low_confidence"}
    assert body["source"] == source
    assert isinstance(body["low_confidence"], bool)
    cands = body["candidates"]
    assert isinstance(cands, list) and len(cands) <= 3
    scores = [c["score"] for c in cands]
    assert scores == sorted(scores, reverse=True)
    for c in cands:
        assert set(c) == {"node_id", "landmark_id", "name", "score", "ref_image"}
        assert isinstance(c["node_id"], str)
        assert c["landmark_id"] is None or isinstance(c["landmark_id"], str)
        assert_multilingual(c["name"])
        assert 0 <= c["score"] <= 1
        assert c["ref_image"] is None or ("?campus=" in c["ref_image"])


def assert_destination(body: dict) -> None:
    assert body["type"] in {"node", "category", "clarify"}
    assert isinstance(body["accessible"], bool)
    if body["type"] == "node":
        assert set(body) == {"type", "node_id", "accessible"}
    elif body["type"] == "category":
        assert set(body) == {"type", "category", "accessible"}
    else:
        assert set(body) == {"type", "question", "options", "accessible"}
        assert_multilingual(body["question"])
        assert all(isinstance(o, str) for o in body["options"])


def assert_route(body: dict) -> None:
    assert {"node_ids", "length_m", "eta_s", "accessible", "segments", "steps"} <= set(body)
    assert isinstance(body["node_ids"], list) and len(body["node_ids"]) >= 2
    assert isinstance(body["length_m"], (int, float)) and body["length_m"] > 0
    assert isinstance(body["eta_s"], int) and body["eta_s"] > 0
    assert isinstance(body["accessible"], bool)
    for seg in body["segments"]:
        assert set(seg) == {"kind", "building", "floor", "to_floor", "node_ids", "length_m"}
        assert seg["kind"] in {"walk", "stairs", "lift", "door"}
        assert isinstance(seg["floor"], int)
    for step in body["steps"]:
        assert set(step) == {"text", "text_all", "node_id", "building", "floor", "kind"}
        assert isinstance(step["text"], str) and step["text"]
        assert set(step["text_all"]) == LANGS
    assert len(body["steps"]) == len(body["segments"])
