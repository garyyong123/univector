"""Generate a campus pack from a YAML school description.

Usage (from the repo root or anywhere):
  python backend/tools/generate_campus.py <campus_id>

Reads backend/tools/specs/<campus_id>.yaml and writes into backend/campuses/<campus_id>/:
campus.json, branding.json, logo.png, campus_summary.md and the empty models/ and plots/ folders
(files already inside models/ and plots/ are never touched).

Nothing school-specific lives in this file: buildings, roads, rooms, starting points, names and
every user-visible text template come from the spec, so a new school only needs a new spec.
The output is deterministic (fixed seed from the spec): re-running gives identical files.

Pipeline:
  1. buildings  -> footprints (CCW), floors, labels, layout sanity checks (gap, campus bounds)
  2. outdoors   -> roads (straight polylines or Bezier curves) are cut at crossings, at the
                   projections of entrances / named points and every max_spacing metres;
                   curved road edges carry 2-3 intermediate `points` so routes draw as curves;
                   named outdoor points (gate, bus stop, ...) sit on a road or hang off it by a spur
  3. entrances  -> entrance node 0.5 m inside the wall + door edge to the nearest road node
  4. indoors    -> per floor: corridor junctions every 8-12 m, core (stairs / lift / toilets) at
                   the same (x, y) on every floor, rooms in slots on both sides of the corridor,
                   stairs / lift edges between consecutive modelled floors
  5. names      -> same-name places get "(building · floor)" appended; ids / highlights checked
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make "tools" importable
from tools import geometry as geo  # noqa: E402

TOOLS_DIR = Path(__file__).resolve().parent
SPECS_DIR = TOOLS_DIR / "specs"
CAMPUSES_DIR = TOOLS_DIR.parent / "campuses"
PACK_FOLDERS = ("models", "plots")
SNAP_M = 1.0              # road points closer than this become one node
ON_ROAD_M = 1.0           # a named outdoor point this close to a road becomes that road node
SIDES = {"L": 1, "R": -1}  # left / right of the corridor direction
CURVE_SAMPLE_M = 1.0      # Bezier curves are sampled about every metre


class SpecError(Exception):
    """The spec is inconsistent (overlapping buildings, room that does not fit, missing text, ...)."""


def default_floor_label(f):
    if f == 0:
        return "G"
    return ("B" if f == -1 else f"B{-f}") if f < 0 else str(f)


def r1(v):
    return round(float(v), 1)


def compass(dx, dy):
    """Direction of a vector as N, NE, E, ... (x east, y north)."""
    names = ("E", "NE", "N", "NW", "W", "SW", "S", "SE")
    return names[round(math.degrees(math.atan2(dy, dx)) / 45) % 8]


class CampusBuilder:
    def __init__(self, spec):
        self.spec = spec
        self.langs = list(spec["branding"]["languages"])  # only the school's languages are written
        self.t = spec["templates"]                       # all user-visible text templates
        self.rng = random.Random(spec.get("seed", 0))
        self.layout = spec.get("layout", {})
        self.nodes, self.node_by_id = [], {}
        self.edges, self.edge_keys = [], set()
        self.buildings, self.building_by_id = [], {}
        self.entrances = {}                              # building id -> [entrance node ids]
        self.road_nodes = []                             # outdoor nodes on the road network

    # ------------------------------------------------------------------ helpers
    def ml(self, value, where="text", **kw):
        """Turn a spec text into a multilingual dict with exactly the school's languages.

        A plain string is language-neutral (a brand name, "ATM") and is used for every language.
        {placeholders} are filled from kw; kw values may themselves be multilingual dicts.
        """
        if value is None:
            return None
        if isinstance(value, str):
            value = {lang: value for lang in self.langs}
        out = {}
        for lang in self.langs:
            text = value.get(lang)
            if not isinstance(text, str) or not text.strip():
                raise SpecError(f"{where}: missing language '{lang}' in {value}")
            args = {k: (v.get(lang) if isinstance(v, dict) else v) for k, v in kw.items()}
            out[lang] = text.format(**args)
        return out

    def add_node(self, node_id, ntype, x, y, building=None, floor=0, name=None, aliases=(), **extra):
        """Add a node; optional fields are written only when set (contract key order)."""
        if node_id in self.node_by_id:
            raise SpecError(f"duplicate node id {node_id}")
        node = {"id": node_id, "type": ntype, "building": building, "floor": floor, "x": r1(x), "y": r1(y)}
        if name:
            node["name"] = name
        if aliases:
            node["aliases"] = list(dict.fromkeys(str(a) for a in aliases))
        for key in ("category", "room_number", "is_start_point", "description", "operating_hours", "contact"):
            if extra.get(key):
                node[key] = extra[key]
        self.nodes.append(node)
        self.node_by_id[node_id] = node
        return node

    def xy(self, node_id):
        n = self.node_by_id[node_id]
        return (n["x"], n["y"])

    def add_edge(self, a, b, kind="walk", accessible=None, length=None, hint=None, points=None):
        if a == b:
            return
        key = frozenset((a, b))
        if key in self.edge_keys:
            return
        self.edge_keys.add(key)
        if points:
            points = [[r1(x), r1(y)] for x, y in points]
        if length is None:  # walk / door edges use the real (polyline) distance; the validator checks it
            length = max(0.1, geo.polyline_length([self.xy(a), *map(tuple, points or []), self.xy(b)]))
        edge = {"from": a, "to": b, "kind": kind, "length_m": r1(length),
                "accessible": kind != "stairs" if accessible is None else bool(accessible)}
        if hint:
            edge["hint"] = self.ml(hint, f"edge {a}-{b} hint")
        if points:
            edge["points"] = points
        self.edges.append(edge)

    def poly(self, bid):
        return [tuple(p) for p in self.building_by_id[bid]["footprint"]]

    # ------------------------------------------------------------------ 1. buildings
    def build_buildings(self):
        for sb in self.spec["buildings"]:
            bid = sb["id"]
            if "rect" in sb:
                x0, y0, x1, y1 = sb["rect"]
                poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            else:
                poly = [tuple(p) for p in sb["polygon"]]
            poly = geo.ensure_ccw(poly)  # contract: footprints are counter-clockwise
            floors = sorted(sb["floors"]) if isinstance(sb["floors"], list) else list(range(sb["floors"]))
            labels = {str(f): default_floor_label(f) for f in floors}
            labels.update({str(k): v for k, v in sb.get("floor_labels", {}).items()})
            above = max(floors) + 1 if max(floors) >= 0 else 1
            b = {"id": bid,
                 "name": self.ml(sb.get("name") or self.t["building"], f"building {bid} name", id=bid),
                 "category": sb.get("category"),
                 "footprint": [[r1(x), r1(y)] for x, y in poly],
                 "floors": floors,
                 "floor_labels": labels,
                 "height_m": sb.get("height_m", above * 4 + 2),
                 "has_indoor": "indoor" in sb,
                 "model": sb.get("model"),
                 "rotation_deg": sb.get("rotation_deg", 0)}
            if sb.get("appearance"):
                b["appearance"] = sb["appearance"]
            if sb.get("description"):
                b["description"] = self.ml(sb["description"], f"building {bid} description")
            self.buildings.append(b)
            self.building_by_id[bid] = b
            self.entrances[bid] = []
        self.check_layout()

    def check_layout(self):
        w, h = self.spec["size"]
        gap = self.layout.get("min_building_gap", 15)
        for i, a in enumerate(self.buildings):
            for x, y in a["footprint"]:
                if not (0 <= x <= w and 0 <= y <= h):
                    raise SpecError(f"{a['id']} footprint leaves the {w} x {h} m campus")
            for b in self.buildings[i + 1:]:
                d = geo.polygon_distance(self.poly(a["id"]), self.poly(b["id"]))
                if d < gap:
                    raise SpecError(f"{a['id']} and {b['id']} are {d:.1f} m apart (min {gap})")

    # ------------------------------------------------------------------ 2. roads
    def prepare_roads(self):
        """Each road becomes a Polyline; Bezier curves are sampled densely."""
        self.roads = []
        for i, path in enumerate(self.spec["roads"]["paths"]):
            if isinstance(path, dict):
                ctrl = [tuple(p) for p in path["curve"]]
                if len(ctrl) not in (3, 4):
                    raise SpecError(f"road {i}: a curve needs 3 (quadratic) or 4 (cubic) control points")
                samples = max(8, math.ceil(geo.polyline_length(ctrl) / CURVE_SAMPLE_M))
                line, curved = geo.Polyline(geo.bezier(ctrl, samples)), True
            else:
                line, curved = geo.Polyline([tuple(p) for p in path]), False
            if line.length < 0.1:
                raise SpecError(f"road {i} has zero length")
            # straight roads are cut at their corners so every edge stays a straight line
            cuts = [0.0, line.length] + ([] if curved else line.cum[1:-1])
            self.roads.append({"line": line, "curved": curved, "cuts": cuts})

        clearance = self.layout.get("min_road_clearance", 4)
        for i, road in enumerate(self.roads):
            for _, a, b in road["line"].segments():
                for bld in self.buildings:
                    d = geo.segment_polygon_distance(a, b, self.poly(bld["id"]))
                    if d < clearance:
                        raise SpecError(f"road {i} passes {d:.1f} m from {bld['id']} (min {clearance})")

        for i, r1_ in enumerate(self.roads):  # crossings and T-junctions
            for r2_ in self.roads[i + 1:]:
                for si, a, b in r1_["line"].segments():
                    for sj, c, d in r2_["line"].segments():
                        hit = geo.segment_intersection(a, b, c, d)
                        if hit:
                            l1, l2 = r1_["line"], r2_["line"]
                            r1_["cuts"].append(l1.cum[si] + hit[0] * (l1.cum[si + 1] - l1.cum[si]))
                            r2_["cuts"].append(l2.cum[sj] + hit[1] * (l2.cum[sj + 1] - l2.cum[sj]))

    def nearest_road(self, p):
        """(road, point on road, arc length, distance) of the road closest to p."""
        best = None
        for road in self.roads:
            q, s, d = road["line"].project(p)
            if best is None or d < best[3]:
                best = (road, q, s, d)
        return best

    def attach(self, p):
        """Make sure the road network gets a node where p projects onto it; returns that point."""
        road, q, s, _ = self.nearest_road(p)
        road["cuts"].append(s)
        return q

    def road_node(self, p, node_id=None, **kw):
        """Existing road node within SNAP_M of p, else a new one."""
        for n in self.road_nodes:
            if geo.dist(p, (n["x"], n["y"])) < SNAP_M:
                return n["id"]
        node = self.add_node(node_id or f"OUT_r{len(self.road_nodes) + 1:03d}", "outdoor", p[0], p[1], **kw)
        self.road_nodes.append(node)
        return node["id"]

    def build_road_network(self):
        """Cut every road at its cut points, add nodes every <= max_spacing m and the edges between them."""
        max_spacing = self.spec["roads"].get("max_spacing", 30)
        for road in self.roads:
            line = road["line"]
            cuts = []
            for s in sorted(road["cuts"]):
                if not cuts or s - cuts[-1] > 0.5:
                    cuts.append(s)
            positions = []
            for s0, s1 in zip(cuts, cuts[1:]):
                n = max(1, math.ceil((s1 - s0) / max_spacing))
                positions += [s0 + (s1 - s0) * k / n for k in range(n)]
            positions.append(cuts[-1])
            prev = None
            for s in positions:
                node = self.road_node(line.at(s))
                if prev is not None and node != prev[0]:
                    points = None
                    if road["curved"]:
                        points = self.curve_points(line, prev[1], s)
                    self.add_edge(prev[0], node, points=points)
                if prev is None or node != prev[0]:
                    prev = (node, s)

    @staticmethod
    def curve_points(line, s0, s1):
        """2-3 intermediate points of a curved edge (drawing only; length_m follows them)."""
        piece = geo.Polyline(line.sub(s0, s1))
        k = 2 if piece.length < 15 else 3
        return [piece.at(piece.length * i / (k + 1)) for i in range(1, k + 1)]

    # ------------------------------------------------------------------ 3. outdoor points and entrances
    def entrance_point(self, bid, at):
        """Snap a spec point onto the footprint outline, then move 0.5 m inside."""
        poly = self.poly(bid)
        q, a, b = min(((geo.project(at, a, b)[0], a, b) for a, b in geo.edges_of(poly)),
                      key=lambda x: geo.dist(at, x[0]))
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        inward = (-dy / length, dx / length)  # CCW polygon: the interior is left of each edge
        return (q[0] + inward[0] * 0.5, q[1] + inward[1] * 0.5)

    def build_outdoor(self):
        self.prepare_roads()

        # Named outdoor points: on a road -> that road node gets the id / name; else a spur node.
        spurs = []
        for pt in self.spec.get("outdoor_points", []):
            at = tuple(pt["at"])
            for b in self.buildings:
                if geo.point_in_polygon(at, self.poly(b["id"])):
                    raise SpecError(f"outdoor point {pt['key']} is inside building {b['id']}")
            fields = {"name": self.ml(pt["name"], f"outdoor point {pt['key']} name"),
                      "aliases": pt.get("aliases", []), "category": pt.get("category"),
                      "is_start_point": bool(pt.get("start_point"))}
            node_id = f"OUT_{pt['key']}"
            road, q, _, d = self.nearest_road(at)
            if d <= ON_ROAD_M:
                self.attach(at)
                self.road_node(q, node_id=node_id, **fields)
            else:
                spurs.append((node_id, at, self.attach(at), pt, fields))

        entrance_specs = []
        for sb in self.spec["buildings"]:
            ents = sb.get("entrances", [])
            if not 1 <= len(ents) <= 2:
                raise SpecError(f"building {sb['id']} needs 1 or 2 entrances")
            if len(ents) > 1 and not all("name" in e for e in ents):
                raise SpecError(f"building {sb['id']} has two entrances: give each a name")
            for e in ents:
                p = self.entrance_point(sb["id"], tuple(e["at"]))
                entrance_specs.append((sb["id"], e, p, self.attach(p)))

        self.build_road_network()

        for node_id, at, q, pt, fields in spurs:
            self.add_node(node_id, "outdoor", at[0], at[1], **fields)
            self.add_edge(node_id, self.road_node(q), hint=pt.get("hint"))

        for bid, e, p, q in entrance_specs:
            b = self.building_by_id[bid]
            node_id = f"{bid}_0_entrance_{e.get('key', 'main')}"
            name = self.ml(e.get("name") or self.t["entrance"], f"{node_id} name", building=b["name"])
            self.add_node(node_id, "entrance", p[0], p[1], building=bid, floor=0, name=name,
                          aliases=e.get("aliases", []), category=e.get("category"))
            self.entrances[bid].append(node_id)
            self.add_edge(node_id, self.road_node(q), "door", accessible=e.get("accessible", True),
                          hint=e.get("hint"))

    # ------------------------------------------------------------------ 4. indoors
    def corridor_junctions(self, bid, indoor):
        """Points along the corridor polyline (8-12 m apart), with direction and a bend flag."""
        poly = self.poly(bid)
        if "corridor" in indoor:
            path = [tuple(p) for p in indoor["corridor"]]
        else:  # default: one corridor along the long axis, 4 m in from each end
            x0, y0, x1, y1 = geo.bbox(poly)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            path = [(x0 + 4, cy), (x1 - 4, cy)] if x1 - x0 >= y1 - y0 else [(cx, y0 + 4), (cx, y1 - 4)]
        spacing = indoor.get("junction_spacing", 12)
        junctions = []
        for si, (a, b) in enumerate(zip(path, path[1:])):
            length = geo.dist(a, b)
            tangent = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            n = max(1, math.ceil(length / spacing))
            for k in range(0 if si == 0 else 1, n + 1):
                bend = (k == n and si < len(path) - 2)
                junctions.append({"p": geo.lerp(a, b, k / n), "t": tangent, "bend": bend})
        return junctions

    @staticmethod
    def slot_point(junction, side, depth, along=0.0):
        tx, ty = junction["t"]
        s = SIDES[side]
        nx, ny = -ty * s, tx * s
        x, y = junction["p"]
        return (x + nx * depth + tx * along, y + ny * depth + ty * along)

    def qualified(self, tmpl, where, k):
        """'Stairs' for the first stairwell, 'Stairs 2' for the second, ..."""
        return self.ml(tmpl, where, suffix="" if k == 0 else f" {k + 1}")

    def build_indoor(self, sb):
        bid, indoor = sb["id"], sb["indoor"]
        b = self.building_by_id[bid]
        poly = self.poly(bid)
        floors = b["floors"]
        depth = indoor.get("room_depth", 6)
        junctions = self.corridor_junctions(bid, indoor)
        if 0 not in floors:
            raise SpecError(f"{bid}: indoor buildings need a ground floor (0) for the entrances")

        def inside(p):
            return geo.point_in_polygon(p, poly) and geo.dist_to_boundary(p, poly) >= 0.5

        for j in junctions:
            if not inside(j["p"]):
                raise SpecError(f"{bid}: corridor point {j['p']} is outside the footprint")

        # Core: stairs / lift / toilets at fixed slots -> identical (x, y) on every floor.
        last = len(junctions) - 1
        core = indoor.get("core", {"stairs": [[0, "L"]], "lift": [[1, "L"]],
                                   "toilet_m": [0, "R"], "toilet_f": [1, "R"]})
        used = set()

        def core_slot(js):
            j, side = js
            j = last if j == -1 else j
            if junctions[j]["bend"] or (j, side) in used:
                raise SpecError(f"{bid}: core slot {js} is a bend or already used")
            used.add((j, side))
            p = self.slot_point(junctions[j], side, depth)
            if not inside(p):
                raise SpecError(f"{bid}: core slot {js} is outside the footprint")
            return j, p

        stairs = [core_slot(s) for s in core["stairs"]]
        lifts = [core_slot(s) for s in core["lift"]]
        toilets = [("toilet_m", core_slot(core["toilet_m"])), ("toilet_f", core_slot(core["toilet_f"]))]
        free = [(j, side) for j, jn in enumerate(junctions) if not jn["bend"] for side in "LR"
                if (j, side) not in used and inside(self.slot_point(jn, side, depth))]

        rooms_by_floor = {f: [] for f in floors}
        for room in indoor.get("rooms", []):
            for f in room.get("floors", [room.get("floor")]):
                if f not in rooms_by_floor:
                    raise SpecError(f"{bid}: room {room.get('num') or room['name']} on unknown floor {f}")
                rooms_by_floor[f].append(dict(room))
        numbering = indoor.get("numbering", "{label}{n:02d}")
        for fill in indoor.get("fill", []):
            f, tmpl = fill["floor"], self.spec["room_templates"][fill["template"]]
            label = b["floor_labels"][str(f)]
            taken = {r.get("num") for r in rooms_by_floor[f]}
            n = 1
            for _ in range(fill["count"]):
                while numbering.format(label=label, n=n) in taken:
                    n += 1
                num = numbering.format(label=label, n=n)
                taken.add(num)
                rooms_by_floor[f].append({**tmpl, "num": num})

        for f in floors:
            jids = []
            for i, j in enumerate(junctions):  # corridor junctions have no name
                jid = f"{bid}_{f}_c{i + 1:02d}"
                self.add_node(jid, "junction", j["p"][0], j["p"][1], building=bid, floor=f)
                if jids:
                    self.add_edge(jids[-1], jid)
                jids.append(jid)
            for k, (j, p) in enumerate(stairs):
                sid = f"{bid}_{f}_stairs" + ("" if k == 0 else str(k + 1))
                self.add_node(sid, "stairs", p[0], p[1], building=bid, floor=f,
                              name=self.qualified(self.t["stairs"], sid, k), aliases=self.t.get("stairs_aliases", []))
                self.add_edge(sid, jids[j])
            for k, (j, p) in enumerate(lifts):
                lid = f"{bid}_{f}_lift" + ("" if k == 0 else str(k + 1))
                self.add_node(lid, "lift", p[0], p[1], building=bid, floor=f,
                              name=self.qualified(self.t["lift"], lid, k), aliases=self.t.get("lift_aliases", []))
                self.add_edge(lid, jids[j])
            for key, (j, p) in toilets:
                tid = f"{bid}_{f}_{key}"
                self.add_node(tid, "toilet", p[0], p[1], building=bid, floor=f, name=self.ml(self.t[key], tid),
                              aliases=self.t.get(f"{key}_aliases", []), category="toilet")
                self.add_edge(tid, jids[j])
            self.place_rooms(bid, f, rooms_by_floor[f], junctions, jids, free, depth, inside)

        # Entrances (floor 0) join the nearest ground-floor corridor junction.
        for ent in self.entrances[bid]:
            jid = min((f"{bid}_0_c{i + 1:02d}" for i in range(len(junctions))),
                      key=lambda j: geo.dist(self.xy(ent), self.xy(j)))
            self.add_edge(ent, jid)

        # Vertical links between consecutive modelled floors (e.g. 3 -> 7 when 4-6 are not modelled):
        # stairs cost stairs_length_per_floor per floor crossed, the lift a flat lift_length.
        stairs_len = self.layout.get("stairs_length_per_floor", 8)
        lift_len = self.layout.get("lift_length", 10)
        for lo, hi in zip(floors, floors[1:]):
            for k in range(len(stairs)):
                suffix = "" if k == 0 else str(k + 1)
                self.add_edge(f"{bid}_{lo}_stairs{suffix}", f"{bid}_{hi}_stairs{suffix}", "stairs",
                              accessible=False, length=stairs_len * (hi - lo))
            for k in range(len(lifts)):
                suffix = "" if k == 0 else str(k + 1)
                self.add_edge(f"{bid}_{lo}_lift{suffix}", f"{bid}_{hi}_lift{suffix}", "lift",
                              accessible=True, length=lift_len)

    def place_rooms(self, bid, f, rooms, junctions, jids, free, depth, inside):
        """Spread rooms evenly over the free slots in corridor order; if there are more rooms than
        slots, the first slots take two rooms each (2.5 m either side of the junction)."""
        if not rooms:
            return
        label = self.building_by_id[bid]["floor_labels"][str(f)]
        doubles = len(rooms) - len(free)
        if doubles > len(free):
            raise SpecError(f"{bid} floor {label}: {len(rooms)} rooms do not fit in {len(free)} slots")
        if doubles > 0:
            positions = []
            for i, (j, side) in enumerate(free):
                positions += [(j, side, a) for a in ((-2.5, 2.5) if i < doubles else (0.0,))]
        else:
            positions = [(j, side, 0.0) for j, side in (free[(k * len(free)) // len(rooms)]
                                                         for k in range(len(rooms)))]

        for room, (j, side, along) in zip(rooms, positions):
            jitter = self.rng.uniform(-0.5, 0.5)  # rooms are not all exactly the same depth
            p = self.slot_point(junctions[j], side, depth + jitter, along)
            if not inside(p):
                p = self.slot_point(junctions[j], side, depth, along)
            if not inside(p):
                raise SpecError(f"{bid} floor {label}: room slot {(j, side, along)} is outside the footprint")
            num = room.get("num")
            ntype = room.get("type") or ("room" if num else "facility")
            key = num or room.get("key")
            if not key:
                raise SpecError(f"{bid} floor {label}: a room needs 'num' or 'key'")
            node_id = f"{bid}_{f}_{key}"
            aliases = [str(a).format(num=num or "") for a in room.get("aliases", [])]
            if num and num not in aliases:
                aliases.append(num)
            self.add_node(node_id, ntype, p[0], p[1], building=bid, floor=f,
                          name=self.ml(room["name"], f"{node_id} name", num=num or ""),
                          aliases=aliases, category=room.get("category"),
                          room_number=num if ntype == "room" else None,
                          description=self.ml(room.get("description"), f"{node_id} description"),
                          operating_hours=room.get("operating_hours"), contact=room.get("contact"))
            self.add_edge(node_id, jids[j], hint=room.get("hint"))

    # ------------------------------------------------------------------ 5. names
    def qualify_duplicate_names(self):
        """Same-name indoor places (toilets, IT offices, ...) get "(building · floor)" appended."""
        key_lang = self.spec["branding"]["default_language"]
        groups = {}
        for n in self.nodes:
            if n["building"] and n.get("name") and n["type"] != "entrance":
                groups.setdefault(n["name"][key_lang], []).append(n)
        for group in groups.values():
            if len(group) < 2:
                continue
            for n in group:
                b = self.building_by_id[n["building"]]
                q = self.ml(self.t["qualifier"], "qualifier", building=n["building"],
                            floor=b["floor_labels"][str(n["floor"])])
                n["name"] = {lang: n["name"][lang] + q[lang] for lang in self.langs}
        seen = {}
        for n in self.nodes:
            if n.get("name"):
                other = seen.setdefault(n["name"][key_lang], n["id"])
                if other != n["id"]:
                    raise SpecError(f"{n['id']} and {other} share the name {n['name'][key_lang]!r}: rename one")

    def check_highlights(self):
        for h in self.spec["branding"].get("highlights", []):
            if h not in self.node_by_id or not self.node_by_id[h].get("name"):
                raise SpecError(f"highlight {h} is not a named node")

    # ------------------------------------------------------------------ main
    def build(self):
        self.build_buildings()
        self.build_outdoor()
        for sb in self.spec["buildings"]:
            if "indoor" in sb:
                self.build_indoor(sb)
        self.qualify_duplicate_names()
        self.check_highlights()
        return {"model": self.spec.get("model"), "buildings": self.buildings, "nodes": self.nodes,
                "edges": self.edges}


# ---------------------------------------------------------------------- outputs
BRANDING_ORDER = ("name", "short_name", "logo", "primary_color", "accent_color", "languages", "default_language",
                  "walking_speed_mps", "location", "country", "description", "cover_image", "highlights",
                  "university")


def make_branding(spec):
    """branding.json: multilingual fields cut to the school's languages, contract key order."""
    src = {k: v for k, v in spec["branding"].items() if k != "logo_style"}
    langs = src["languages"]
    for key in ("name", "description"):
        if isinstance(src.get(key), dict):
            missing = [lang for lang in langs if not src[key].get(lang)]
            if missing:
                raise SpecError(f"branding.{key}: missing language(s) {missing}")
            src[key] = {lang: src[key][lang] for lang in langs}
    src["logo"] = "logo.png"
    unknown = [k for k in src if k not in BRANDING_ORDER]
    if unknown:
        raise SpecError(f"branding: unknown key(s) {unknown}")
    return {k: src[k] for k in BRANDING_ORDER if k in src}


def make_logo(spec, path):
    """Simple generated logo: a coloured disc with a ring and the short name, no external assets."""
    from PIL import Image, ImageDraw, ImageFont

    style = spec["branding"].get("logo_style", {})
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, size - 4, size - 4), fill=style.get("background", spec["branding"]["primary_color"]))
    draw.ellipse((18, 18, size - 18, size - 18), outline=style.get("ring", "#ffffff"), width=6)
    text = style.get("text", spec["branding"]["short_name"])
    font = None
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"):
        try:
            font = ImageFont.truetype(name, 200 // max(2, len(text)) + 20)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default(size=60)
    draw.text((size / 2, size / 2), text, fill=style.get("foreground", "#ffffff"), font=font, anchor="mm")
    img.save(path)


def entrance_facing(node, building):
    """Which way an entrance faces: the outward normal of the nearest footprint edge."""
    poly = [tuple(p) for p in building["footprint"]]
    a, b = min(geo.edges_of(poly), key=lambda e: geo.project((node["x"], node["y"]), *e)[2])
    return compass(b[1] - a[1], -(b[0] - a[0]))  # CCW polygon: outward = right of the edge


def write_summary(campus, branding, path):
    """Markdown tables for teammates writing test questions and slides."""
    langs = branding["languages"]
    lang_head = {"zh": "中文名", "en": "English name", "ms": "Nama Melayu"}
    nodes = {n["id"]: n for n in campus["nodes"]}
    buildings = {b["id"]: b for b in campus["buildings"]}

    def names(obj):
        return [(obj.get("name") or {}).get(lang, "") for lang in langs]

    def floor_label(n):
        return buildings[n["building"]]["floor_labels"][str(n["floor"])] if n["building"] else "-"

    def row(cells):
        return "| " + " | ".join(str(c).replace("|", "/") for c in cells) + " |"

    def head(cols):
        return [row(cols), row(["---"] * len(cols))]

    doors = {}
    for e in campus["edges"]:
        if e["kind"] == "door":
            ent = e["from"] if nodes[e["from"]]["type"] == "entrance" else e["to"]
            doors[ent] = e
    entrances = {}
    for n in campus["nodes"]:
        if n["type"] == "entrance":
            entrances.setdefault(n["building"], []).append(n)

    facility_count = sum(1 for n in campus["nodes"] if n["type"] in ("room", "facility") and n.get("category"))
    start_points = [n for n in campus["nodes"] if n.get("is_start_point")]
    lines = [f"# {branding['name'][branding['default_language']]} — campus summary", "",
             "Generated by `backend/tools/generate_campus.py` from `backend/tools/specs/`; do not edit by hand.", "",
             f"Buildings: {len(campus['buildings'])} · nodes: {len(campus['nodes'])} · edges: {len(campus['edges'])} · "
             f"facilities: {facility_count} · common starting points: {len(start_points)}", "",
             "Coordinates are metres, x east, y north. Sizes are the footprint's bounding box (L-shaped "
             "buildings are marked).", "",
             "## Buildings", ""]
    lines += head(["id", *[lang_head[lang] for lang in langs], "category", "L × W × H (m)", "appearance",
                   "main entrance faces", "entrances"])
    for b in campus["buildings"]:
        x0, y0, x1, y1 = geo.bbox(b["footprint"])
        size = f"{x1 - x0:g} × {y1 - y0:g} × {b['height_m']:g}" + (" (L)" if len(b["footprint"]) > 4 else "")
        ents = entrances.get(b["id"], [])
        lines.append(row([b["id"], *names(b), b.get("category") or "", size, b.get("appearance", ""),
                          entrance_facing(ents[0], b) if ents else "-", ", ".join(n["id"] for n in ents)]))

    lines += ["", "## Entrances", ""]
    lines += head(["node_id", *[lang_head[lang] for lang in langs], "faces", "step-free door"])
    for bid, ents in entrances.items():
        for n in ents:
            e = doors.get(n["id"])
            lines.append(row([n["id"], *names(n), entrance_facing(n, buildings[bid]),
                              "yes" if e and e["accessible"] else "no (steps)"]))

    lines += ["", "## Common starting points", ""]
    lines += head(["node_id", *[lang_head[lang] for lang in langs], "aliases", "x, y"])
    for n in start_points:
        lines.append(row([n["id"], *names(n), ", ".join(n.get("aliases", [])), f"{n['x']:g}, {n['y']:g}"]))

    lines += ["", "## Highlights (popular destinations)", ""]
    lines += head(["node_id", *[lang_head[lang] for lang in langs], "building", "floor", "category"])
    for h in branding.get("highlights", []):
        n = nodes[h]
        lines.append(row([h, *names(n), n["building"] or "-", floor_label(n), n.get("category") or ""]))

    lines += ["", "## Indoor rooms and facilities", ""]
    lines += head(["building", "floor", "room no.", *[lang_head[lang] for lang in langs], "category", "node_id"])
    for n in campus["nodes"]:
        if n["building"] and n["type"] in ("room", "facility", "toilet"):
            lines.append(row([n["building"], floor_label(n), n.get("room_number") or "", *names(n),
                              n.get("category") or "", n["id"]]))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_json(obj, path):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def load_spec(campus_id, specs_dir=SPECS_DIR):
    with open(Path(specs_dir) / f"{campus_id}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def generate(campus_id, specs_dir=SPECS_DIR, campuses_dir=CAMPUSES_DIR):
    """Build the pack for one spec and write it; returns (pack folder, campus dict)."""
    spec = load_spec(campus_id, specs_dir)
    campus = CampusBuilder(spec).build()
    branding = make_branding(spec)
    pack = Path(campuses_dir) / campus_id
    pack.mkdir(parents=True, exist_ok=True)
    for folder in PACK_FOLDERS:
        (pack / folder).mkdir(exist_ok=True)
        if not any((pack / folder).iterdir()):
            (pack / folder / ".gitkeep").touch()
    write_json(campus, pack / "campus.json")
    write_json(branding, pack / "branding.json")
    make_logo(spec, pack / "logo.png")
    write_summary(campus, branding, pack / "campus_summary.md")
    return pack, campus


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy code page
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("campus_id", help="spec name: backend/tools/specs/<campus_id>.yaml")
    args = parser.parse_args()
    try:
        pack, campus = generate(args.campus_id)
    except SpecError as e:
        print(f"[{args.campus_id}] SPEC ERROR: {e}")
        sys.exit(1)
    starts = sum(1 for n in campus["nodes"] if n.get("is_start_point"))
    print(f"[{args.campus_id}] wrote {pack}: {len(campus['buildings'])} buildings, {len(campus['nodes'])} nodes, "
          f"{len(campus['edges'])} edges, {starts} common starting points")


if __name__ == "__main__":
    main()
