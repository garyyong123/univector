"""Every endpoint returns the format documented in CLAUDE.md; guests can navigate."""
import io

import pytest

from tests.contract import assert_destination, assert_error, assert_locate, assert_multilingual, assert_route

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
    assert set(item) == {"slug", "name", "short_name", "logo_url", "primary_color", "languages", "default"}
    assert item["slug"] == "demo-mini" and item["default"] is True
    assert_multilingual(item["name"])
    assert item["logo_url"] == "/api/campus/logo?campus=demo-mini"


def test_campus_full(client):
    for url in ("/api/campus", "/api/campus?campus=demo-mini"):
        body = client.get(url).get_json()
        assert {"buildings", "nodes", "edges", "landmarks", "branding"} <= set(body)
        assert len(body["buildings"]) == 2 and len(body["landmarks"]) == 3
        node = body["nodes"][0]
        assert {"id", "type", "building", "floor", "x", "y"} <= set(node)


@pytest.mark.parametrize("method, url, kwargs", [
    ("get", "/api/campus?campus=nope", {}),
    ("get", "/api/campus/logo?campus=nope", {}),
    ("get", "/api/refs?campus=nope", {}),
    ("post", "/api/locate?campus=nope", {"json": {"text": "fountain"}}),
    ("post", "/api/destination?campus=nope", {"json": {"text": "toilet"}}),
    ("post", "/api/route?campus=nope", {"json": {"from": "OUT_gate", "to": "OUT_L01"}}),
])
def test_unknown_campus(client, method, url, kwargs):
    assert_error(getattr(client, method)(url, **kwargs), 404, "unknown_campus")


def test_refs(client, app):
    folder = app.config["CAMPUSES_DIR"] / "demo-mini" / "landmark_refs" / "L01"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "0.png").write_bytes(PNG_1PX)
    body = client.get("/api/refs").get_json()
    assert body["campus"] == "demo-mini"
    l01 = next(x for x in body["landmarks"] if x["landmark_id"] == "L01")
    assert l01["images"] == ["/api/campus/images/landmark_refs/L01/0.png?campus=demo-mini"]
    assert client.get(l01["images"][0]).data == PNG_1PX
    # locate candidates now carry that ref image
    cands = client.post("/api/locate", json={"text": "red fountain"}).get_json()["candidates"]
    assert cands[0]["ref_image"].endswith("?campus=demo-mini")


def test_locate_text_guest(client):
    r = client.post("/api/locate", json={"text": "I am at the red fountain", "lang": "en"})
    assert r.status_code == 200
    body = r.get_json()
    assert_locate(body, "text")
    assert body["candidates"][0]["node_id"] == "OUT_L01"
    assert body["candidates"][0]["landmark_id"] == "L01"
    assert body["low_confidence"] is False


def test_locate_text_chinese(client):
    body = client.post("/api/locate", json={"text": "我在钟楼旁边", "lang": "zh"}).get_json()
    assert_locate(body, "text")
    assert body["candidates"][0]["node_id"] == "OUT_L02"


def test_locate_text_no_match(client):
    body = client.post("/api/locate", json={"text": "qwertyuiop", "lang": "en"}).get_json()
    assert_locate(body, "text")
    assert body["candidates"] == [] and body["low_confidence"] is True


def test_locate_image_guest(client):
    r = client.post("/api/locate", data={"image": (io.BytesIO(PNG_1PX), "photo.png")},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    body = r.get_json()
    assert_locate(body, "image")
    assert len(body["candidates"]) == 3
    assert all(c["landmark_id"] for c in body["candidates"])


def test_locate_rejects_non_image(client):
    r = client.post("/api/locate", data={"image": (io.BytesIO(b"hello"), "x.png")}, content_type="multipart/form-data")
    assert_error(r, 400, "bad_image")


def test_locate_bad_body(client):
    assert_error(client.post("/api/locate", json={"text": ""}), 400, "bad_request")
    assert_error(client.post("/api/locate", data="nope", content_type="text/plain"), 400, "bad_request")


@pytest.mark.parametrize("text, expected", [
    ("Take me to Lecture Hall 101", ("node", "A1_1_101")),
    ("I need a toilet", ("category", "toilet")),
    ("最近的厕所在哪", ("category", "toilet")),
    ("哪里可以吃饭", ("node", "D6_0_canteen")),  # only one canteen: a clear node match
    ("Dewan Kuliah 101", ("node", "A1_1_101")),
    ("A1", ("clarify", None)),
    ("zzzz", ("clarify", None)),
])
def test_destination_guest(client, text, expected):
    r = client.post("/api/destination", json={"text": text, "lang": "en", "current_node": "OUT_gate"})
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


def test_destination_accessible_flag(client):
    body = client.post("/api/destination", json={"text": "I use a wheelchair, take me to the canteen"}).get_json()
    assert body["accessible"] is True


def test_destination_unknown_current_node(client):
    assert_error(client.post("/api/destination", json={"text": "toilet", "current_node": "nope"}), 404, "unknown_node")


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
    ({"from": "nope", "to": "OUT_L01"}, 404, "unknown_node"),
    ({"from": "OUT_gate", "to": "nope"}, 404, "unknown_node"),
    ({"from": "OUT_gate", "to": "OUT_gate"}, 400, "same_node"),
    ({"from": "OUT_gate"}, 400, "bad_request"),
    ({"from": "OUT_gate", "to": "OUT_L01", "accessible": "yes"}, 400, "bad_request"),
])
def test_route_errors(client, payload, status, code):
    assert_error(client.post("/api/route", json=payload), status, code)


def test_speech_not_ready(client):
    r = client.post("/api/speech", data={"audio": (io.BytesIO(b"abc"), "a.webm")}, content_type="multipart/form-data")
    assert_error(r, 501, "speech_not_ready")


def test_unknown_api_url_uses_error_format(client):
    assert_error(client.get("/api/does-not-exist"), 404, "not_found")
    assert_error(client.get("/api/route"), 405, "method_not_allowed")


def test_dev_endpoints_closed_without_dev_mode(client, user_client):
    assert_error(client.get("/api/dev/test_images"), 401, "login_required")
    assert_error(user_client.get("/api/dev/test_images"), 403, "forbidden")


def test_dev_upload_in_dev_mode(app, client):
    app.config["DEV_MODE"] = True
    r = client.post("/api/dev/ref_upload?campus=demo-mini",
                    data={"landmark_id": "L02", "split": "test", "image": (io.BytesIO(PNG_1PX), "a.png")},
                    content_type="multipart/form-data")
    assert r.status_code == 201, r.get_data(as_text=True)
    saved = r.get_json()
    assert saved["saved"].startswith("test/L02/") and "?campus=demo-mini" in saved["url"]
    assert (app.config["CAMPUSES_DIR"] / "demo-mini" / saved["saved"]).is_file()
    listing = client.get("/api/dev/test_images").get_json()
    assert listing == [{"url": saved["url"], "landmark_id": "L02"}]
    bad = client.post("/api/dev/ref_upload", data={"landmark_id": "../../x", "split": "ref",
                                                   "image": (io.BytesIO(PNG_1PX), "a.png")},
                      content_type="multipart/form-data")
    assert_error(bad, 404, "unknown_landmark")


def test_dev_upload_sign_by_node(app, admin_client):
    r = admin_client.post("/api/dev/ref_upload",
                          data={"node_id": "A1_1_101", "split": "sign", "image": (io.BytesIO(PNG_1PX), "a.png")},
                          content_type="multipart/form-data")
    assert r.status_code == 201
    assert r.get_json()["saved"].startswith("test_signs/A1_1_101/")
