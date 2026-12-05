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


CAMPUS_SUMMARY_KEYS = {
    "slug", "name", "short_name", "logo_url", "primary_color", "languages", "default",
    "university", "location", "description", "cover_url", "building_count", "facility_count",
}
PLACE_KEYS = {"node_id", "name", "type", "category", "group", "building", "building_name", "floor", "floor_label"}
GROUPS = {"academic", "administration", "library", "accommodation", "food_beverage", "facilities", "transport", "other"}


def assert_campus_summary(item: dict) -> None:
    assert set(item) == CAMPUS_SUMMARY_KEYS
    assert_multilingual(item["name"])
    assert item["description"] is None or isinstance(item["description"], dict)
    assert item["cover_url"] is None or "?campus=" in item["cover_url"]
    assert isinstance(item["building_count"], int) and isinstance(item["facility_count"], int)


def assert_place(place: dict) -> None:
    assert set(place) == PLACE_KEYS
    assert isinstance(place["node_id"], str)
    assert_multilingual(place["name"])
    assert place["group"] is None or place["group"] in GROUPS
    assert isinstance(place["floor"], int)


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


def assert_start(body: dict) -> None:
    """role=start answers only node or clarify."""
    assert body["type"] in {"node", "clarify"}
    assert_destination(body)
