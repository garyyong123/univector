"""Check that a campus pack works for routing, print a report and exit non-zero on any error.

Usage (from the repo root or anywhere):
  python backend/tools/validate_campus.py <campus_id>   # one pack
  python backend/tools/validate_campus.py               # every pack under backend/campuses/

Checks (errors unless marked "warning"):
  0. the import contract: services.campus_pack.validate_pack (what import_campus.py enforces)
  1. all ids unique; every edge endpoint exists; no self-loops or duplicate edges
  2. the whole graph is connected (BFS from an outdoor node reaches every node)
  3. with accessible=false edges removed, every room / facility / toilet and every outdoor node is
     still reachable from the outdoor network
  4. only stairs / lift edges cross floors (same building, stairs<->stairs, lift<->lift);
     only door edges join inside and outside (entrance <-> outdoor node)
  5. stairs / lift nodes have the same (x, y) on every floor; indoor nodes lie inside their
     building's footprint (1 m tolerance); buildings do not overlap
  6. walk / door length_m matches the distance between the ends (20 % tolerance; edges with
     points use the polyline length)
  7. common starting points are named outdoor nodes; every highlight exists and has a name
  8. every name / description / hint has all of branding.languages;
     warning for a category that is not in the group mapping (it falls back to "other")
  9. statistics (printed, never an error)
"""
import json
import sys
from collections import Counter, deque
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))  # make "tools" and "services" importable
from services.campus_pack import validate_pack as contract_errors  # noqa: E402
from services.categories import CATEGORY_GROUPS  # noqa: E402
from tools import geometry as geo  # noqa: E402

CAMPUSES_DIR = BACKEND_DIR / "campuses"
DESTINATION_TYPES = {"room", "facility", "toilet"}
FOOTPRINT_TOL_M = 1.0
LENGTH_TOL = 0.20
LENGTH_TOL_MIN_M = 0.5   # absolute slack for very short edges (coordinates are rounded to 0.1 m)


def _bfs(starts, adjacency):
    seen, queue = set(starts), deque(starts)
    while queue:
        for nxt in adjacency[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def check_campus(campus, branding):
    """Return (errors, warnings) for a campus.json + branding.json pair."""
    errors, warnings = [], []
    err = errors.append
    langs = branding.get("languages") or ["en"]
    raw_nodes = campus.get("nodes", [])
    nodes = {n["id"]: n for n in raw_nodes}
    buildings = {b["id"]: b for b in campus.get("buildings", [])}

    # --- 1. ids, endpoints, loops, duplicates
    for what, items in (("node", raw_nodes), ("building", campus.get("buildings", []))):
        for item_id, count in Counter(i["id"] for i in items).items():
            if count > 1:
                err(f"[1] duplicate {what} id {item_id} ({count}x)")
    seen_pairs = set()
    adjacency = {nid: [] for nid in nodes}
    accessible_adj = {nid: [] for nid in nodes}
    edges = []
    for e in campus.get("edges", []):
        tag = f"edge {e['from']}-{e['to']}"
        if e["from"] not in nodes or e["to"] not in nodes:
            err(f"[1] {tag}: missing endpoint")
            continue
        if e["from"] == e["to"]:
            err(f"[1] {tag}: self-loop")
            continue
        pair = frozenset((e["from"], e["to"]))
        if pair in seen_pairs:
            err(f"[1] {tag}: duplicate edge")
            continue
        seen_pairs.add(pair)
        adjacency[e["from"]].append(e["to"])
        adjacency[e["to"]].append(e["from"])
        if e.get("accessible"):
            accessible_adj[e["from"]].append(e["to"])
            accessible_adj[e["to"]].append(e["from"])
        edges.append(e)

    # --- 2. connectivity, 3. step-free reachability
    outdoor = [nid for nid, n in nodes.items() if n["building"] is None]
    if not outdoor:
        err("[2] no outdoor nodes")
    else:
        reach = _bfs([outdoor[0]], adjacency)
        unreached = [nid for nid in nodes if nid not in reach]
        if unreached:
            err(f"[2] graph not connected: {len(unreached)} node(s) unreachable, e.g. {unreached[:5]}")
        step_free = _bfs([outdoor[0]], accessible_adj)
        for nid, n in nodes.items():
            if nid not in step_free and (n["type"] in DESTINATION_TYPES or n["building"] is None):
                err(f"[3] {nid} ({n['type']}) cannot be reached without stairs / steps")

    # --- 4. floor changes and indoor/outdoor links, 5. vertical alignment, 6. lengths
    for e in edges:
        a, b = nodes[e["from"]], nodes[e["to"]]
        tag = f"edge {e['from']}-{e['to']}"
        kind = e.get("kind")
        a_in, b_in = a["building"] is not None, b["building"] is not None
        if a["floor"] != b["floor"] and kind not in ("stairs", "lift"):
            err(f"[4] {tag}: only stairs / lift edges may change floor")
        if kind in ("stairs", "lift"):
            if not (a_in and b_in and a["building"] == b["building"]):
                err(f"[4] {tag}: {kind} edge must stay inside one building")
            if not (a["type"] == b["type"] == kind):
                err(f"[4] {tag}: {kind} edge must join two {kind} nodes")
            if a["floor"] == b["floor"]:
                err(f"[4] {tag}: {kind} edge on a single floor")
            if (kind == "stairs") == bool(e.get("accessible")):
                err(f"[4] {tag}: stairs must be accessible=false, lifts accessible=true")
        if a_in != b_in:
            indoor = a if a_in else b
            if kind != "door" or indoor["type"] != "entrance" or indoor["floor"] != 0:
                err(f"[4] {tag}: inside and outside connect only through a door edge to a floor-0 entrance")
        elif kind == "door":
            err(f"[4] {tag}: a door edge must join an entrance and an outdoor node")
        if a_in and b_in and a["building"] != b["building"]:
            err(f"[4] {tag}: joins two buildings directly (go through an outdoor node)")

        pa, pb = (a["x"], a["y"]), (b["x"], b["y"])
        if kind in ("stairs", "lift") and geo.dist(pa, pb) > 0.01:
            err(f"[5] {tag}: {kind} nodes must share the same (x, y) on every floor")
        if kind in ("walk", "door"):
            d = geo.polyline_length([pa, *[tuple(p) for p in e.get("points") or []], pb])
            if abs(e["length_m"] - d) > max(LENGTH_TOL * d, LENGTH_TOL_MIN_M):
                err(f"[6] {tag}: length_m {e['length_m']} vs measured {d:.1f} m")

    for n in nodes.values():
        b = buildings.get(n["building"]) if n["building"] else None
        if b and not geo.inside_with_tolerance((n["x"], n["y"]), [tuple(p) for p in b["footprint"]],
                                               FOOTPRINT_TOL_M):
            err(f"[5] node {n['id']} ({n['x']}, {n['y']}) is outside the {b['id']} footprint")
    blist = list(buildings.values())
    for i, b1 in enumerate(blist):
        for b2 in blist[i + 1:]:
            if geo.polygon_distance([tuple(p) for p in b1["footprint"]], [tuple(p) for p in b2["footprint"]]) == 0:
                err(f"[5] buildings {b1['id']} and {b2['id']} overlap")

    # --- 7. common starting points and highlights
    for n in nodes.values():
        if n.get("is_start_point"):
            if n["building"] is not None or n["type"] != "outdoor":
                err(f"[7] start point {n['id']} must be an outdoor node")
            if not n.get("name"):
                err(f"[7] start point {n['id']} needs a name")
    for h in branding.get("highlights") or []:
        if h not in nodes:
            err(f"[7] highlight {h} is not a node")
        elif not nodes[h].get("name"):
            err(f"[7] highlight {h} has no name")

    # --- 8. languages and categories
    def ml_ok(value):
        return isinstance(value, dict) and all(isinstance(value.get(lang), str) and value[lang].strip()
                                               for lang in langs)

    texts = [(f"branding.{k}", branding.get(k)) for k in ("name", "description")]
    for b in buildings.values():
        texts += [(f"building {b['id']}.name", b.get("name")), (f"building {b['id']}.description", b.get("description"))]
    for n in nodes.values():
        texts += [(f"node {n['id']}.name", n.get("name")), (f"node {n['id']}.description", n.get("description"))]
    for e in edges:
        texts.append((f"edge {e['from']}-{e['to']}.hint", e.get("hint")))
    for where, value in texts:
        if value is not None and not ml_ok(value):
            err(f"[8] {where} needs all of {langs}")
    for b in buildings.values():
        if not b.get("name"):
            err(f"[8] building {b['id']} has no name")
    unknown = Counter(x.get("category") for x in [*buildings.values(), *nodes.values()]
                      if x.get("category") and x["category"] not in CATEGORY_GROUPS)
    for cat, count in sorted(unknown.items()):
        warnings.append(f"[8] category '{cat}' ({count}x) is not in services/categories.py: it falls into 'other'")
    return errors, warnings


def campus_stats(campus):
    """Numbers for the report (check 9)."""
    nodes = campus["nodes"]
    indoor = {}
    for b in campus["buildings"]:
        floors = sorted({n["floor"] for n in nodes if n["building"] == b["id"] and n["type"] != "entrance"})
        if floors:
            indoor[b["id"]] = [b["floor_labels"].get(str(f), str(f)) for f in floors]
    return {
        "buildings": len(campus["buildings"]),
        "buildings_with_indoor": sum(1 for b in campus["buildings"] if b.get("has_indoor")),
        "nodes": len(nodes),
        "nodes_by_type": dict(sorted(Counter(n["type"] for n in nodes).items())),
        "edges": len(campus["edges"]),
        "edges_by_kind": dict(sorted(Counter(e["kind"] for e in campus["edges"]).items())),
        "edges_not_accessible": sum(1 for e in campus["edges"] if not e["accessible"]),
        "curved_edges": sum(1 for e in campus["edges"] if e.get("points")),
        "facilities": sum(1 for n in nodes if n["type"] in ("room", "facility") and n.get("category")),
        "start_points": [n["id"] for n in nodes if n.get("is_start_point")],
        "indoor_floors": indoor,
    }


def format_stats(s):
    return "\n".join([
        f"  buildings: {s['buildings']} ({s['buildings_with_indoor']} with indoor maps)",
        f"  nodes: {s['nodes']}",
        *[f"    {t:<9} {c}" for t, c in s["nodes_by_type"].items()],
        f"  edges: {s['edges']} ({s['edges_not_accessible']} not step-free, {s['curved_edges']} curved)",
        *[f"    {k:<9} {c}" for k, c in s["edges_by_kind"].items()],
        f"  facilities: {s['facilities']}",
        f"  common starting points: {len(s['start_points'])} ({', '.join(s['start_points'])})",
        "  indoor floors per building:",
        *[f"    {b}: {len(fl)} floors ({', '.join(fl)})" for b, fl in s["indoor_floors"].items()],
    ])


def load_pack(campus_id, campuses_dir=CAMPUSES_DIR):
    pack = Path(campuses_dir) / campus_id
    with open(pack / "campus.json", encoding="utf-8") as f:
        campus = json.load(f)
    with open(pack / "branding.json", encoding="utf-8") as f:
        branding = json.load(f)
    return pack, campus, branding


def validate_pack(campus_id, campuses_dir=CAMPUSES_DIR):
    """(errors, warnings, campus or None) for one pack."""
    pack = Path(campuses_dir) / campus_id
    if not (pack / "campus.json").is_file() or not (pack / "branding.json").is_file():
        return [f"{pack} needs campus.json and branding.json"], [], None
    pack, campus, branding = load_pack(campus_id, campuses_dir)
    errors = [f"[0] contract: {e}" for e in contract_errors(campus, branding)]
    if branding.get("logo") and not (pack / branding["logo"]).is_file():
        errors.append(f"[0] branding.logo file not found: {branding['logo']}")
    if errors:  # the structure is broken: the graph checks below would only crash
        return errors, [], campus
    more, warnings = check_campus(campus, branding)
    return errors + more, warnings, campus


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy code page
    ids = sys.argv[1:] or sorted(p.name for p in CAMPUSES_DIR.iterdir() if (p / "campus.json").is_file())
    failed = False
    for cid in ids:
        print(f"=== {cid} ===")
        errors, warnings, campus = validate_pack(cid)
        for e in errors:
            print("  ERROR:", e)
        for w in warnings:
            print("  WARNING:", w)
        if campus is not None and not any(e.startswith("[0]") for e in errors):
            print(format_stats(campus_stats(campus)))
        print(f"  result: {'OK' if not errors else f'{len(errors)} error(s)'}"
              + (f", {len(warnings)} warning(s)" if warnings else ""))
        failed |= bool(errors)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
