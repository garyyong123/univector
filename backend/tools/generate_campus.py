"""Generate a campus pack from a YAML school spec.

Usage (from anywhere):
  python backend/tools/generate_campus.py <campus_id>

Reads backend/tools/specs/<campus_id>.yaml and writes into backend/campuses/<campus_id>/:
campus.json, branding.json, logo.png, campus_summary.md and the empty pack folders.
Collected screenshots (landmark_refs/, test/, test_signs/) and models/ are never touched.

Nothing school-specific lives in this file: buildings, roads, rooms, landmarks, names and
every user-visible text template come from the spec, so a new school only needs a new spec.
Output is deterministic (fixed seed from the spec), so re-running gives identical files.

Pipeline:
  1. buildings  -> footprints (CCW), floors, labels, layout sanity checks
  2. roads      -> polylines split at crossings / attachment points / every max_spacing metres
  3. entrances  -> entrance nodes just inside the wall + door edge to the nearest road point
  4. landmarks  -> landmark nodes + short walk spur to the nearest road point
  5. indoors    -> per floor: corridor junctions, core (stairs/lift/toilets), rooms in slots,
                   stairs/lift edges between consecutive modelled floors
  6. names      -> road node names, "(building · floor)" qualifiers for duplicate names
"""
import argparse
import json
import math
import random
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make "tools" importable
from tools import geometry as geo  # noqa: E402

TOOLS_DIR = Path(__file__).resolve().parent
SPECS_DIR = TOOLS_DIR / "specs"
CAMPUSES_DIR = TOOLS_DIR.parent / "campuses"
LANGS = ("zh", "en", "ms")                     # contract: every multilingual field has all three
PACK_FOLDERS = ("landmark_refs", "test", "test_signs", "models", "plots")
SNAP_M = 1.0                                   # road points closer than this become one node
SIDES = {"L": 1, "R": -1}                      # left / right of the corridor direction


class SpecError(Exception):
    """The spec is inconsistent (overlapping buildings, room that does not fit, ...)."""


def default_floor_label(f):
    if f == 0:
        return "G"
    return ("B" if f == -1 else f"B{-f}") if f < 0 else str(f)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def r1(v):
    return round(float(v), 1)


class CampusBuilder:
    def __init__(self, spec):
        self.spec = spec
        self.t = spec["templates"]                 # all user-visible text templates
        self.rng = random.Random(spec.get("seed", 0))
        self.layout = spec.get("layout", {})
        self.nodes, self.node_by_id = [], {}
        self.edges, self.edge_keys = [], set()
        self.buildings, self.building_by_id = [], {}
        self.road_nodes = []                       # outdoor nodes on the road network
        self.areas = []

    # ------------------------------------------------------------------ helpers
    def ml(self, value, **kw):
        """Turn a str or partial {lang: text} into a full {zh, en, ms} dict, formatting
        {placeholders}. kw values may be multilingual dicts (picked per language).
        Languages missing from the spec fall back to English so the contract shape holds."""
        if value is None:
            return None
        if isinstance(value, str):
            value = {"en": value}
        out = {}
        for lang in LANGS:
            text = value.get(lang) or value.get("en")
            if text is None:
                raise SpecError(f"text has no 'en' fallback: {value}")
            args = {k: (v.get(lang) or v.get("en")) if isinstance(v, dict) else v for k, v in kw.items()}
            out[lang] = text.format(**args)
        return out

    def add_node(self, node_id, ntype, name, x, y, building=None, floor=0, aliases=(),
                 category=None, landmark_id=None, room_number=None):
        if node_id in self.node_by_id:
            raise SpecError(f"duplicate node id {node_id}")
        node = {"id": node_id, "type": ntype, "name": name, "aliases": list(aliases),
                "building": building, "floor": floor, "x": r1(x), "y": r1(y)}
        if ntype == "room":
            node["room_number"] = room_number
        node["category"] = category
        node["landmark_id"] = landmark_id
        self.nodes.append(node)
        self.node_by_id[node_id] = node
        return node

    def add_edge(self, a, b, kind="walk", accessible=None, length=None, hint=None):
        if a == b:
            return
        key = frozenset((a, b))
        if key in self.edge_keys:
            return
        self.edge_keys.add(key)
        na, nb = self.node_by_id[a], self.node_by_id[b]
        if length is None:  # walk / door edges use the real distance (validator checks it)
            length = max(0.1, geo.dist((na["x"], na["y"]), (nb["x"], nb["y"])))
        edge = {"from": a, "to": b, "length_m": r1(length), "kind": kind,
                "accessible": kind != "stairs" if accessible is None else bool(accessible)}
        if hint:
            edge["hint"] = self.ml(hint)
        self.edges.append(edge)

    # ------------------------------------------------------------------ 1. buildings
    def build_buildings(self):
        for spec_b in self.spec["buildings"]:
            bid = spec_b["id"]
            if "rect" in spec_b:
                x0, y0, x1, y1 = spec_b["rect"]
                poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            else:
                poly = [tuple(p) for p in spec_b["polygon"]]
            poly = geo.ensure_ccw(poly)
            floors = sorted(spec_b["floors"]) if isinstance(spec_b["floors"], list) else list(range(spec_b["floors"]))
            labels = {str(f): default_floor_label(f) for f in floors}
            labels.update({str(k): v for k, v in spec_b.get("floor_labels", {}).items()})
            above = max(floors) + 1 if max(floors) >= 0 else 1
            b = {"id": bid,
                 "name": self.ml(spec_b.get("name") or self.t["building"], id=bid),
                 "footprint": [[r1(x), r1(y)] for x, y in poly],
                 "floors": floors,
                 "floor_labels": labels,
                 "entrances": [],
                 "has_indoor": "indoor" in spec_b,
                 "height_m": spec_b.get("height_m", above * 4 + 2)}
            self.buildings.append(b)
            self.building_by_id[bid] = b
        self.check_layout()

    def poly(self, bid):
        return [tuple(p) for p in self.building_by_id[bid]["footprint"]]

    def check_layout(self):
        w, h = self.spec["size"]
        gap = self.layout.get("min_building_gap", 15)
        for i, a in enumerate(self.buildings):
            for x, y in a["footprint"]:
                if not (0 <= x <= w and 0 <= y <= h):
                    raise SpecError(f"{a['id']} footprint leaves the {w}x{h} m campus")
            for b in self.buildings[i + 1:]:
                d = geo.polygon_distance(self.poly(a["id"]), self.poly(b["id"]))
                if d < gap:
                    raise SpecError(f"{a['id']} and {b['id']} are {d:.1f} m apart (min {gap})")

    # ------------------------------------------------------------------ 2. roads
    def build_roads(self, attachments):
        """attachments: list of (x, y) points that must get a road node at their projection.
        Returns the road node id for each attachment, in order."""
        roads = self.spec["roads"]
        max_spacing = roads.get("max_spacing", 30)
        segs = []
        for path in roads["paths"]:
            pts = [tuple(p) for p in path]
            segs += [{"a": a, "b": b, "ts": [0.0, 1.0]} for a, b in zip(pts, pts[1:])]

        clearance = self.layout.get("min_road_clearance", 4)
        for s in segs:
            for b in self.buildings:
                d = geo.segment_polygon_distance(s["a"], s["b"], self.poly(b["id"]))
                if d < clearance:
                    raise SpecError(f"road {s['a']}->{s['b']} is {d:.1f} m from {b['id']} (min {clearance})")

        for i, s1 in enumerate(segs):  # crossings and T-junctions
            for s2 in segs[i + 1:]:
                hit = geo.segment_intersection(s1["a"], s1["b"], s2["a"], s2["b"])
                if hit:
                    s1["ts"].append(hit[0])
                    s2["ts"].append(hit[1])

        projected = []
        for p in attachments:  # nearest road point for each entrance / landmark / named point
            best = min(segs, key=lambda s: geo.project(p, s["a"], s["b"])[2])
            q, t, _ = geo.project(p, best["a"], best["b"])
            best["ts"].append(t)
            projected.append(q)

        for s in segs:
            length = geo.dist(s["a"], s["b"])
            pts = [self.lerp(s["a"], s["b"], t) for t in sorted(set(s["ts"]))]
            prev = None
            for p, q in zip(pts, pts[1:]):
                n = max(1, math.ceil(geo.dist(p, q) / max_spacing))
                for k in range(n + 1):
                    node = self.road_node(self.lerp(p, q, k / n))
                    if prev is not None:
                        self.add_edge(prev, node)
                    prev = node
            if length < 0.1:
                raise SpecError(f"zero-length road segment at {s['a']}")
        return [self.road_node(q) for q in projected]

    @staticmethod
    def lerp(a, b, t):
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def road_node(self, p, node_id=None, name=None, aliases=()):
        """Existing road node within SNAP_M of p, else a new one."""
        for n in self.road_nodes:
            if geo.dist(p, (n["x"], n["y"])) < SNAP_M:
                return n["id"]
        node_id = node_id or f"OUT_r{len(self.road_nodes) + 1:03d}"
        node = self.add_node(node_id, "outdoor", name, p[0], p[1], aliases=aliases)
        self.road_nodes.append(node)
        return node_id

    # ------------------------------------------------------------------ 3./4. outdoor features
    def entrance_point(self, bid, at):
        """Snap a spec point onto the footprint outline, then move 0.5 m inside."""
        poly = self.poly(bid)
        q, a, b = min(((geo.project(at, a, b)[0], a, b) for a, b in geo.edges_of(poly)),
                      key=lambda x: geo.dist(at, x[0]))
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        inward = (-dy / length, dx / length)  # CCW polygon: interior is on the left of each edge
        return (q[0] + inward[0] * 0.5, q[1] + inward[1] * 0.5)

    def build_outdoor(self):
        # Named outdoor points (e.g. a main gate) become road nodes with fixed ids.
        for pt in self.spec.get("outdoor_points", []):
            self.road_node(tuple(pt["at"]), node_id=f"OUT_{pt['key']}", name=self.ml(pt["name"]),
                           aliases=pt.get("aliases", []))

        entrance_specs, attach = [], []
        for spec_b in self.spec["buildings"]:
            ents = spec_b.get("entrances", [])
            if not ents:
                raise SpecError(f"building {spec_b['id']} needs at least one entrance")
            if len(ents) > 1 and not all("name" in e for e in ents):
                raise SpecError(f"building {spec_b['id']} has several entrances: give each a name")
            for e in ents:
                p = self.entrance_point(spec_b["id"], tuple(e["at"]))
                entrance_specs.append((spec_b["id"], e, p))
                attach.append(p)
        lm_specs = self.spec["landmarks"]
        attach += [tuple(lm["at"]) for lm in lm_specs]
        attach += [tuple(pt["at"]) for pt in self.spec.get("outdoor_points", [])]

        road_ids = self.build_roads(attach)

        for (bid, e, p), road_id in zip(entrance_specs, road_ids):
            b = self.building_by_id[bid]
            node_id = f"{bid}_0_entrance_{e.get('key', 'main')}"
            name = self.ml(e.get("name") or self.t["entrance"], building=b["name"])
            self.add_node(node_id, "entrance", name, p[0], p[1], building=bid, floor=0,
                          aliases=e.get("aliases", []), category=e.get("category"))
            b["entrances"].append(node_id)
            self.add_edge(node_id, road_id, "door", accessible=e.get("accessible", True), hint=e.get("hint"))

        self.landmarks = []
        for lm, road_id in zip(lm_specs, road_ids[len(entrance_specs):]):
            at = tuple(lm["at"])
            for b in self.buildings:
                if geo.point_in_polygon(at, self.poly(b["id"])):
                    raise SpecError(f"landmark {lm['id']} is inside building {b['id']}")
            road = self.node_by_id[road_id]
            if geo.dist(at, (road["x"], road["y"])) < 1.5:
                raise SpecError(f"landmark {lm['id']} sits on a road: move it at least 1.5 m off")
            node_id = f"OUT_{lm['id']}"
            name = self.ml(lm["name"])
            self.add_node(node_id, "landmark", name, at[0], at[1], aliases=lm.get("aliases", []),
                          landmark_id=lm["id"])
            self.add_edge(node_id, road_id, hint=lm.get("hint"))
            self.landmarks.append({"id": lm["id"], "node_id": node_id, "name": name,
                                   "aliases": lm.get("aliases", []),
                                   "description": self.ml(lm["description"]),
                                   "model": lm.get("model"), "color": lm["color"], "shape": lm["shape"]})

        for area in self.spec.get("areas", []):
            a = {"id": area["id"], "kind": area["kind"],
                 "polygon": [[r1(x), r1(y)] for x, y in geo.ensure_ccw([tuple(p) for p in area["polygon"]])]}
            if area.get("name"):
                a["name"] = self.ml(area["name"])
            self.areas.append(a)

    # ------------------------------------------------------------------ 5. indoors
    def corridor_junctions(self, bid, indoor):
        """Points every 8-12 m along the corridor polyline, with direction and a bend flag."""
        poly = self.poly(bid)
        if "corridor" in indoor:
            path = [tuple(p) for p in indoor["corridor"]]
        else:  # default: one corridor along the long axis, 4 m in from each end
            xs, ys = [p[0] for p in poly], [p[1] for p in poly]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            if max(xs) - min(xs) >= max(ys) - min(ys):
                path = [(min(xs) + 4, cy), (max(xs) - 4, cy)]
            else:
                path = [(cx, min(ys) + 4), (cx, max(ys) - 4)]
        spacing = indoor.get("junction_spacing", 12)
        junctions = []
        for si, (a, b) in enumerate(zip(path, path[1:])):
            length = geo.dist(a, b)
            tangent = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            n = max(1, math.ceil(length / spacing))
            for k in range(0 if si == 0 else 1, n + 1):
                bend = (k == n and si < len(path) - 2)
                junctions.append({"p": self.lerp(a, b, k / n), "t": tangent, "bend": bend})
        return junctions

    def slot_point(self, junction, side, depth, along=0.0):
        tx, ty = junction["t"]
        s = SIDES[side]
        nx, ny = -ty * s, tx * s
        x, y = junction["p"]
        return (x + nx * depth + tx * along, y + ny * depth + ty * along)

    def build_indoor(self, spec_b):
        bid, indoor = spec_b["id"], spec_b["indoor"]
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
                rooms_by_floor[f].append({"num": num, "name": tmpl["name"], "template": tmpl,
                                          "category": tmpl.get("category"), "type": tmpl.get("type")})

        for f in floors:
            label = b["floor_labels"][str(f)]
            jids = []
            for i, j in enumerate(junctions):
                jid = f"{bid}_{f}_c{i + 1:02d}"
                self.add_node(jid, "junction", self.ml(self.t["corridor"], building=bid, floor=label),
                              j["p"][0], j["p"][1], building=bid, floor=f)
                if jids:
                    self.add_edge(jids[-1], jid)
                jids.append(jid)
            for k, (j, p) in enumerate(stairs):
                sid = f"{bid}_{f}_stairs" + ("" if k == 0 else str(k + 1))
                self.add_node(sid, "stairs", self.ml(self.t["stairs"], suffix="" if k == 0 else f" {k + 1}"),
                              p[0], p[1], building=bid, floor=f)
                self.add_edge(sid, jids[j])
            for k, (j, p) in enumerate(lifts):
                lid = f"{bid}_{f}_lift" + ("" if k == 0 else str(k + 1))
                self.add_node(lid, "lift", self.ml(self.t["lift"], suffix="" if k == 0 else f" {k + 1}"),
                              p[0], p[1], building=bid, floor=f)
                self.add_edge(lid, jids[j])
            for key, (j, p) in toilets:
                tid = f"{bid}_{f}_{key}"
                self.add_node(tid, "toilet", self.ml(self.t[key]), p[0], p[1], building=bid, floor=f,
                              aliases=self.t.get(f"{key}_aliases", []), category="toilet")
                self.add_edge(tid, jids[j])
            self.place_rooms(bid, f, rooms_by_floor[f], junctions, jids, free, depth, inside)

        # Entrances (floor 0) join the nearest ground-floor corridor junction.
        for ent in b["entrances"]:
            e = self.node_by_id[ent]
            jid = min((f"{bid}_0_c{i + 1:02d}" for i in range(len(junctions))),
                      key=lambda j: geo.dist((e["x"], e["y"]), (self.node_by_id[j]["x"], self.node_by_id[j]["y"])))
            self.add_edge(ent, jid)

        # Vertical links between consecutive modelled floors (e.g. 3 -> 7 if 4-6 are not modelled).
        stairs_len = self.layout.get("stairs_length_per_floor", 8)
        lift_len = self.layout.get("lift_length", 10)
        for lo, hi in zip(floors, floors[1:]):
            crossed = hi - lo
            for k in range(len(stairs)):
                suffix = "" if k == 0 else str(k + 1)
                self.add_edge(f"{bid}_{lo}_stairs{suffix}", f"{bid}_{hi}_stairs{suffix}", "stairs",
                              accessible=False, length=stairs_len * crossed)
            for k in range(len(lifts)):
                suffix = "" if k == 0 else str(k + 1)
                self.add_edge(f"{bid}_{lo}_lift{suffix}", f"{bid}_{hi}_lift{suffix}", "lift",
                              accessible=True, length=lift_len)

    def place_rooms(self, bid, f, rooms, junctions, jids, free, depth, inside):
        """Spread rooms evenly over the free slots in corridor order; if there are more rooms
        than slots, the first slots take two rooms each (2.5 m either side of the junction)."""
        if not rooms:
            return
        label = self.building_by_id[bid]["floor_labels"][str(f)]
        doubles = len(rooms) - len(free)
        if doubles > len(free):
            raise SpecError(f"{bid} floor {label}: {len(rooms)} rooms do not fit in {len(free)} slots")
        if doubles > 0:
            positions = []
            for i, (j, side) in enumerate(free):
                alongs = (-2.5, 2.5) if i < doubles else (0.0,)
                positions += [(j, side, a) for a in alongs]
        else:
            picks = [free[(k * len(free)) // len(rooms)] for k in range(len(rooms))]
            positions = [(j, side, 0.0) for j, side in picks]

        for room, (j, side, along) in zip(rooms, positions):
            jitter = self.rng.uniform(-0.5, 0.5)  # rooms are not all exactly the same depth
            p = self.slot_point(junctions[j], side, depth + jitter, along)
            if not inside(p):
                p = self.slot_point(junctions[j], side, depth, along)
            if not inside(p):
                raise SpecError(f"{bid} floor {label}: room slot {(j, side, along)} is outside the footprint")
            num = room.get("num")
            ntype = room.get("type") or ("room" if num else "facility")
            name = self.ml(room["name"], num=num or "")
            key = num or room.get("key") or slug(name["en"])
            aliases = [a.format(num=num or "") for a in room.get("aliases", [])]
            if "template" in room:
                aliases += [a.format(num=num) for a in room["template"].get("aliases", [])]
            if num and num not in aliases:
                aliases.append(num)
            node_id = f"{bid}_{f}_{key}"
            self.add_node(node_id, ntype, name, p[0], p[1], building=bid, floor=f,
                          aliases=list(dict.fromkeys(aliases)), category=room.get("category"),
                          room_number=num if ntype == "room" else None)
            self.add_edge(node_id, jids[j], hint=room.get("hint"))

    # ------------------------------------------------------------------ 6. names
    def name_road_nodes(self):
        degree = {}
        for e in self.edges:
            for k in (e["from"], e["to"]):
                degree[k] = degree.get(k, 0) + 1
        for n in self.road_nodes:
            if n["name"] is not None:
                continue
            p = (n["x"], n["y"])
            near = min(self.buildings, key=lambda b: geo.dist_to_boundary(p, self.poly(b["id"])))
            tmpl = self.t["road_junction"] if degree.get(n["id"], 0) >= 3 else self.t["road_path"]
            n["name"] = self.ml(tmpl, near=near["name"])

    def qualify_duplicate_names(self):
        """Same-name facilities (toilets, IT offices, ...) get "(building · floor)" appended."""
        groups = {}
        for n in self.nodes:
            if n["building"] and n["type"] != "junction":
                groups.setdefault(n["name"]["en"], []).append(n)
        for group in groups.values():
            if len(group) < 2:
                continue
            for n in group:
                b = self.building_by_id[n["building"]]
                q = self.ml(self.t["qualifier"], building=n["building"],
                            floor=b["floor_labels"][str(n["floor"])])
                n["name"] = {lang: n["name"][lang] + q[lang] for lang in LANGS}
        seen = {}
        for n in self.nodes:
            if n["building"] and n["type"] != "junction":
                other = seen.setdefault(n["name"]["en"], n["id"])
                if other != n["id"]:
                    raise SpecError(f"{n['id']} and {other} share the name {n['name']['en']!r}: rename one")

    # ------------------------------------------------------------------ main
    def build(self):
        self.build_buildings()
        self.build_outdoor()
        for spec_b in self.spec["buildings"]:
            if "indoor" in spec_b:
                self.build_indoor(spec_b)
        self.name_road_nodes()
        self.qualify_duplicate_names()
        campus = {"meta": self.spec["meta"], "buildings": self.buildings, "nodes": self.nodes,
                  "edges": self.edges, "landmarks": self.landmarks}
        if self.areas:
            campus["areas"] = self.areas  # optional field, see CLAUDE.md
        return campus


# ---------------------------------------------------------------------- outputs
def make_branding(spec):
    """branding.json in contract key order; the name falls back to English for missing languages."""
    b = {k: v for k, v in spec["branding"].items() if k != "logo_style"}
    b["name"] = {lang: b["name"].get(lang) or b["name"]["en"] for lang in LANGS}
    b["logo"] = "logo.png"
    order = ("name", "short_name", "primary_color", "logo", "languages", "default_language", "walking_speed_mps")
    return {**{k: b[k] for k in order if k in b}, **{k: v for k, v in b.items() if k not in order}}


def make_logo(spec, path):
    """Simple generated logo: a coloured disc with the short name, no external assets."""
    from PIL import Image, ImageDraw, ImageFont

    style = spec["branding"].get("logo_style", {})
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bg = style.get("background", spec["branding"]["primary_color"])
    ring = style.get("ring", "#ffffff")
    draw.ellipse((4, 4, size - 4, size - 4), fill=bg)
    draw.ellipse((18, 18, size - 18, size - 18), outline=ring, width=6)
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


def write_summary(campus, branding, path):
    """Markdown tables for teammates writing test sets and slides."""
    labels = {b["id"]: b["floor_labels"] for b in campus["buildings"]}
    lines = [f"# {branding['name']['en']} — campus summary", "",
             "Generated by `backend/tools/generate_campus.py`; do not edit by hand.", "",
             f"Buildings: {len(campus['buildings'])} · nodes: {len(campus['nodes'])} · "
             f"edges: {len(campus['edges'])} · landmarks: {len(campus['landmarks'])}", "",
             "## Landmarks", "", "| id | node_id | 中文名 | English name | Description |", "|---|---|---|---|---|"]
    for lm in campus["landmarks"]:
        lines.append(f"| {lm['id']} | {lm['node_id']} | {lm['name']['zh']} | {lm['name']['en']} | "
                     f"{lm['description']['en']} |")
    lines += ["", "## Buildings", "", "| id | 中文名 | English name | indoor | floors | entrances |",
              "|---|---|---|---|---|---|"]
    for b in campus["buildings"]:
        fl = ", ".join(b["floor_labels"][str(f)] for f in b["floors"])
        lines.append(f"| {b['id']} | {b['name']['zh']} | {b['name']['en']} | {'yes' if b['has_indoor'] else 'no'} "
                     f"| {fl} | {', '.join(b['entrances'])} |")
    nodes = {n["id"]: n for n in campus["nodes"]}
    lines += ["", "## Entrances", "", "| node_id | English name | step-free door |", "|---|---|---|"]
    for e in campus["edges"]:
        if e["kind"] == "door":
            ent = e["from"] if nodes[e["from"]]["type"] == "entrance" else e["to"]
            lines.append(f"| {ent} | {nodes[ent]['name']['en']} | {'yes' if e['accessible'] else 'no (steps)'} |")
    lines += ["", "## Indoor rooms and facilities", "",
              "| building | floor | room no. | 中文名 | English name | category | node_id |",
              "|---|---|---|---|---|---|---|"]
    for n in campus["nodes"]:
        if n["building"] and n["type"] in ("room", "facility", "toilet"):
            lines.append(f"| {n['building']} | {labels[n['building']][str(n['floor'])]} | "
                         f"{n.get('room_number') or ''} | {n['name']['zh']} | {n['name']['en']} | "
                         f"{n.get('category') or ''} | {n['id']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_json(obj, path):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def generate(campus_id, specs_dir=SPECS_DIR, campuses_dir=CAMPUSES_DIR):
    spec_path = Path(specs_dir) / f"{campus_id}.yaml"
    with open(spec_path, encoding="utf-8") as f:
        spec = yaml.safe_load(f)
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
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("campus_id", help="spec name: backend/tools/specs/<campus_id>.yaml")
    args = parser.parse_args()
    try:
        pack, campus = generate(args.campus_id)
    except SpecError as e:
        print(f"[{args.campus_id}] SPEC ERROR: {e}")
        sys.exit(1)
    print(f"[{args.campus_id}] wrote {pack}: {len(campus['buildings'])} buildings, {len(campus['nodes'])} nodes, "
          f"{len(campus['edges'])} edges, {len(campus['landmarks'])} landmarks")


if __name__ == "__main__":
    main()
