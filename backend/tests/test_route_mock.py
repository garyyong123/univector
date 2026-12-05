"""Route mock: accessible mode avoids steps and stairs."""
from tests.contract import assert_error, assert_route


def _route(client, accessible):
    r = client.post("/api/route", json={"from": "OUT_gate", "to": "A1_1_101", "accessible": accessible, "lang": "en"})
    assert r.status_code == 200, r.get_data(as_text=True)
    body = r.get_json()
    assert_route(body)
    return body


def test_default_route_uses_stepped_main_entrance_and_stairs(client):
    body = _route(client, False)
    assert "A1_0_entrance_main" in body["node_ids"]
    assert "stairs" in [s["kind"] for s in body["segments"]]


def test_accessible_route_uses_ramp_and_lift(client):
    body = _route(client, True)
    assert "A1_0_entrance_side" in body["node_ids"]
    assert "A1_0_entrance_main" not in body["node_ids"]
    kinds = [s["kind"] for s in body["segments"]]
    assert "lift" in kinds and "stairs" not in kinds
    lift = next(s for s in body["segments"] if s["kind"] == "lift")
    assert (lift["floor"], lift["to_floor"], lift["building"]) == (0, 1, "A1")
    assert body["accessible"] is True


def test_steps_describe_segments(client):
    body = _route(client, True)
    door = next(s for s in body["steps"] if s["kind"] == "door")
    assert door["text_all"]["en"].startswith("Enter Block A1")
    assert "ramp" in door["text_all"]["en"]
    assert body["steps"][-1]["text_all"]["en"].endswith("arrive at Lecture Hall 101")
    assert body["eta_s"] == round(body["length_m"] / 1.2)


def test_no_accessible_path(client, app):
    # Remove the lift: floor 1 is then reachable only by stairs.
    campus = app.extensions["campus_store"].get_campus("demo-mini")
    for nid in ("A1_0_lift", "A1_1_lift"):
        campus.adj[nid] = [(n, e) for n, e in campus.adj[nid] if e["kind"] != "lift"]
    assert_error(client.post("/api/route", json={"from": "OUT_gate", "to": "A1_1_101", "accessible": True}),
                 404, "no_accessible_path")
