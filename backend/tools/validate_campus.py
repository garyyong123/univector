"""Check a campus pack (campus.json + branding.json) against the shared contract and print a report.

Usage (from anywhere):
  python backend/tools/validate_campus.py <campus_id>   # one pack
  python backend/tools/validate_campus.py               # every pack under backend/campuses/
Exit code 0 = OK, 1 = problems found.

Checks (errors unless noted):
  1. unique ids; every edge endpoint exists; no self-loops or duplicate edges; field sanity
  2. the whole graph is connected
  3. with accessible=false edges removed, every room/facility/toilet (and every outdoor node)
     is still reachable from an outdoor node
  4. only stairs/lift edges change floor (same building, stairs<->stairs, lift<->lift);
     only door edges join indoors and outdoors (entrance <-> outdoor node)
  5. stairs/lift edges join identical (x, y); indoor nodes lie in their footprint (1 m tolerance)
  6. walk/door length_m matches the Euclidean distance (20 % tolerance)
  7. every landmark's node exists, has type=landmark and the matching landmark_id
  8. every name / description / hint has zh, en and ms
  9. statistics (printed, never an error)
"""
import json
import sys
from collections import Counter, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make "tools" importable
from tools import geometry as geo  # noqa: E402

CAMPUSES_DIR = Path(__file__).resolve().parent.parent / "campuses"
LANGS = ("zh", "en", "ms")
NODE_TYPES = {"room", "entrance", "junction", "stairs", "lift", "toilet", "facility", "landmark", "outdoor"}
EDGE_KINDS = {"walk", "stairs", "lift", "door"}
DESTINATION_TYPES = {"room", "facility", "toilet"}
BRANDING_KEYS = ("name", "short_name", "primary_color", "logo", "languages", "default_language",
                 "walking_speed_mps")
FOOTPRINT_TOL_M = 1.0
LENGTH_TOL = 0.20
LENGTH_TOL_MIN_M = 0.5   # absolute slack for very short edges (rounding to 0.1 m)


def _ml_ok(value):
    return isinstance(value, dict) and all(isinstance(value.get(l), str) and value[l].strip() for l in LANGS)


def _bfs(start, adjacency):
    seen, queue = {start}, deque([start])
    while queue:
        for nxt in adjacency[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def check_campus(campus):
    """Return a list of error strings (empty = valid)."""
    errors = []
    err = errors.append
    raw_nodes = campus.get("nodes", [])
    nodes = {n["id"]: n for n in raw_nodes}
    buildings = {b["id"]: b for b in campus.get("buildings", [])}

    # --- 1. ids, endpoints, loops, duplicates, field sanity
    for what, items in (("node", raw_nodes), ("building", campus.get("buildings", [])),
                        ("landmark", campus.get("landmarks", []))):
        for item_id, count in Counter(i["id"] for i in items).items():
            if count > 1:
                err(f"duplicate {what} id {item_id} ({count}x)")

    for n in nodes.values():
        if n.get("type") not in NODE_TYPES:
            err(f"node {n['id']}: unknown type {n.get('type')!r}")
        if n["building"] is None:
            if n["floor"] != 0:
                err(f"outdoor node {n['id']} must be on floor 0")
        else:
            b = buildings.get(n["building"])
            if b is None:
                err(f"node {n['id']}: unknown building {n['building']}")
            elif n["floor"] not in b["floors"]:
                err(f"node {n['id']}: floor {n['floor']} not in {b['id']}.floors")
        if n.get("type") == "entrance" and (n["building"] is None or n["floor"] != 0):
            err(f"entrance {n['id']} must belong to a building and be on floor 0")

    seen_pairs = set()
    adjacency = {nid: [] for nid in nodes}
    accessible_adj = {nid: [] for nid in nodes}
    valid_edges = []
    for e in campus.get("edges", []):
        tag = f"edge {e['from']}-{e['to']}"
        if e["from"] not in nodes or e["to"] not in nodes:
            err(f"{tag}: missing endpoint")
            continue
        if e["from"] == e["to"]:
            err(f"{tag}: self-loop")
            continue
        pair = frozenset((e["from"], e["to"]))
        if pair in seen_pairs:
            err(f"{tag}: duplicate edge")
            continue
        seen_pairs.add(pair)
        if e.get("kind") not in EDGE_KINDS:
            err(f"{tag}: unknown kind {e.get('kind')!r}")
        if not (isinstance(e.get("length_m"), (int, float)) and e["length_m"] > 0):
            err(f"{tag}: length_m must be > 0")
        if e.get("kind") == "stairs" and e.get("accessible"):
            err(f"{tag}: stairs must have accessible=false")
        if e.get("kind") == "lift" and not e.get("accessible"):
            err(f"{tag}: lift must have accessible=true")
        adjacency[e["from"]].append(e["to"])
        adjacency[e["to"]].append(e["from"])
        if e.get("accessible"):
            accessible_adj[e["from"]].append(e["to"])
            accessible_adj[e["to"]].append(e["from"])
        valid_edges.append(e)

    for b in buildings.values():
        for ent in b.get("entrances", []):
            if ent not in nodes:
                err(f"building {b['id']}: entrance {ent} missing")
            elif nodes[ent]["type"] != "entrance" or nodes[ent]["building"] != b["id"]:
                err(f"building {b['id']}: {ent} is not one of its entrance nodes")
        if not b.get("entrances"):
            err(f"building {b['id']} has no entrances")

    # --- 2. connectivity, 3. step-free reachability
    outdoor = [nid for nid, n in nodes.items() if n["building"] is None]
    if not outdoor:
        err("no outdoor nodes")
    else:
        start = outdoor[0]
        unreached = [nid for nid in nodes if nid not in _bfs(start, adjacency)]
        if unreached:
            err(f"graph not connected: {len(unreached)} node(s) unreachable, e.g. {unreached[:5]}")
        reach = _bfs(start, accessible_adj)
        for nid, n in nodes.items():
            if nid not in reach and (n["type"] in DESTINATION_TYPES or n["building"] is None):
                err(f"{nid} ({n['type']}) cannot be reached without stairs/steps")

    # --- 4. floor changes & indoor/outdoor links, 5. vertical alignment, 6. lengths
    for e in valid_edges:
        a, b = nodes[e["from"]], nodes[e["to"]]
        tag = f"edge {e['from']}-{e['to']}"
        kind = e.get("kind")
        a_in, b_in = a["building"] is not None, b["building"] is not None
        if a_in and b_in:
            if a["building"] != b["building"]:
                err(f"{tag}: joins two buildings directly (go through an outdoor node)")
            elif a["floor"] != b["floor"]:
                if kind not in ("stairs", "lift"):
                    err(f"{tag}: floor change must be a stairs or lift edge")
                elif not (a["type"] == b["type"] == kind):
                    err(f"{tag}: {kind} edge must join two {kind} nodes")
            elif kind in ("stairs", "lift"):
                err(f"{tag}: {kind} edge on a single floor")
            if kind == "door":
                err(f"{tag}: door edge must join an entrance and an outdoor node")
        elif a_in != b_in:
            indoor = a if a_in else b
            if kind != "door" or indoor["type"] != "entrance":
                err(f"{tag}: indoor/outdoor link must be a door edge to an entrance node")
        elif kind != "walk":
            err(f"{tag}: outdoor edges must be walk edges")

        pa, pb = (a["x"], a["y"]), (b["x"], b["y"])
        if kind in ("stairs", "lift") and geo.dist(pa, pb) > 0.01:
            err(f"{tag}: {kind} nodes must share the same (x, y) on every floor")
        if kind in ("walk", "door"):
            d = geo.dist(pa, pb)
            if abs(e["length_m"] - d) > max(LENGTH_TOL * d, LENGTH_TOL_MIN_M):
                err(f"{tag}: length_m {e['length_m']} vs straight-line {d:.1f} m")

    for n in nodes.values():
        b = buildings.get(n["building"]) if n["building"] else None
        if b and not geo.inside_with_tolerance((n["x"], n["y"]), [tuple(p) for p in b["footprint"]],
                                               FOOTPRINT_TOL_M):
            err(f"node {n['id']} ({n['x']}, {n['y']}) is outside the {b['id']} footprint")

    blist = list(buildings.values())
    for i, b1 in enumerate(blist):
        for b2 in blist[i + 1:]:
            if geo.polygon_distance([tuple(p) for p in b1["footprint"]], [tuple(p) for p in b2["footprint"]]) == 0:
                err(f"buildings {b1['id']} and {b2['id']} overlap")

    # --- 7. landmarks
    for lm in campus.get("landmarks", []):
        n = nodes.get(lm["node_id"])
        if n is None:
            err(f"landmark {lm['id']}: node {lm['node_id']} missing")
        elif n["type"] != "landmark" or n.get("landmark_id") != lm["id"]:
            err(f"landmark {lm['id']}: node {lm['node_id']} must have type=landmark and landmark_id={lm['id']}")
    landmark_ids = {lm["id"] for lm in campus.get("landmarks", [])}
    for n in nodes.values():
        if n["type"] == "landmark" and n.get("landmark_id") not in landmark_ids:
            err(f"landmark node {n['id']}: landmark_id {n.get('landmark_id')!r} not in landmarks")

    # --- 8. multilingual fields
    for b in buildings.values():
        if not _ml_ok(b.get("name")):
            err(f"building {b['id']}: name needs zh, en and ms")
    for n in nodes.values():
        if not _ml_ok(n.get("name")):
            err(f"node {n['id']}: name needs zh, en and ms")
    for lm in campus.get("landmarks", []):
        for field in ("name", "description"):
            if not _ml_ok(lm.get(field)):
                err(f"landmark {lm['id']}: {field} needs zh, en and ms")
    for e in valid_edges:
        if "hint" in e and not _ml_ok(e["hint"]):
            err(f"edge {e['from']}-{e['to']}: hint needs zh, en and ms")
    for area in campus.get("areas", []):
        if "name" in area and not _ml_ok(area["name"]):
            err(f"area {area['id']}: name needs zh, en and ms")
    return errors


def campus_stats(campus):
    """Numbers for the report (step 9)."""
    nodes = campus["nodes"]
    floors_used = {}
    for n in nodes:
        if n["building"] and n["type"] != "entrance":
            floors_used.setdefault(n["building"], set()).add(n["floor"])
    indoor = {}
    for b in campus["buildings"]:
        if b["id"] in floors_used:
            indoor[b["id"]] = [b["floor_labels"].get(str(f), str(f)) for f in sorted(floors_used[b["id"]])]
    return {
        "buildings": len(campus["buildings"]),
        "buildings_with_indoor": sum(1 for b in campus["buildings"] if b.get("has_indoor")),
        "nodes": len(nodes),
        "nodes_by_type": dict(sorted(Counter(n["type"] for n in nodes).items())),
        "edges": len(campus["edges"]),
        "edges_by_kind": dict(sorted(Counter(e["kind"] for e in campus["edges"]).items())),
        "edges_not_accessible": sum(1 for e in campus["edges"] if not e["accessible"]),
        "landmarks": len(campus.get("landmarks", [])),
        "indoor_floors": indoor,
    }


def format_stats(s):
    lines = [f"  buildings: {s['buildings']} ({s['buildings_with_indoor']} with indoor maps)",
             f"  nodes: {s['nodes']}",
             *[f"    {t:<9} {c}" for t, c in s["nodes_by_type"].items()],
             f"  edges: {s['edges']} ({s['edges_not_accessible']} not step-free)",
             *[f"    {k:<9} {c}" for k, c in s["edges_by_kind"].items()],
             f"  landmarks: {s['landmarks']}",
             "  indoor floors per building:",
             *[f"    {b}: {len(fl)} floors ({', '.join(fl)})" for b, fl in s["indoor_floors"].items()]]
    return "\n".join(lines)


def validate(campus):
    """Backward-compatible alias: list of errors for a campus.json dict."""
    return check_campus(campus)


def validate_branding(branding, pack_dir):
    errors = [f"branding.json missing key: {k}" for k in BRANDING_KEYS if k not in branding]
    if branding.get("default_language") not in branding.get("languages", []):
        errors.append("branding.default_language must be one of branding.languages")
    if not set(branding.get("languages", [])) <= set(LANGS):
        errors.append(f"branding.languages must be a subset of {LANGS}")
    if "name" in branding and not _ml_ok(branding["name"]):
        errors.append("branding.name needs zh, en and ms")
    if branding.get("logo") and not (pack_dir / branding["logo"]).is_file():
        errors.append(f"branding.logo file not found: {branding['logo']}")
    return errors


def load_pack(campus_id, campuses_dir=CAMPUSES_DIR):
    pack = Path(campuses_dir) / campus_id
    with open(pack / "campus.json", encoding="utf-8") as f:
        campus = json.load(f)
    with open(pack / "branding.json", encoding="utf-8") as f:
        branding = json.load(f)
    return pack, campus, branding


def validate_pack(campus_id, campuses_dir=CAMPUSES_DIR):
    """List of errors for one pack (empty = valid)."""
    pack = Path(campuses_dir) / campus_id
    if not (pack / "campus.json").is_file() or not (pack / "branding.json").is_file():
        return [f"{pack} needs campus.json and branding.json"]
    pack, campus, branding = load_pack(campus_id, campuses_dir)
    return check_campus(campus) + validate_branding(branding, pack)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    ids = sys.argv[1:] or sorted(p.name for p in CAMPUSES_DIR.iterdir() if (p / "campus.json").is_file())
    failed = False
    for cid in ids:
        print(f"=== {cid} ===")
        errs = validate_pack(cid)
        for e in errs:
            print("  ERROR:", e)
        if (CAMPUSES_DIR / cid / "campus.json").is_file():
            print(format_stats(campus_stats(load_pack(cid)[1])))
        print(f"  result: {'OK' if not errs else f'{len(errs)} problem(s)'}")
        failed |= bool(errs)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
