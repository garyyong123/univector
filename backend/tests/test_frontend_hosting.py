"""Flask serves the built frontend pages (frontend/dist) without hiding the API's JSON errors."""
import pytest

from tests.contract import assert_error


@pytest.fixture
def dist(app, tmp_path):
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    for page in ("index", "campus", "map", "admin"):
        (folder / f"{page}.html").write_text(f"<!doctype html><title>{page}</title>", encoding="utf-8")
    (folder / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    app.config["FRONTEND_DIST"] = folder
    return folder


def test_pages_served(client, dist):
    assert b"<title>index</title>" in client.get("/").data
    for page in ("index", "campus", "map", "admin"):
        r = client.get(f"/{page}.html")
        assert r.status_code == 200 and f"<title>{page}</title>".encode() in r.data
    assert client.get("/assets/app.js").data == b"console.log(1)"


def test_only_known_pages(client, dist):
    (dist / "secret.html").write_text("no", encoding="utf-8")
    assert client.get("/secret.html").status_code == 404
    assert client.get("/assets/../index.html").status_code == 404


def test_api_errors_unchanged(client, dist):
    assert_error(client.get("/api/does-not-exist"), 404, "not_found")
    assert_error(client.get("/api/route"), 405, "method_not_allowed")


def test_without_build_root_is_api_info(client, app, tmp_path):
    app.config["FRONTEND_DIST"] = tmp_path / "missing"
    assert client.get("/").get_json()["health"] == "/api/health"
    assert client.get("/campus.html").status_code == 404
