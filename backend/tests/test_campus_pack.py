"""Campus pack import / export / validation."""
import json
import shutil

import pytest
from sqlalchemy import func, select

from db.models import Building, Campus, Facility, Landmark, RouteEdge, RouteNode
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
            for m in (Campus, Building, RouteNode, RouteEdge, Landmark, Facility)
        }


def test_demo_mini_is_valid(campuses_dir):
    data, branding = load_pack(campuses_dir / "demo-mini")
    assert validate_pack(data, branding) == []
    assert len(data["buildings"]) == 2
    assert 20 <= len(data["nodes"]) <= 30
    assert len(data["landmarks"]) == 3


def test_import_creates_rows_and_facilities(app):
    counts = _counts()
    assert counts["campuses"] == 1 and counts["buildings"] == 2 and counts["landmarks"] == 3
    # every room / facility node with a category gets a facilities row
    data, _ = load_pack(app.config["CAMPUSES_DIR"] / "demo-mini")
    expected = sum(1 for n in data["nodes"] if n["type"] in ("room", "facility") and n.get("category"))
    assert counts["facilities"] == expected
    with session_scope() as s:
        row = s.scalar(select(Campus).where(Campus.slug == "demo-mini"))
        assert row.branding["name"]["zh"] == "UniVector 演示校园"  # utf8mb4 round-trip


def test_import_export_reimport_roundtrip(app, tmp_path):
    first = _snapshot("demo-mini")
    original, original_branding = load_pack(app.config["CAMPUSES_DIR"] / "demo-mini")
    # export equals the hand-written pack (ignoring explicit nulls)
    assert _strip_none(first[0]) == _strip_none(original)
    assert first[1] == original_branding

    out = tmp_path / "exported"
    with session_scope() as s:
        export_pack(s, "demo-mini", out)
    for name in ("landmark_refs", "models"):
        (out / name).mkdir()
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


def _broken_pack(tmp_path, campuses_dir, mutate):
    target = tmp_path / "broken"
    shutil.copytree(campuses_dir / "demo-mini", target)
    data = json.loads((target / "campus.json").read_text(encoding="utf-8"))
    mutate(data)
    (target / "campus.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return target


@pytest.mark.parametrize("mutate, fragment", [
    (lambda d: d["nodes"].append(dict(d["nodes"][0])), "duplicate id"),
    (lambda d: d["edges"].append({"from": "OUT_gate", "to": "nope", "kind": "walk", "length_m": 1, "accessible": True}), "unknown node 'nope'"),
    (lambda d: d["landmarks"][0].update(node_id="ghost"), "unknown node 'ghost'"),
    (lambda d: d["edges"].append({"from": "A1_0_c01", "to": "A1_1_c01", "kind": "walk", "length_m": 4, "accessible": True}), "different floors"),
    (lambda d: d["edges"].append({"from": "OUT_j1", "to": "A1_0_c01", "kind": "walk", "length_m": 4, "accessible": True}), "door"),
])
def test_validation_rejects_bad_packs(tmp_path, campuses_dir, mutate, fragment):
    pack = _broken_pack(tmp_path, campuses_dir, mutate)
    data, branding = load_pack(pack)
    errors = validate_pack(data, branding)
    assert any(fragment in e for e in errors), errors


def test_failed_import_leaves_nothing(app, tmp_path):
    pack = _broken_pack(tmp_path, app.config["CAMPUSES_DIR"], lambda d: d["landmarks"][0].update(node_id="ghost"))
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

    # fails at the landmarks, i.e. after the old campus was deleted and buildings/nodes/edges were flushed
    monkeypatch.setattr(campus_pack, "_landmark_row", boom)
    with pytest.raises(RuntimeError):
        with session_scope() as s:
            import_pack(s, "demo-mini", app.config["CAMPUSES_DIR"] / "demo-mini")
    with pytest.raises(RuntimeError):
        with session_scope() as s:
            import_pack(s, "brand-new", app.config["CAMPUSES_DIR"] / "demo-mini")
    assert _counts() == before
    assert _snapshot("demo-mini") == snapshot
