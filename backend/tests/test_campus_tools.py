"""Campus pack generator / validator (backend/tools): determinism, valid output, caught errors."""
import copy
import json

import pytest

from db.session import session_scope
from services.campus_pack import import_pack
from tools.generate_campus import CampusBuilder, SpecError, generate, load_spec
from tools.validate_campus import check_campus, validate_pack


@pytest.fixture(scope="module")
def packs(tmp_path_factory):
    """Both bundled specs generated once into a temporary campuses folder."""
    out = tmp_path_factory.mktemp("campuses")
    for cid in ("xmum-demo", "sample-uni"):
        generate(cid, campuses_dir=out)
    return out


def load(packs, cid):
    with open(packs / cid / "campus.json", encoding="utf-8") as f:
        campus = json.load(f)
    with open(packs / cid / "branding.json", encoding="utf-8") as f:
        branding = json.load(f)
    return campus, branding


@pytest.mark.parametrize("cid", ["xmum-demo", "sample-uni"])
def test_generated_packs_pass_the_validator(packs, cid):
    errors, warnings, _ = validate_pack(cid, campuses_dir=packs)
    assert errors == []
    assert warnings == []


def test_generator_is_deterministic(packs, tmp_path):
    generate("sample-uni", campuses_dir=tmp_path)
    for name in ("campus.json", "branding.json", "campus_summary.md"):
        assert (tmp_path / "sample-uni" / name).read_bytes() == (packs / "sample-uni" / name).read_bytes()


def test_xmum_demo_shape(packs):
    campus, branding = load(packs, "xmum-demo")
    nodes = {n["id"]: n for n in campus["nodes"]}
    assert 300 <= len(nodes) <= 600
    starts = [n for n in nodes.values() if n.get("is_start_point")]
    assert len(starts) == 5 and all(n["building"] is None for n in starts)
    assert len(branding["highlights"]) == 6
    assert any(e.get("points") for e in campus["edges"])  # curved garden paths
    doors = {e["from"]: e for e in campus["edges"] if e["kind"] == "door"}
    assert doors["B1_0_entrance_main"]["accessible"] is False
    assert doors["B1_0_entrance_side_ramp"]["accessible"] is True
    # A3 skips floors 4-6: stairs cost 8 m per floor crossed
    stairs_3_7 = [e for e in campus["edges"] if {e["from"], e["to"]} == {"A3_3_stairs", "A3_7_stairs"}]
    assert stairs_3_7[0]["length_m"] == 32


def test_sample_uni_has_only_its_languages(packs):
    campus, branding = load(packs, "sample-uni")
    assert branding["languages"] == ["en", "ms"]
    assert all(set(n["name"]) == {"en", "ms"} for n in campus["nodes"] if n.get("name"))
    assert sum(1 for n in campus["nodes"] if n.get("is_start_point")) == 3


def test_generated_pack_imports(app, packs):
    with session_scope() as s:
        import_pack(s, "xmum-demo", packs / "xmum-demo")


@pytest.mark.parametrize("mutate, fragment", [
    (lambda c: c["edges"].append(dict(c["edges"][0])), "[1] "),
    (lambda c: c["edges"].append({**c["edges"][0], "to": "nope"}), "missing endpoint"),
    (lambda c: c["nodes"].append({**c["nodes"][0], "id": "OUT_lonely", "x": 500}), "not connected"),
    (lambda c: [e.update(accessible=False) for e in c["edges"] if e["kind"] == "door"], "[3]"),
    (lambda c: next(n for n in c["nodes"] if n["type"] == "lift" and n["floor"] == 2).update(x=0), "[5]"),
    (lambda c: next(e for e in c["edges"] if e["kind"] == "walk").update(length_m=999), "[6]"),
    (lambda c: next(n for n in c["nodes"] if n["type"] == "room").update(is_start_point=True), "[7]"),
    (lambda c: next(n for n in c["nodes"] if n.get("name")).update(name={"en": "Only English"}), "[8]"),
    (lambda c: next(e for e in c["edges"] if e["kind"] == "door").update(kind="walk"), "[4]"),
])
def test_validator_catches_errors(packs, mutate, fragment):
    campus, branding = load(packs, "sample-uni")
    mutate(campus)
    errors, _ = check_campus(campus, branding)
    assert any(fragment in e for e in errors), errors


def test_validator_warns_about_unknown_categories(packs):
    campus, branding = load(packs, "sample-uni")
    campus["nodes"][0]["category"] = "spaceport"
    errors, warnings = check_campus(campus, branding)
    assert errors == [] and any("spaceport" in w for w in warnings)


def test_spec_errors_are_reported():
    spec = load_spec("sample-uni")
    overlap = copy.deepcopy(spec)
    overlap["buildings"][1]["rect"] = [80, 25, 140, 58]  # LIB pushed into the Main Building
    with pytest.raises(SpecError, match="apart"):
        CampusBuilder(overlap).build()
    missing = copy.deepcopy(spec)
    missing["buildings"][0]["name"] = {"en": "Main Building"}  # no Malay
    with pytest.raises(SpecError, match="'ms'"):
        CampusBuilder(missing).build()
