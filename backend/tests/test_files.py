"""File endpoints serve only pack files and reject path traversal."""
import pytest

from tests.contract import assert_error


def test_logo(client):
    r = client.get("/api/campus/logo?campus=demo-mini")
    assert r.status_code == 200 and r.data.startswith(b"\x89PNG")


@pytest.mark.parametrize("url", [
    "/api/campus/images/../branding.json",
    "/api/campus/images/landmark_refs/../../branding.json",
    "/api/campus/images/landmark_refs/..%2F..%2Fbranding.json",
    "/api/campus/images/landmark_refs/%2e%2e/%2e%2e/campus.json",
    "/api/campus/images/..\\campus.json",
    "/api/campus/models/../campus.json",
    "/api/campus/models/..%2Fcampus.json",
    "/api/campus/models/sub/x.glb",
])
def test_traversal_rejected(client, url):
    r = client.get(url)
    assert r.status_code in (400, 404)
    assert r.get_json()["error"]["code"] in ("bad_path", "not_found")
    assert b"buildings" not in r.data and b"primary_color" not in r.data


def test_wrong_folder_or_type_rejected(client):
    assert_error(client.get("/api/campus/images/campus.json"), 400, "bad_path")
    assert_error(client.get("/api/campus/images/models/x.png"), 400, "bad_path")
    assert_error(client.get("/api/campus/models/logo.png"), 400, "bad_path")


def test_missing_file_404(client):
    assert_error(client.get("/api/campus/images/landmark_refs/L01/none.png"), 404, "not_found")
    assert_error(client.get("/api/campus/models/A1.glb"), 404, "not_found")


def test_model_served(client, app):
    models = app.config["CAMPUSES_DIR"] / "demo-mini" / "models"
    (models / "tree.glb").write_bytes(b"glTF\x02\x00\x00\x00")
    r = client.get("/api/campus/models/tree.glb?campus=demo-mini")
    assert r.status_code == 200 and r.data.startswith(b"glTF")
