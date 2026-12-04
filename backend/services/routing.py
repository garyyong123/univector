"""Routing service.

MOCK: find_route() uses an unweighted breadth-first search (fewest hops, ignores edge lengths)
on the requested campus graph. The real step replaces it with length-weighted Dijkstra.
format_route() is real: it turns any node path into the contract's segments + steps.
All functions take the Campus object explicitly; nothing reads a global campus.
"""
from collections import deque

from services.campus_store import pick

LANGS = ("zh", "en", "ms")


def _bfs(campus, src, is_goal, accessible):
    """MOCK search: first path (fewest edges) from src to a node where is_goal(node) is true."""
    prev = {src: None}
    queue = deque([src])
    while queue:
        cur = queue.popleft()
        if is_goal(campus.get_node(cur)):
            path = []
            while cur is not None:
                path.append(cur)
                cur = prev[cur]
            return path[::-1]
        for nxt, edge in campus.adjacency[cur]:
            if nxt in prev or (accessible and not edge["accessible"]):
                continue
            prev[nxt] = cur
            queue.append(nxt)
    return None


def find_route(campus, src, dst, category, accessible, lang):
    if category:
        goal = lambda n: n.get("category") == category
    else:
        goal = lambda n: n["id"] == dst
    path = _bfs(campus, src, goal, accessible)
    if path is None:
        return None
    campus.require_nodes(path)
    return format_route(campus, path, lang)


def _segment_kind(edge, a, b):
    if edge["kind"] == "door":
        return "enter" if a["building"] is None else "exit"
    return edge["kind"]  # walk | stairs | lift


def build_segments(campus, node_ids):
    """Group consecutive edges into segments; walk edges merge while building/floor stay the same."""
    segments = []
    for a_id, b_id in zip(node_ids, node_ids[1:]):
        a, b = campus.get_node(a_id), campus.get_node(b_id)
        edge = campus.get_edge(a_id, b_id)
        if edge is None:
            raise ValueError(f"No edge between {a_id} and {b_id}")
        kind = _segment_kind(edge, a, b)
        last = segments[-1] if segments else None
        if (kind == "walk" and last and last["kind"] == "walk"
                and last["building"] == a["building"] and last["floor"] == a["floor"]):
            last["node_ids"].append(b_id)
            last["length_m"] = round(last["length_m"] + edge["length_m"], 1)
            if edge.get("hint"):
                last["_hint"] = edge["hint"]
            continue
        seg = {"kind": kind,
               "building": b["building"] if kind == "enter" else a["building"],
               "floor": a["floor"],
               "node_ids": [a_id, b_id],
               "length_m": edge["length_m"]}
        if kind in ("stairs", "lift"):
            seg["to_floor"] = b["floor"]
        if edge.get("hint"):
            seg["_hint"] = edge["hint"]
        segments.append(seg)
    return segments


def _floor_label(campus, building_id, floor):
    b = campus.get_building(building_id) if building_id else None
    return (b or {}).get("floor_labels", {}).get(str(floor), str(floor))


def _step_text(campus, seg):
    """Return {"zh","en","ms"} instruction text for one segment."""
    end = campus.get_node(seg["node_ids"][-1])
    b = campus.get_building(seg["building"]) if seg["building"] else None
    out = {}
    for lang in LANGS:
        name = pick(end["name"], lang)
        bname = pick(b["name"], lang) if b else ""
        k, m = seg["kind"], round(seg["length_m"])
        if k == "walk":
            t = {"zh": f"步行约 {m} 米到{name}", "en": f"Walk about {m} m to {name}",
                 "ms": f"Jalan kira-kira {m} m ke {name}"}[lang]
            if seg.get("_hint"):
                t += ("，" if lang == "zh" else ", ") + pick(seg["_hint"], lang)
        elif k == "enter":
            t = {"zh": f"从{name}进入{bname}", "en": f"Enter {bname} through the {name}",
                 "ms": f"Masuk {bname} melalui {name}"}[lang]
        elif k == "exit":
            t = {"zh": f"离开{bname}，到{name}", "en": f"Leave {bname} to {name}",
                 "ms": f"Keluar dari {bname} ke {name}"}[lang]
        else:
            lbl = _floor_label(campus, seg["building"], seg["to_floor"])
            t = {("stairs", "zh"): f"走楼梯到 {lbl} 层", ("stairs", "en"): f"Take the stairs to level {lbl}",
                 ("stairs", "ms"): f"Guna tangga ke aras {lbl}", ("lift", "zh"): f"乘电梯到 {lbl} 层",
                 ("lift", "en"): f"Take the lift to level {lbl}", ("lift", "ms"): f"Naik lif ke aras {lbl}"}[(k, lang)]
        out[lang] = t
    return out


def format_route(campus, node_ids, lang="en"):
    segments = build_segments(campus, node_ids)
    steps = []
    for seg in segments:
        end = campus.get_node(seg["node_ids"][-1])
        steps.append({"text_all": _step_text(campus, seg), "node_id": end["id"],
                      "building": end["building"], "floor": end["floor"]})
    dest = campus.get_node(node_ids[-1])
    steps.append({"text_all": {l: {"zh": "到达{}", "en": "You have arrived at {}",
                                   "ms": "Anda telah tiba di {}"}[l].format(pick(dest["name"], l))
                               for l in LANGS},
                  "node_id": dest["id"], "building": dest["building"], "floor": dest["floor"]})
    for i, s in enumerate(steps):
        s["index"] = i
        s["text"] = pick(s["text_all"], lang)
    for seg in segments:
        seg.pop("_hint", None)
    return {"to": dest["id"], "node_ids": node_ids,
            "length_m": round(sum(s["length_m"] for s in segments), 1),
            "segments": segments,
            "steps": [{k: s[k] for k in ("index", "text", "text_all", "node_id", "building", "floor")}
                      for s in steps]}
