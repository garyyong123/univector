"""Check a campus pack (campus.json + branding.json) against the shared contract rules.

Usage (from anywhere):
  python backend/tools/validate_campus.py <campus_id>   # one pack
  python backend/tools/validate_campus.py               # every pack under backend/campuses/
Exit code 0 = OK, 1 = problems found.
"""
import json
import sys
from pathlib import Path

CAMPUSES_DIR = Path(__file__).resolve().parent.parent / "campuses"
BRANDING_KEYS = ("name", "short_name", "primary_color", "logo", "languages", "default_language",
                 "walking_speed_mps")


def validate(campus):
    errors = []
    nodes = {n["id"]: n for n in campus["nodes"]}
    if len(nodes) != len(campus["nodes"]):
        errors.append("duplicate node ids")
    buildings = {b["id"]: b for b in campus["buildings"]}

    for n in nodes.values():
        if n["building"] is None and n["floor"] != 0:
            errors.append(f"outdoor node {n['id']} must be on floor 0")
        if n["building"] is not None:
            b = buildings.get(n["building"])
            if b is None:
                errors.append(f"node {n['id']} has unknown building {n['building']}")
            elif n["floor"] not in b["floors"]:
                errors.append(f"node {n['id']} floor {n['floor']} not in {b['id']}.floors")

    for e in campus["edges"]:
        a, b = nodes.get(e["from"]), nodes.get(e["to"])
        if a is None or b is None:
            errors.append(f"edge {e['from']}-{e['to']} has a missing endpoint")
            continue
        tag = f"edge {e['from']}-{e['to']}"
        if e["kind"] == "stairs" and e["accessible"]:
            errors.append(f"{tag}: stairs must have accessible=false")
        if e["kind"] == "lift" and not e["accessible"]:
            errors.append(f"{tag}: lift must have accessible=true")
        if a["building"] == b["building"] and a["floor"] != b["floor"] and e["kind"] not in ("stairs", "lift"):
            errors.append(f"{tag}: floor change must be stairs or lift")
        if (a["building"] is None) != (b["building"] is None):
            indoor = a if a["building"] else b
            if e["kind"] != "door" or indoor["type"] != "entrance":
                errors.append(f"{tag}: indoor/outdoor link must be a door edge to an entrance node")

    for b in buildings.values():
        for ent in b["entrances"]:
            if ent not in nodes:
                errors.append(f"building {b['id']} entrance {ent} missing")
    for lm in campus["landmarks"]:
        if lm["node_id"] not in nodes:
            errors.append(f"landmark {lm['id']} node {lm['node_id']} missing")
    return errors


def validate_branding(branding, pack_dir):
    errors = [f"branding.json missing key: {k}" for k in BRANDING_KEYS if k not in branding]
    if branding.get("default_language") not in branding.get("languages", []):
        errors.append("branding.default_language must be one of branding.languages")
    if branding.get("logo") and not (pack_dir / branding["logo"]).is_file():
        errors.append(f"branding.logo file not found: {branding['logo']}")
    return errors


def validate_pack(campus_id):
    pack = CAMPUSES_DIR / campus_id
    if not (pack / "campus.json").is_file() or not (pack / "branding.json").is_file():
        return [f"{pack} needs campus.json and branding.json"]
    with open(pack / "campus.json", encoding="utf-8") as f:
        errors = validate(json.load(f))
    with open(pack / "branding.json", encoding="utf-8") as f:
        errors += validate_branding(json.load(f), pack)
    return errors


if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(p.name for p in CAMPUSES_DIR.iterdir() if (p / "campus.json").is_file())
    failed = False
    for cid in ids:
        errs = validate_pack(cid)
        for e in errs:
            print(f"[{cid}] ERROR:", e)
        print(f"[{cid}]", "OK" if not errs else f"{len(errs)} problem(s)")
        failed |= bool(errs)
    sys.exit(1 if failed else 0)
