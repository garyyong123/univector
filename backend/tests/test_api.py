"""Smoke tests for the skeleton. Run from backend/: python -m unittest discover tests

Tests target the bundled sample pack (demo-mini) explicitly via ?campus=.
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

import config  # noqa: E402
from app import create_app  # noqa: E402
from services import campus_store  # noqa: E402
from tools.validate_campus import validate_pack  # noqa: E402

CAMPUS = "demo-mini"
Q = f"?campus={CAMPUS}"


class CampusDataTest(unittest.TestCase):
    def test_pack_is_valid(self):
        self.assertEqual(validate_pack(CAMPUS), [])

    def test_new_pack_needs_no_code_change(self):
        """Copying a pack folder is enough for it to be served."""
        with tempfile.TemporaryDirectory() as tmp:
            src = BACKEND / "campuses" / CAMPUS
            shutil.copytree(src, Path(tmp) / CAMPUS)
            shutil.copytree(src, Path(tmp) / "copy-pack")
            b = Path(tmp) / "copy-pack" / "branding.json"
            branding = json.loads(b.read_text(encoding="utf-8"))
            branding["short_name"] = "Copy"
            b.write_text(json.dumps(branding), encoding="utf-8")
            client = create_app(campuses_dir=tmp).test_client()
            listed = {c["id"]: c for c in client.get("/api/campuses").get_json()}
            self.assertEqual(listed["copy-pack"]["short_name"], "Copy")
            self.assertFalse(listed["copy-pack"]["default"])  # a new pack is not the default
            self.assertEqual(client.get("/api/campus?campus=copy-pack").status_code, 200)


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        self.campus = campus_store.get_campus(CAMPUS)

    def test_campuses(self):
        campuses = self.client.get("/api/campuses").get_json()
        self.assertIn(CAMPUS, [c["id"] for c in campuses])
        # Exactly one pack is the default, and it is the CAMPUS_ID pack.
        self.assertEqual([c["id"] for c in campuses if c["default"]], [config.CAMPUS_ID])

    def test_campus_with_branding(self):
        r = self.client.get("/api/campus" + Q)
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertIn("branding", body)
        self.assertTrue(body["buildings"])
        with self.client.get("/api/campus/logo" + Q) as logo:
            self.assertEqual(logo.status_code, 200)

    def test_unknown_campus(self):
        for method, path in (("get", "/api/campus"), ("get", "/api/campus/logo"), ("post", "/api/route"),
                             ("post", "/api/locate"), ("post", "/api/destination"), ("post", "/api/speech"),
                             ("get", "/api/refs/X/0.png"), ("get", "/api/dev/test_images")):
            r = getattr(self.client, method)(path + "?campus=nope", json={})
            self.assertEqual((r.status_code, r.get_json()["code"]), (404, "unknown_campus"), path)

    def test_locate_text_and_image(self):
        lm = self.campus.all_landmarks()[0]
        alias = lm["aliases"][0]
        body = self.client.post("/api/locate" + Q, json={"text": f"near the {alias}", "lang": "en"}).get_json()
        self.assertEqual(body["source"], "text")
        self.assertEqual(body["candidates"][0]["node_id"], lm["node_id"])
        r = self.client.post("/api/locate" + Q, data={"image": (io.BytesIO(b"fake"), "x.jpg")},
                             content_type="multipart/form-data")
        body = r.get_json()
        self.assertEqual(body["source"], "image")
        for c in body["candidates"]:  # <img src> URLs must carry the campus
            self.assertTrue(c["ref_image"] is None or c["ref_image"].endswith(Q))
        self.assertTrue(all(self.campus.has_node(c["node_id"]) for c in body["candidates"]))

    def test_destination(self):
        post = lambda t: self.client.post("/api/destination" + Q, json={"text": t, "lang": "zh"}).get_json()
        room = next(n for n in self.campus.all_nodes() if n["type"] == "room" and n["aliases"])
        self.assertEqual(post(f"我要去{room['aliases'][0]}")["node_id"], room["id"])
        d = post("I need a toilet, I'm in a wheelchair")
        self.assertEqual((d["type"], d["category"], d["accessible"]), ("category", "toilet", True))
        d = post("hmm")
        self.assertEqual(d["type"], "clarify")
        self.assertTrue(all(self.campus.has_node(o) for o in d["options"]))

    def test_route_between_any_nodes(self):
        nodes = self.campus.all_nodes()
        src, dst = nodes[0]["id"], nodes[-1]["id"]
        for body in ({"from": src, "to": dst, "accessible": False, "lang": "zh"},
                     {"from": src, "to": dst, "accessible": True, "lang": "en"},
                     {"from": src, "to_category": "toilet", "lang": "ms"}):
            r = self.client.post("/api/route" + Q, json=body)
            self.assertEqual(r.status_code, 200, r.get_json())
            route = r.get_json()
            self.assertEqual(route["node_ids"][0], src)
            self.assertEqual(route["node_ids"][-1], route["to"])
            self.assertTrue(all(self.campus.has_node(n) for n in route["node_ids"]))
            if body.get("accessible"):
                self.assertNotIn("stairs", [s["kind"] for s in route["segments"]])
            self.assertTrue(route["steps"])

    def test_route_unknown_node(self):
        r = self.client.post("/api/route" + Q, json={"from": "NOPE", "to": "NOPE2"})
        self.assertEqual((r.status_code, r.get_json()["code"]), (404, "unknown_node"))

    def test_speech(self):
        r = self.client.post("/api/speech" + Q, data={"audio": (io.BytesIO(b"fake"), "a.webm")},
                             content_type="multipart/form-data")
        self.assertIn("text", r.get_json())


if __name__ == "__main__":
    unittest.main()
