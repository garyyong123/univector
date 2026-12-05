"""Campus pack import / export / validation."""
import json
import shutil

import pytest
from sqlalchemy import func, select

from db.models import Building, Campus, Facility, RouteEdge, RouteNode
from db.session import session_scope
from services import campus_pack
from services.campus_pack import PackError, campus_to_dict, export_pack, import_pack, load_pack, validate_pack


def _snapshot(slug: str) -> tuple[dict, dict]:
    with session_scope() as s:
        row = s.scalar(select(Campus).where(Campus.slug == slug))
        return campus_to_dict(s, row)


def _strip_none(obj):
    if isinstance(obj, dict):
        return {k: _strip_none(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_strip_none(v) for v in obj]
    return obj


def _counts() -> dict:
    with session_scope() as s:
        return {
            m.__tablename__: s.scalar(select(func.count()).select_from(m))
            for m in (Campus, Building, RouteNode, RouteEdge, Facility)
        }


def test_demo_mini_is_valid(campuses_dir):
    data, branding = load_pack(campuses_dir / "demo-mini")
    assert validate_pack(data, branding) == []
    assert len(data["buildings"]) == 2
    assert 20 <= len(data["nodes"]) <= 30
    assert set(data) == {"buildings", "nodes", "edges"}
    assert [n["id"] for n in data["nodes"] if n.get("is_start_point")] == ["OUT_gate"]


def test_import_creates_rows_and_facilities(app):
    counts = _counts()
    assert counts["campuses"] == 1 and counts["buildings"] == 2
    # every room / facility node with a category gets a facilities row
    data, _ = load_pack(app.config["CAMPUSES_DIR"] / "demo-mini")
    expected = sum(1 for n in data["nodes"] if n["type"] in ("room", "facility") and n.get("category"))
    assert counts["facilities"] == expected
    with session_scope() as s:
        row = s.scalar(select(Campus).where(Campus.slug == "demo-mini"))
        assert row.branding["name"]["zh"] == "UniVector 演示校园"  # utf8mb4 round-trip
        # campus info has its own columns (and is not duplicated inside branding)
        assert row.country == "Malaysia" and row.location == "Fictional test campus"
        assert row.description["en"].startswith("A tiny fictional campus")
        assert row.cover_image is None
        assert "description" not in row.branding and row.branding["highlights"][0] == "A1_1_101"
        gate = s.scalar(select(RouteNode).where(RouteNode.node_key == "OUT_gate"))
        assert gate.is_start_point is True
        canteen = s.scalar(select(Facility).join(RouteNode, Facility.node_id == RouteNode.node_id)
                           .where(RouteNode.node_key == "D6_0_canteen"))
        assert canteen.operating_hours == "Daily 07:00-21:00" and canteen.category == "canteen"
        office = s.scalar(select(Facility).join(RouteNode, Facility.node_id == RouteNode.node_id)
                          .where(RouteNode.node_key == "A1_0_G01"))
        assert office.contact == {"phone": "+60 3-0000 0001", "email": "service@demo-mini.example"}
        curved = [e for e in s.scalars(select(RouteEdge)) if e.points]
        assert len(curved) == 1 and curved[0].points == [[85, 21]]
        a1 = s.scalar(select(Building).where(Building.building_code == "A1"))
        assert a1.description["ms"].startswith("Blok pengajaran")


def test_import_export_reimport_roundtrip(app, tmp_path):
    first = _snapshot("demo-mini")
    original, original_branding = load_pack(app.config["CAMPUSES_DIR"] / "demo-mini")
    # export equals the hand-written pack (ignoring explicit nulls)
    assert _strip_none(first[0]) == _strip_none(original)
    assert first[1] == original_branding

    out = tmp_path / "exported"
    with session_scope() as s:
        export_pack(s, "demo-mini", out)
    (out / "models").mkdir()
    exported = json.loads((out / "campus.json").read_text(encoding="utf-8"))
    assert _strip_none(exported) == _strip_none(original)

    with session_scope() as s:
        import_pack(s, "demo-mini", out)
    assert _snapshot("demo-mini") == first
    assert _counts()["campuses"] == 1  # replaced, not duplicated


def test_reimport_keeps_status_and_default(app):
    with session_scope() as s:
        import_pack(s, "demo-mini", app.config["CAMPUSES_DIR"] / "demo-mini")
    with session_scope() as s:
        row = s.scalar(select(Campus).where(Campus.slug == "demo-mini"))
        assert row.status == "published" and row.is_default


def _broken_pack(tmp_path, campuses_dir, mutate, mutate_branding=None):
    target = tmp_path / "broken"
    shutil.copytree(campuses_dir / "demo-mini", target)
    data = json.loads((target / "campus.json").read_text(encoding="utf-8"))
    mutate(data)
    (target / "campus.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if mutate_branding:
        branding = json.loads((target / "branding.json").read_text(encoding="utf-8"))
        mutate_branding(branding)
        (target / "branding.json").write_text(json.dumps(branding, ensure_ascii=False), encoding="utf-8")
    return target


def _node(data, node_id):
    return next(n for n in data["nodes"] if n["id"] == node_id)


@pytest.mark.parametrize("mutate, fragment", [
    (lambda d: d["nodes"].append(dict(d["nodes"][0])), "duplicate id"),
    (lambda d: d["edges"].append({"from": "OUT_gate", "to": "nope", "kind": "walk", "length_m": 1, "accessible": True}), "unknown node 'nope'"),
    (lambda d: d.update(extra=[]), "campus.extra: unknown key"),
    (lambda d: _node(d, "OUT_j0").update(type="statue"), "type: must be one of"),
    (lambda d: _node(d, "OUT_j1").update(is_start_point=True), "starting point needs a name"),
    (lambda d: _node(d, "OUT_gate").update(is_start_point="yes"), "is_start_point: must be true or false"),
    (lambda d: _node(d, "OUT_gate").update(operating_hours="24h"), "only room / facility nodes"),
    (lambda d: _node(d, "D6_0_atm").update(contact={"fax": "123"}), "contact: must be an object"),
    (lambda d: _node(d, "D6_0_atm").update(operating_hours=""), "operating_hours: must be a non-empty string"),
    (lambda d: d["edges"][0].update(points=[[1, 2, 3]]), "points: must be a list"),
    (lambda d: d["buildings"][0].update(description={"en": "only english"}), "description: missing language 'zh'"),
    (lambda d: d["edges"].append({"from": "A1_0_c01", "to": "A1_1_c01", "kind": "walk", "length_m": 4, "accessible": True}), "different floors"),
    (lambda d: d["edges"].append({"from": "OUT_j1", "to": "A1_0_c01", "kind": "walk", "length_m": 4, "accessible": True}), "door"),
])
def test_validation_rejects_bad_packs(tmp_path, campuses_dir, mutate, fragment):
    pack = _broken_pack(tmp_path, campuses_dir, mutate)
    data, branding = load_pack(pack)
    errors = validate_pack(data, branding)
    assert any(fragment in e for e in errors), errors


@pytest.mark.parametrize("mutate_branding, fragment", [
    (lambda b: b.update(highlights=["ghost"]), "highlights: unknown node 'ghost'"),
    (lambda b: b.update(highlights=["OUT_j1"]), "has no name"),
    (lambda b: b.update(highlights="A1_1_101"), "highlights: must be a list"),
    (lambda b: b.update(cover_image="../cover.png"), "cover_image: must be an image file name"),
    (lambda b: b.update(cover_image="cover.gif"), "cover_image: must be an image file name"),
    (lambda b: b.update(description={"zh": "x"}), "description: missing language 'en'"),
])
def test_validation_rejects_bad_branding(tmp_path, campuses_dir, mutate_branding, fragment):
    pack = _broken_pack(tmp_path, campuses_dir, lambda d: None, mutate_branding)
    data, branding = load_pack(pack)
    errors = validate_pack(data, branding)
    assert any(fragment in e for e in errors), errors


def test_failed_import_leaves_nothing(app, tmp_path):
    pack = _broken_pack(tmp_path, app.config["CAMPUSES_DIR"], lambda d: d["edges"][0].update(to="ghost"))
    before = _counts()
    with pytest.raises(PackError):
        with session_scope() as s:
            import_pack(s, "new-campus", pack)
    assert _counts() == before


def test_crash_midway_rolls_back_everything(app, monkeypatch):
    """A failure after rows were inserted (and after the old campus was deleted) rolls back fully."""
    before = _counts()
    snapshot = _snapshot("demo-mini")

    def boom(*_a, **_k):
        raise RuntimeError("disk on fire")

    # fails at the facilities, i.e. after the old campus was deleted and buildings/nodes/edges were flushed
    monkeypatch.setattr(campus_pack, "_facility_row", boom)
    with pytest.raises(RuntimeError):
        with session_scope() as s:
            import_pack(s, "demo-mini", app.config["CAMPUSES_DIR"] / "demo-mini")
    with pytest.raises(RuntimeError):
        with session_scope() as s:
            import_pack(s, "brand-new", app.config["CAMPUSES_DIR"] / "demo-mini")
    assert _counts() == before
    assert _snapshot("demo-mini") == snapshot
