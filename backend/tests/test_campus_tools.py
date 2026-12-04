"""Tests for the campus-pack tools: generator, validator, generated packs.

Run from backend/: python -m unittest discover tests
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from tools.generate_campus import SPECS_DIR, generate  # noqa: E402
from tools.validate_campus import check_campus, load_pack, validate_pack  # noqa: E402

GENERATED = ("xmum-demo", "sample-uni")


class GeneratorTest(unittest.TestCase):
    def test_every_spec_generates_a_valid_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            for spec in sorted(SPECS_DIR.glob("*.yaml")):
                generate(spec.stem, campuses_dir=tmp)
                self.assertEqual(validate_pack(spec.stem, campuses_dir=tmp), [], spec.stem)

    def test_deterministic_and_matches_committed_pack(self):
        """Re-running the generator reproduces the committed campus.json byte for byte."""
        with tempfile.TemporaryDirectory() as tmp:
            for cid in GENERATED:
                generate(cid, campuses_dir=tmp)
                fresh = (Path(tmp) / cid / "campus.json").read_bytes()
                committed = (BACKEND / "campuses" / cid / "campus.json").read_bytes()
                self.assertEqual(fresh, committed, f"{cid}: re-run generate_campus.py and commit")


class GeneratedPackTest(unittest.TestCase):
    def setUp(self):
        _, self.campus, self.branding = load_pack("xmum-demo")
        self.nodes = {n["id"]: n for n in self.campus["nodes"]}
        self.edges = {frozenset((e["from"], e["to"])): e for e in self.campus["edges"]}

    def test_size(self):
        self.assertTrue(300 <= len(self.campus["nodes"]) <= 600)
        self.assertEqual(len(self.campus["landmarks"]), 20)

    def test_demo_nodes(self):
        self.assertEqual(self.nodes["B1_1_109"]["category"], "parcel")
        self.assertEqual(self.nodes["D6_0_entrance_main"]["category"], "canteen")
        ramp = [e for k, e in self.edges.items() if "B1_0_entrance_side_ramp" in k and e["kind"] == "door"]
        steps = [e for k, e in self.edges.items() if "B1_0_entrance_main" in k and e["kind"] == "door"]
        self.assertTrue(ramp[0]["accessible"])
        self.assertFalse(steps[0]["accessible"])

    def test_a3_skips_floors_4_to_6(self):
        e = self.edges[frozenset(("A3_3_stairs", "A3_7_stairs"))]
        self.assertEqual((e["kind"], e["length_m"]), ("stairs", 32.0))
        self.assertIn(frozenset(("A3_3_lift", "A3_7_lift")), self.edges)

    def test_duplicate_facility_names_are_qualified(self):
        names = [n["name"]["en"] for n in self.campus["nodes"] if n["building"] and n["type"] != "junction"]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("IT Office (A3 · Level 1)", names)

    def test_sample_uni_is_english_and_malay(self):
        _, campus, branding = load_pack("sample-uni")
        self.assertEqual(branding["languages"], ["en", "ms"])
        self.assertEqual(len(campus["landmarks"]), 10)
        self.assertEqual([b["id"] for b in campus["buildings"] if b["has_indoor"]], ["MB"])


class ValidatorCatchesErrorsTest(unittest.TestCase):
    """Break a valid pack in one way at a time and check the validator notices."""

    def setUp(self):
        _, self.campus, _ = load_pack("xmum-demo")

    def broken(self, mutate):
        c = copy.deepcopy(self.campus)
        mutate(c)
        return "\n".join(check_campus(c))

    def edge(self, c, a, b):
        return next(e for e in c["edges"] if {e["from"], e["to"]} == {a, b})

    def test_ramp_with_steps_breaks_accessible_mode(self):
        out = self.broken(lambda c: self.edge(c, "B1_0_entrance_side_ramp", next(
            e["to"] if e["from"] == "B1_0_entrance_side_ramp" else e["from"] for e in c["edges"]
            if e["kind"] == "door" and "B1_0_entrance_side_ramp" in (e["from"], e["to"]))).update(accessible=False))
        self.assertIn("B1_1_109", out)

    def test_wrong_length(self):
        self.assertIn("length_m", self.broken(lambda c: self.edge(c, "B1_1_c01", "B1_1_c02").update(length_m=99)))

    def test_moved_lift(self):
        self.assertIn("same (x, y)", self.broken(lambda c: next(
            n for n in c["nodes"] if n["id"] == "B1_2_lift").update(x=230.5)))

    def test_floor_change_by_walk_edge(self):
        out = self.broken(lambda c: c["edges"].append(
            {"from": "B1_1_c01", "to": "B1_2_c02", "length_m": 10.0, "kind": "walk", "accessible": True}))
        self.assertIn("floor change", out)

    def test_disconnected_and_missing_language(self):
        def mutate(c):
            c["nodes"].append({"id": "X", "type": "outdoor", "name": {"en": "x"}, "aliases": [],
                               "building": None, "floor": 0, "x": 1, "y": 1, "category": None, "landmark_id": None})
        out = self.broken(mutate)
        self.assertIn("not connected", out)
        self.assertIn("node X: name needs zh, en and ms", out)

    def test_bad_landmark_and_duplicate_edge(self):
        def mutate(c):
            c["landmarks"][0]["node_id"] = "B1_1_109"
            c["edges"].append(dict(c["edges"][0]))
        out = self.broken(mutate)
        self.assertIn("type=landmark", out)
        self.assertIn("duplicate edge", out)


if __name__ == "__main__":
    unittest.main()
