"""Users, roles, sessions, lockout, personal data."""
from sqlalchemy import select

from db.models import RecentActivity, RecentSearch, User
from db.session import session_scope
from tests.conftest import PASSWORD, login, make_user
from tests.contract import assert_error


def register(client, username="bob", email="bob@example.com", password=PASSWORD, **extra):
    return client.post("/api/auth/register", json={"username": username, "email": email, "password": password, **extra})


def test_register_always_creates_normal_user(client):
    r = register(client, role="admin")
    assert r.status_code == 201
    assert r.get_json()["role"] == "user"
    with session_scope() as s:
        assert s.scalar(select(User.role).where(User.username == "bob")) == "user"
    # registering logs you in
    assert client.get("/api/auth/me").get_json()["username"] == "bob"


def test_register_validation_and_duplicates(client):
    assert_error(register(client, username="x"), 400, "invalid_username")
    assert_error(register(client, email="nope"), 400, "invalid_email")
    assert_error(register(client, password="short"), 400, "weak_password")
    assert register(client).status_code == 201
    assert_error(register(client, email="other@example.com"), 409, "username_taken")
    assert_error(register(client, username="bob2"), 409, "email_taken")


def test_no_plaintext_passwords(client):
    register(client)
    with session_scope() as s:
        for user in s.scalars(select(User)):
            assert PASSWORD not in user.password_hash
            assert user.password_hash.startswith(("scrypt:", "pbkdf2:"))


def test_login_logout_me(client):
    make_user("carol")
    assert_error(client.get("/api/auth/me"), 401, "login_required")
    r = login(client, "carol")
    assert r.get_json() == {"user_id": r.get_json()["user_id"], "username": "carol", "role": "user"}
    cookie = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert_error(client.get("/api/auth/me"), 401, "login_required")


def test_wrong_password(client):
    make_user("dave")
    assert_error(login(client, "dave", "wrong-password"), 401, "invalid_credentials")
    assert_error(login(client, "nobody", "wrong-password"), 401, "invalid_credentials")


def test_lockout_after_five_failures(client):
    make_user("erin")
    for _ in range(5):
        assert_error(login(client, "erin", "bad-password"), 401, "invalid_credentials")
    # locked: even the right password is refused for 5 minutes
    assert_error(login(client, "erin"), 429, "too_many_attempts")
    # a different username from the same IP is not affected
    make_user("frank")
    assert login(client, "frank").status_code == 200


def test_lockout_expires(client, app):
    make_user("gina")
    limiter = app.extensions["login_limiter"]
    for _ in range(5):
        login(client, "gina", "bad-password")
    assert limiter.seconds_locked("gina", "127.0.0.1") > 0
    limiter._locked_until.clear()  # simulate 5 minutes passing
    assert login(client, "gina").status_code == 200


def test_admin_endpoints_permissions(client, user_client, admin_client):
    assert_error(client.get("/api/admin/campuses"), 401, "login_required")
    assert_error(user_client.get("/api/admin/campuses"), 403, "forbidden")
    body = admin_client.get("/api/admin/campuses").get_json()
    assert body[0]["slug"] == "demo-mini" and body[0]["counts"]["buildings"] == 2


def test_admin_sees_drafts(app, admin_client, user_client, client):
    from services.campus_pack import import_pack

    with session_scope() as s:
        import_pack(s, "demo-draft", app.config["CAMPUSES_DIR"] / "demo-mini")  # draft
    assert [c["slug"] for c in client.get("/api/campuses?all=1").get_json()] == ["demo-mini"]
    assert [c["slug"] for c in user_client.get("/api/campuses?all=1").get_json()] == ["demo-mini"]
    listing = admin_client.get("/api/campuses?all=1").get_json()
    assert {c["slug"]: c["status"] for c in listing} == {"demo-draft": "draft", "demo-mini": "published"}
    assert_error(client.get("/api/campus?campus=demo-draft"), 404, "unknown_campus")
    assert admin_client.get("/api/campus?campus=demo-draft").status_code == 200
    assert len(admin_client.get("/api/admin/campuses").get_json()) == 2


def test_guest_cannot_use_me(client):
    for url in ("/api/me/settings", "/api/me/favourites", "/api/me/recent"):
        assert_error(client.get(url), 401, "login_required")
    assert_error(client.put("/api/me/settings", json={"theme": "light"}), 401, "login_required")
    assert_error(client.post("/api/me/favourites", json={"building": "A1"}), 401, "login_required")
    assert_error(client.delete("/api/me/favourites/1"), 401, "login_required")


def test_settings(user_client):
    assert user_client.get("/api/me/settings").get_json() == {"theme": "dark", "language": None, "accessible_default": False}
    r = user_client.put("/api/me/settings", json={"language": "ms", "accessible_default": True})
    assert r.get_json() == {"theme": "dark", "language": "ms", "accessible_default": True}
    assert_error(user_client.put("/api/me/settings", json={"theme": "neon"}), 400, "bad_request")


def test_favourites(user_client, app):
    r = user_client.post("/api/me/favourites", json={"node_id": "A1_1_101"})
    assert r.status_code == 201
    fav = r.get_json()
    assert fav["type"] == "facility" and fav["node_id"] == "A1_1_101" and fav["building"] == "A1"
    assert user_client.post("/api/me/favourites", json={"node_id": "A1_1_101"}).status_code == 200  # no duplicate
    assert user_client.post("/api/me/favourites", json={"building": "D6"}).status_code == 201
    assert len(user_client.get("/api/me/favourites").get_json()) == 2
    assert_error(user_client.post("/api/me/favourites", json={"node_id": "OUT_j1"}), 404, "unknown_node")
    # someone else cannot delete it
    make_user("mallory")
    other = app.test_client()
    login(other, "mallory")
    assert_error(other.delete(f"/api/me/favourites/{fav['favourite_id']}"), 404, "not_found")
    assert user_client.delete(f"/api/me/favourites/{fav['favourite_id']}").status_code == 200
    assert len(user_client.get("/api/me/favourites").get_json()) == 1


def test_recent_is_recorded_only_for_logged_in_users(client, user_client):
    client.post("/api/destination", json={"text": "toilet"})
    client.post("/api/route", json={"from": "OUT_gate", "to": "A1_1_101"})
    with session_scope() as s:
        assert s.scalar(select(RecentSearch)) is None and s.scalar(select(RecentActivity)) is None

    user_client.post("/api/destination", json={"text": "Lecture Hall 101"})
    user_client.post("/api/route", json={"from": "OUT_gate", "to": "A1_1_101"})
    recent = user_client.get("/api/me/recent").get_json()
    assert recent["searches"][0]["query"] == "Lecture Hall 101"
    act = recent["activity"][0]
    assert act["building"] == "A1" and act["node_id"] == "A1_1_101" and act["name"]["en"] == "Lecture Hall 101"
