"""Route planning using Dijkstra's shortest-path algorithm (minimizing total length_m).

With accessible=True every edge with accessible=false (steps, stairs) is skipped.
Steps refer to places by building names, room names and edge hints (the scene has only buildings);
an unnamed outdoor point is described by the next named place or building further along the route.
"""
import heapq
from typing import Optional

from api import ApiError
from services.campus_store import Campus
from services.text import LANGS, all_langs, text_in

# ---------------------------------------------------------------- search


def _edge_ok(edge: dict, accessible: bool) -> bool:
    return edge["accessible"] or not accessible


def find_path(campus: Campus, start: str, targets: set[str], accessible: bool) -> Optional[list[str]]:
    """Dijkstra shortest path (by length_m) from start to the nearest node in `targets`."""
    dist: dict[str, float] = {start: 0.0}
    parent: dict[str, Optional[str]] = {start: None}
    heap: list[tuple[float, str]] = [(0.0, start)]
    while heap:
        cur_d, node = heapq.heappop(heap)
        if cur_d > dist.get(node, float("inf")):
            continue
        if node in targets:
            path = [node]
            while parent[path[-1]] is not None:
                path.append(parent[path[-1]])
            return path[::-1]
        for nxt, edge in campus.adj.get(node, []):
            if not _edge_ok(edge, accessible):
                continue
            nd = cur_d + float(edge.get("length_m", 0.0))
            if nd < dist.get(nxt, float("inf")):
                dist[nxt] = nd
                parent[nxt] = node
                heapq.heappush(heap, (nd, nxt))
    return None


def _edge_between(campus: Campus, a: str, b: str, accessible: bool) -> dict:
    options = [e for n, e in campus.adj[a] if n == b and _edge_ok(e, accessible)]
    return min(options, key=lambda e: e["length_m"])


# ---------------------------------------------------------------- formatting

def _floor_label(campus: Campus, building: Optional[str], floor: int) -> str:
    b = campus.buildings_by_id.get(building) if building else None
    if b:
        return str(b["floor_labels"].get(str(floor), floor))
    return str(floor)


def _known_name(campus: Campus, node_id: str, lang: str) -> str:
    """The node's own name, else its building's name, else ''."""
    node = campus.nodes[node_id]
    name = text_in(node.get("name"), lang)
    if name:
        return name
    if node.get("building"):
        return text_in(campus.buildings_by_id[node["building"]]["name"], lang, node["building"])
    return ""


def _place_name(campus: Campus, node_id: str, lang: str) -> str:
    return _known_name(campus, node_id, lang) or {"zh": "下一个路口", "en": "the next junction", "ms": "simpang seterusnya"}[lang]


def _walk_target(campus: Campus, end: str, ahead: list[str], lang: str, is_last: bool) -> str:
    """'to X' / 'and arrive at X'; an unnamed outdoor point becomes 'towards <next named place>'."""
    name = _known_name(campus, end, lang)
    if name:
        return {
            "zh": f"到达{name}" if is_last else f"到{name}",
            "en": f"and arrive at {name}" if is_last else f"to {name}",
            "ms": f"dan tiba di {name}" if is_last else f"ke {name}",
        }[lang]
    upcoming = next((n for n in (_known_name(campus, a, lang) for a in ahead) if n), "")
    if upcoming:
        return {"zh": f"朝{upcoming}方向", "en": f"towards {upcoming}", "ms": f"menuju {upcoming}"}[lang]
    target = _place_name(campus, end, lang)
    return {"zh": f"到{target}", "en": f"to {target}", "ms": f"ke {target}"}[lang]


def build_segments(campus: Campus, path: list[str], accessible: bool) -> list[dict]:
    """Group consecutive edges with the same (kind, building, floor) into segments."""
    segments: list[dict] = []
    for a, b in zip(path, path[1:]):
        edge = _edge_between(campus, a, b, accessible)
        na, nb = campus.nodes[a], campus.nodes[b]
        kind = edge["kind"]
        building = na.get("building") or nb.get("building")
        if kind == "walk":
            building = na.get("building")
        floor = na["floor"]
        last = segments[-1] if segments else None
        same = (
            last is not None
            and last["kind"] == kind
            and kind != "door"
            and last["building"] == building
            and (kind in ("stairs", "lift") or last["floor"] == floor)
        )
        if same:
            last["node_ids"].append(b)
            last["length_m"] = round(last["length_m"] + edge["length_m"], 1)
            if kind in ("stairs", "lift"):
                last["to_floor"] = nb["floor"]
            last["_hints"].append(edge.get("hint"))
        else:
            segments.append({
                "kind": kind,
                "building": building,
                "floor": floor,
                "to_floor": nb["floor"] if kind in ("stairs", "lift") else None,
                "node_ids": [a, b],
                "length_m": round(edge["length_m"], 1),
                "_hints": [edge.get("hint")],
                "_entering": kind == "door" and na.get("building") is None,
            })
    return segments


def _step_text(campus: Campus, seg: dict, lang: str, is_last: bool, ahead: list[str]) -> str:
    end = seg["node_ids"][-1]
    target = _place_name(campus, end, lang)
    bname = text_in(campus.buildings_by_id[seg["building"]]["name"], lang, seg["building"]) if seg["building"] else ""
    length = round(seg["length_m"])
    hint = next((text_in(h, lang) for h in seg["_hints"] if h), "")
    if seg["kind"] == "stairs" or seg["kind"] == "lift":
        a = _floor_label(campus, seg["building"], seg["floor"])
        b = _floor_label(campus, seg["building"], seg["to_floor"])
        text = {
            "zh": f"{'走楼梯' if seg['kind'] == 'stairs' else '乘电梯'}从 {a} 层到 {b} 层",
            "en": f"Take the {'stairs' if seg['kind'] == 'stairs' else 'lift'} from floor {a} to floor {b}",
            "ms": f"Naik {'tangga' if seg['kind'] == 'stairs' else 'lif'} dari aras {a} ke aras {b}",
        }[lang]
    elif seg["kind"] == "door":
        if seg["_entering"]:
            text = {"zh": f"进入{bname}", "en": f"Enter {bname}", "ms": f"Masuk ke {bname}"}[lang]
        else:
            text = {"zh": f"离开{bname}", "en": f"Exit {bname}", "ms": f"Keluar dari {bname}"}[lang]
    else:
        # Walking: "... to X", "... towards X", or "... and arrive at X" on the last step.
        where = _walk_target(campus, end, ahead, lang, is_last)
        if seg["building"]:
            fl = _floor_label(campus, seg["building"], seg["floor"])
            text = {
                "zh": f"在{bname} {fl} 层步行约 {length} 米{where}",
                "en": f"Walk about {length} m on floor {fl} of {bname} {where}",
                "ms": f"Jalan kira-kira {length} m di aras {fl} {bname} {where}",
            }[lang]
        else:
            text = {
                "zh": f"沿户外步行约 {length} 米{where}",
                "en": f"Walk about {length} m outdoors {where}",
                "ms": f"Jalan kira-kira {length} m di luar {where}",
            }[lang]
    if hint:
        text += f" ({hint})" if lang != "zh" else f"（{hint}）"
    if is_last and seg["kind"] in ("door", "stairs", "lift"):
        text += {"zh": f"，到达{target}", "en": f", and arrive at {target}", "ms": f", dan tiba di {target}"}[lang]
    return text


def build_route(campus: Campus, path: list[str], accessible: bool, lang: str) -> dict:
    segments = build_segments(campus, path, accessible)
    position = {nid: i for i, nid in enumerate(path)}
    steps = []
    for i, seg in enumerate(segments):
        is_last = i == len(segments) - 1
        ahead = path[position[seg["node_ids"][-1]] + 1:]
        text_all = all_langs(lambda l: _step_text(campus, seg, l, is_last, ahead))
        steps.append({
            "text": text_all[lang],
            "text_all": text_all,
            "node_id": seg["node_ids"][-1],
            "building": seg["building"],
            "floor": seg["floor"],
            "kind": seg["kind"],
        })
    for seg in segments:
        seg.pop("_hints", None)
        seg.pop("_entering", None)
    length = round(sum(s["length_m"] for s in segments), 1)
    return {
        "to": path[-1],
        "node_ids": path,
        "length_m": length,
        "eta_s": int(round(length / campus.walking_speed)),
        "accessible": accessible,
        "segments": segments,
        "steps": steps,
    }


# ---------------------------------------------------------------- entry point

def plan_route(
    campus: Campus,
    from_id: str,
    to_id: Optional[str] = None,
    to_category: Optional[str] = None,
    accessible: bool = False,
    lang: str = "en",
) -> dict:
    if lang not in LANGS:
        lang = "en"
    if from_id not in campus.nodes:
        raise ApiError("unknown_node", f"Unknown start node '{from_id}'.", 404)
    if to_id is not None:
        if to_id not in campus.nodes:
            raise ApiError("unknown_node", f"Unknown destination node '{to_id}'.", 404)
        if to_id == from_id:
            raise ApiError("same_node", "Start and destination are the same place.", 400)
        targets = {to_id}
    else:
        targets = {
            nid for nid, n in campus.nodes.items()
            if n.get("category") == to_category or n.get("type") == to_category
        }
        if not targets:
            raise ApiError("unknown_category", f"No place of category '{to_category}' on this campus.", 404)
        if from_id in targets:
            raise ApiError("same_node", "You are already at that kind of place.", 400)

    path = find_path(campus, from_id, targets, accessible)
    if path is None:
        if accessible and find_path(campus, from_id, targets, False) is not None:
            raise ApiError("no_accessible_path", "There is no step-free route to that place.", 404)
        raise ApiError("no_path", "There is no route to that place.", 404)
    return build_route(campus, path, accessible, lang)
