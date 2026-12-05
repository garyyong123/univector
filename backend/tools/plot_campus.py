"""Draw a campus pack with matplotlib (top-down PNGs) for checking the layout and for slides.

Usage (from the repo root or anywhere):
  python backend/tools/plot_campus.py <campus_id>      # no id = every pack
Writes into backend/campuses/<campus_id>/plots/:
  overview.png                 roads and paths, building outlines, entrances, common starting points
  <building>_<floor>.png       one plan per modelled indoor floor
Labels use the English names when the school has English (matplotlib's default font has no CJK
glyphs), otherwise the school's default language.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # file output only, no window
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make "tools" and "services" importable
from services.categories import category_group  # noqa: E402
from tools import geometry as geo  # noqa: E402

CAMPUSES_DIR = Path(__file__).resolve().parent.parent / "campuses"
NODE_STYLE = {  # type -> (marker, colour, size)
    "room": ("s", "#4a6fa5", 40), "facility": ("D", "#2a9d8f", 40), "toilet": ("P", "#8e44ad", 60),
    "stairs": ("^", "#d35400", 70), "lift": ("v", "#16a085", 70), "entrance": ("*", "#c0392b", 140),
}
BUILDING_FILL = {  # category group colours for the overview (anything else: grey)
    "academic": "#b8c7dc", "library": "#c9b8dc", "accommodation": "#e8d3b0", "food_beverage": "#f2c6a0",
    "administration": "#c6dcc0", "facilities": "#c6dcc0",
}


def load(campus_id):
    pack = CAMPUSES_DIR / campus_id
    with open(pack / "campus.json", encoding="utf-8") as f:
        campus = json.load(f)
    with open(pack / "branding.json", encoding="utf-8") as f:
        branding = json.load(f)
    return pack, campus, branding


def label_lang(branding):
    return "en" if "en" in branding["languages"] else branding["default_language"]


def edge_line(e, nodes):
    """x and y lists of an edge, through its intermediate points."""
    pts = [(nodes[e["from"]]["x"], nodes[e["from"]]["y"]), *[tuple(p) for p in e.get("points") or []],
           (nodes[e["to"]]["x"], nodes[e["to"]]["y"])]
    return [p[0] for p in pts], [p[1] for p in pts]


def label_point(poly):
    """The inside point farthest from the walls (1 m grid): the centre of a rectangle, the middle
    of the widest wing of an L shape (the centroid of an L can sit on its inner corner)."""
    x0, y0, x1, y1 = geo.bbox(poly)
    c = geo.centroid(poly)
    candidates = [(x0 + i, y0 + j) for i in range(int(x1 - x0) + 1) for j in range(int(y1 - y0) + 1)]
    inside = [(p, geo.dist_to_boundary(p, poly)) for p in candidates if geo.point_in_polygon(p, poly)]
    if not inside:
        return c
    best_d = max(d for _, d in inside)
    # ties (a whole band of a rectangle is equally far from the walls): take the one nearest the centroid
    return min((p for p, d in inside if d >= best_d - 0.5), key=lambda p: geo.dist(p, c))


def plot_overview(pack, campus, branding):
    lang = label_lang(branding)
    nodes = {n["id"]: n for n in campus["nodes"]}
    xs = [p[0] for b in campus["buildings"] for p in b["footprint"]] + [n["x"] for n in nodes.values()]
    ys = [p[1] for b in campus["buildings"] for p in b["footprint"]] + [n["y"] for n in nodes.values()]
    x0, y0, x1, y1 = min(xs) - 10, min(ys) - 10, max(xs) + 10, max(ys) + 10
    fig, ax = plt.subplots(figsize=(16, 16 * (y1 - y0) / (x1 - x0)))
    ax.set_facecolor("#dfeed2")  # lawn

    for e in campus["edges"]:
        a, b = nodes[e["from"]], nodes[e["to"]]
        lx, ly = edge_line(e, nodes)
        if a["building"] is None and b["building"] is None:
            # roads: a wide grey band with a thin white centre line; curved paths in a warmer tone
            ax.plot(lx, ly, color="#c9b48a" if e.get("points") else "#9aa0a6", lw=7,
                    solid_capstyle="round", solid_joinstyle="round", zorder=2)
            ax.plot(lx, ly, color="white", lw=0.8, zorder=3)
        elif e["kind"] == "door":
            ax.plot(lx, ly, color="#2e7d32" if e["accessible"] else "#c62828", lw=2, ls="--", zorder=3)

    primary = branding.get("primary_color", "#1e6fd9")
    for b in campus["buildings"]:
        face = BUILDING_FILL.get(category_group(b.get("category")), "#d0d4d8")
        ax.add_patch(Polygon(b["footprint"], closed=True, facecolor=face, edgecolor=primary if b["has_indoor"]
                             else "#37474f", lw=3 if b["has_indoor"] else 1.5, zorder=4))
        cx, cy = label_point([tuple(p) for p in b["footprint"]])
        name = b["name"][lang]
        text = b["id"] if name.endswith(b["id"]) and len(name) > 14 else f"{b['id']}\n{name}"
        ax.text(cx, cy, text + ("\n(indoor)" if b["has_indoor"] else ""), ha="center", va="center",
                fontsize=8.5, weight="bold", zorder=6, color="#263238")

    road = [n for n in nodes.values() if n["type"] == "outdoor"]
    ax.scatter([n["x"] for n in road], [n["y"] for n in road], s=5, color="#555", zorder=4)
    ents = [n for n in nodes.values() if n["type"] == "entrance"]
    ax.scatter([n["x"] for n in ents], [n["y"] for n in ents], marker="*", s=110, color="#c0392b",
               edgecolor="white", lw=0.5, zorder=7)

    for n in road:
        if n.get("is_start_point"):
            ax.scatter(n["x"], n["y"], s=220, marker="o", color=primary, edgecolor="white", lw=2, zorder=8)
            ax.annotate(n["name"][lang], (n["x"], n["y"]), xytext=(8, 6), textcoords="offset points",
                        fontsize=9, weight="bold", zorder=9,
                        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=primary, alpha=0.9))

    legend = [Line2D([], [], color="#9aa0a6", lw=6, label="road"),
              Line2D([], [], color="#c9b48a", lw=6, label="curved garden path"),
              Line2D([], [], color="#2e7d32", ls="--", label="step-free door"),
              Line2D([], [], color="#c62828", ls="--", label="door with steps"),
              Line2D([], [], marker="*", color="#c0392b", ls="", ms=11, label="entrance"),
              Line2D([], [], marker="o", color=primary, mec="white", ls="", ms=12, label="common starting point"),
              Line2D([], [], color=primary, lw=3, label="building with indoor map")]
    ax.legend(handles=legend, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=9)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_title(f"{branding['name'][lang]} — campus overview (metres, x east, y north)")
    ax.grid(color="white", lw=0.5, alpha=0.6)
    fig.tight_layout()
    fig.savefig(pack / "plots" / "overview.png", dpi=110)
    plt.close(fig)


def plot_floor(pack, campus, branding, building, floor):
    lang = label_lang(branding)
    nodes = {n["id"]: n for n in campus["nodes"] if n["building"] == building["id"] and n["floor"] == floor}
    label = building["floor_labels"][str(floor)]
    x0, y0, x1, y1 = geo.bbox(building["footprint"])
    fig, ax = plt.subplots(figsize=(12, max(5, 12 * (y1 - y0 + 20) / (x1 - x0 + 30))))
    ax.add_patch(Polygon(building["footprint"], closed=True, facecolor="#f7f4ee", edgecolor="#37474f", lw=2,
                         zorder=1))

    for e in campus["edges"]:
        a, b = nodes.get(e["from"]), nodes.get(e["to"])
        if a and b:
            corridor = a["type"] == b["type"] == "junction"
            ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color="#90a4ae" if corridor else "#cfd8dc",
                    lw=7 if corridor else 1.5, solid_capstyle="round", zorder=2)
    for n in nodes.values():
        if n["type"] == "junction":
            ax.scatter(n["x"], n["y"], s=14, color="#607d8b", zorder=3)
            continue
        marker, color, size = NODE_STYLE.get(n["type"], ("o", "#555", 30))
        ax.scatter(n["x"], n["y"], marker=marker, s=size, color=color, zorder=4)
        text = n["name"][lang].split(" (")[0]
        if n.get("room_number") and n["room_number"] not in text:
            text = f"{n['room_number']} {text}"
        ax.annotate(text, (n["x"], n["y"]), xytext=(4, 4), textcoords="offset points", fontsize=7.5, zorder=5)

    all_nodes = {n["id"]: n for n in campus["nodes"]}
    linked = {all_nodes[e["to"] if e["from"] in nodes else e["from"]]["floor"] for e in campus["edges"]
              if e["kind"] in ("stairs", "lift") and (e["from"] in nodes) != (e["to"] in nodes)}
    other = [building["floor_labels"][str(f)] for f in sorted(linked)]
    name = building["name"][lang]
    ax.set_title(f"{name if building['id'] in name else building['id'] + ' ' + name} — floor {label}"
                 + (f"  (stairs / lift to {', '.join(other)})" if other else ""))
    legend = [Line2D([], [], marker=m, color=c, ls="", ms=8, label=t) for t, (m, c, _) in NODE_STYLE.items()]
    ax.legend(handles=legend, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8)
    ax.set_xlim(x0 - 8, x1 + 8)
    ax.set_ylim(y0 - 8, y1 + 8)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(pack / "plots" / f"{building['id']}_{label}.png", dpi=100)
    plt.close(fig)


def plot_pack(campus_id):
    pack, campus, branding = load(campus_id)
    (pack / "plots").mkdir(exist_ok=True)
    plot_overview(pack, campus, branding)
    count = 1
    for b in campus["buildings"]:
        floors = sorted({n["floor"] for n in campus["nodes"] if n["building"] == b["id"] and n["type"] != "entrance"})
        for f in floors:
            plot_floor(pack, campus, branding, b, f)
            count += 1
    print(f"[{campus_id}] wrote {count} plot(s) to {pack / 'plots'}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ids = sys.argv[1:] or sorted(p.name for p in CAMPUSES_DIR.iterdir() if (p / "campus.json").is_file())
    for cid in ids:
        plot_pack(cid)
