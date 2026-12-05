"""Every endpoint returns the format documented in CLAUDE.md; guests can navigate."""
import io
import json

import pytest
from sqlalchemy import select

from db.models import NODE_TYPES, Campus
from db.session import session_scope

from tests.contract import (
    assert_campus_summary,
    assert_destination,
    assert_error,
    assert_multilingual,
    assert_place,
    assert_route,
    assert_start,
)

PNG_1PX = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_campuses_list(client):
    body = client.get("/api/campuses").get_json()
    assert len(body) == 1
    item = body[0]
    assert_campus_summary(item)
    assert item["slug"] == "demo-mini" and item["default"] is True
    assert item["logo_url"] == "/api/campus/logo?campus=demo-mini"
    assert item["university"] == "UniVector Demo University"
    assert item["location"] == "Fictional test campus"
    assert_multilingual(item["description"])
    assert item["cover_url"] is None
    assert item["building_count"] == 2 and item["facility_count"] == 5


@pytest.mark.parametrize("q, found", [
    ("demo university", True),   # university
    ("演示校园", True),            # campus name in another language
    ("fictional", True),          # location
    ("DEMO MINI", True),          # short name, case-insensitive
    ("xiamen", False),
])
def test_campuses_search(client, q, found):
    body = client.get("/api/campuses", query_string={"q": q}).get_json()
    assert [c["slug"] for c in body] == (["demo-mini"] if found else [])


def test_campuses_admin_listing_has_status(admin_client):
    body = admin_client.get("/api/campuses?all=1").get_json()
    assert body[0]["status"] == "published"
    assert set(body[0]) - {"status"} == set(admin_client.get("/api/campuses").get_json()[0])


def test_campus_full(client):
    for url in ("/api/campus", "/api/campus?campus=demo-mini"):
        body = client.get(url).get_json()
        assert {"buildings", "nodes", "edges", "category_groups", "branding"} <= set(body)
        assert len(body["buildings"]) == 2
        assert {n["type"] for n in body["nodes"]} <= set(NODE_TYPES)
        node = body["nodes"][0]
        assert {"id", "type", "building", "floor", "x", "y"} <= set(node)
        groups = body["category_groups"]
        assert groups["canteen"] == "food_beverage" and groups["dining"] == "food_beverage"
        assert groups["toilet"] == "other" and groups["lecture_hall"] == "academic" and groups["atm"] == "facilities"
        # campus info is merged back into branding
        assert body["branding"]["country"] == "Malaysia" and body["branding"]["highlights"]


def test_campus_overview(client):
    body = client.get("/api/campus/overview?campus=demo-mini").get_json()
    assert {"university", "campus_name", "location", "description", "cover_url", "stats", "highlights",
            "start_points"} <= set(body)
    assert body["university"] == "UniVector Demo University"
    assert body["campus_name"] == "UniVector Demo Campus"
    assert_multilingual(body["description"])
    assert body["stats"] == {"buildings": 2, "facilities": 5, "indoor_buildings": 2}
    assert [p["node_id"] for p in body["highlights"]] == ["A1_1_101", "D6_0_canteen", "A1_0_G01"]
    assert [p["node_id"] for p in body["start_points"]] == ["OUT_gate"]
    for place in body["highlights"] + body["start_points"]:
        assert_place(place)
    lecture = body["highlights"][0]
    assert (lecture["building"], lecture["floor_label"], lecture["group"]) == ("A1", "1", "academic")
    assert body["start_points"][0]["building"] is None and body["start_points"][0]["floor_label"] is None


@pytest.mark.parametrize("method, url, kwargs", [
    ("get", "/api/campus?campus=nope", {}),
    ("get", "/api/campus/logo?campus=nope", {}),
    ("get", "/api/campus/overview?campus=nope", {}),
    ("get", "/api/campus/cover?campus=nope", {}),
    ("post", "/api/understand?campus=nope", {"json": {"text": "toilet"}}),
    ("post", "/api/destination?campus=nope", {"json": {"text": "toilet"}}),
    ("post", "/api/route?campus=nope", {"json": {"from": "OUT_gate", "to": "D6_0_atm"}}),
])
def test_unknown_campus(client, method, url, kwargs):
    assert_error(getattr(client, method)(url, **kwargs), 404, "unknown_campus")


@pytest.mark.parametrize("text, expected", [
    ("Take me to Lecture Hall 101", ("node", "A1_1_101")),
    ("I need a toilet", ("category", "toilet")),
    ("最近的厕所在哪", ("category", "toilet")),
    ("哪里可以吃饭", ("node", "D6_0_canteen")),  # only one canteen: a clear node match
    ("Dewan Kuliah 101", ("node", "A1_1_101")),
    ("A1", ("clarify", None)),
    ("zzzz", ("clarify", None)),
])
@pytest.mark.parametrize("path, extra", [
    ("/api/destination", {}),                         # old path, kept as an alias
    ("/api/understand", {"role": "destination"}),
    ("/api/understand", {}),                          # role defaults to destination
])
def test_destination_guest(client, text, expected, path, extra):
    r = client.post(path, json={"text": text, "lang": "en", "current_node": "OUT_gate", **extra})
    assert r.status_code == 200
    body = r.get_json()
    assert_destination(body)
    assert body["type"] == expected[0]
    if expected[0] == "node":
        assert body["node_id"] == expected[1]
    if expected[0] == "category":
        assert body["category"] == expected[1]
    if expected[0] == "clarify":
        assert body["options"]


def test_destination_no_match_offers_highlights(client):
    body = client.post("/api/understand", json={"text": "zzzz", "role": "destination"}).get_json()
    assert body["options"] == ["A1_1_101", "D6_0_canteen", "A1_0_G01"]


@pytest.mark.parametrize("text, expected", [
    ("I'm at the main gate", ("node", "OUT_gate")),
    ("我在正门", ("node", "OUT_gate")),
    ("Saya di pintu utama", ("node", "OUT_gate")),
    ("I am in Lecture Hall 101", ("node", "A1_1_101")),
    ("I'm at the D6 entrance", ("node", "D6_0_entrance")),
    ("I'm outside Block A1", ("clarify", {"A1_0_entrance_main", "A1_0_entrance_side"})),  # building -> its entrances
    ("I'm near the toilet", ("clarify", {"A1_0_toilet", "A1_1_toilet"})),                # never a category
    ("qwertyuiop", ("clarify", {"OUT_gate"})),                                           # -> common starting points
])
def test_understand_start(client, text, expected):
    r = client.post("/api/understand", json={"text": text, "lang": "en", "role": "start"})
    assert r.status_code == 200
    body = r.get_json()
    assert_start(body)
    assert body["type"] == expected[0]
    if expected[0] == "node":
        assert body["node_id"] == expected[1]
    else:
        assert set(body["options"]) == expected[1]


def test_understand_start_is_not_recorded_as_search(user_client):
    user_client.post("/api/understand", json={"text": "I'm at the main gate", "role": "start"})
    user_client.post("/api/understand", json={"text": "canteen", "role": "destination"})
    searches = user_client.get("/api/me/recent").get_json()["searches"]
    assert [s["query"] for s in searches] == ["canteen"]


def test_understand_bad_role(client):
    assert_error(client.post("/api/understand", json={"text": "gate", "role": "photo"}), 400, "bad_request")
    assert_error(client.post("/api/understand", json={"role": "start"}), 400, "bad_request")


def test_removed_endpoints_are_gone(client):
    assert_error(client.get("/api/refs"), 404, "not_found")
    assert_error(client.get("/api/dev/test_images"), 404, "not_found")
    assert_error(client.post("/api/dev/ref_upload"), 404, "not_found")


def test_destination_accessible_flag(client):
    body = client.post("/api/destination", json={"text": "I use a wheelchair, take me to the canteen"}).get_json()
    assert body["accessible"] is True


def test_destination_unknown_current_node(client):
    assert_error(client.post("/api/destination", json={"text": "toilet", "current_node": "nope"}), 404, "unknown_node")


def test_route_steps_name_buildings_and_places(client):
    body = client.post("/api/route", json={"from": "OUT_gate", "to": "D6_0_canteen", "lang": "en"}).get_json()
    first = body["steps"][0]["text_all"]
    # the walk ends at an unnamed outdoor point: it is described by the next named place ahead
    assert first["en"] == "Walk about 51 m outdoors towards D6 Entrance"
    assert first["zh"] == "沿户外步行约 51 米朝D6 餐厅入口方向"
    assert first["ms"] == "Jalan kira-kira 51 m di luar menuju Pintu Masuk D6"
    # entering a building names the building
    assert body["steps"][1]["text_all"]["en"] == "Enter Dining Hall D6"


def test_route_guest(client):
    r = client.post("/api/route", json={"from": "OUT_gate", "to": "D6_0_canteen", "accessible": False, "lang": "zh"})
    assert r.status_code == 200
    body = r.get_json()
    assert_route(body)
    assert body["node_ids"][0] == "OUT_gate" and body["node_ids"][-1] == "D6_0_canteen"
    assert body["steps"][0]["text"] == body["steps"][0]["text_all"]["zh"]


def test_route_to_category(client):
    body = client.post("/api/route", json={"from": "OUT_gate", "to_category": "toilet"}).get_json()
    assert_route(body)
    assert body["node_ids"][-1] in {"A1_0_toilet", "A1_1_toilet"}


@pytest.mark.parametrize("payload, status, code", [
    ({"from": "nope", "to": "D6_0_atm"}, 404, "unknown_node"),
    ({"from": "OUT_gate", "to": "nope"}, 404, "unknown_node"),
    ({"from": "OUT_gate", "to": "OUT_gate"}, 400, "same_node"),
    ({"from": "OUT_gate"}, 400, "bad_request"),
    ({"from": "OUT_gate", "to": "D6_0_atm", "accessible": "yes"}, 400, "bad_request"),
])
def test_route_errors(client, payload, status, code):
    assert_error(client.post("/api/route", json=payload), status, code)


def test_speech_not_ready(client):
    r = client.post("/api/speech", data={"audio": (io.BytesIO(b"abc"), "a.webm")}, content_type="multipart/form-data")
    assert_error(r, 501, "speech_not_ready")


def test_unknown_api_url_uses_error_format(client):
    assert_error(client.get("/api/does-not-exist"), 404, "not_found")
    assert_error(client.get("/api/route"), 405, "method_not_allowed")


def _cover(client, data=PNG_1PX, url="/api/dev/cover_upload?campus=demo-mini"):
    return client.post(url, data={"image": (io.BytesIO(data), "cover.png")}, content_type="multipart/form-data")


def test_cover_upload_closed_without_dev_mode(client, user_client):
    assert_error(_cover(client), 401, "login_required")
    assert_error(_cover(user_client), 403, "forbidden")


def test_cover_upload_in_dev_mode(app, client):
    app.config["DEV_MODE"] = True
    r = _cover(client)
    assert r.status_code == 201, r.get_data(as_text=True)
    assert r.get_json() == {"saved": "cover.png", "url": "/api/campus/cover?campus=demo-mini"}
    pack = app.config["CAMPUSES_DIR"] / "demo-mini"
    assert (pack / "cover.png").read_bytes() == PNG_1PX
    # the pack's branding.json is kept in step for later re-imports
    assert json.loads((pack / "branding.json").read_text(encoding="utf-8"))["cover_image"] == "cover.png"
    # served, and listed everywhere
    assert client.get("/api/campus/cover?campus=demo-mini").data == PNG_1PX
    assert client.get("/api/campus/overview").get_json()["cover_url"] == "/api/campus/cover?campus=demo-mini"
    assert client.get("/api/campuses").get_json()[0]["cover_url"] == "/api/campus/cover?campus=demo-mini"
    # and stored in MySQL
    with session_scope() as s:
        assert s.scalar(select(Campus.cover_image).where(Campus.slug == "demo-mini")) == "cover.png"


def test_cover_upload_admin_and_bad_files(admin_client):
    assert_error(_cover(admin_client, data=b"GIF89a....."), 400, "bad_image")
    r = admin_client.post("/api/dev/cover_upload", data={}, content_type="multipart/form-data")
    assert_error(r, 400, "missing_file")
    assert _cover(admin_client).status_code == 201


def test_no_cover_is_404(client):
    assert_error(client.get("/api/campus/cover"), 404, "not_found")
