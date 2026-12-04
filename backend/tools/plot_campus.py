"""Draw a campus pack with matplotlib for visual checking.

Usage (from anywhere):
  python backend/tools/plot_campus.py <campus_id>      # no id = every pack
Writes into backend/campuses/<campus_id>/plots/:
  overview.png                 top-down campus: areas, roads, buildings, entrances, landmarks
  <building>_<floor>.png       one plan per modelled indoor floor
Labels use the English names (matplotlib's default font has no CJK glyphs).
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # file output only, no window
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import geometry as geo  # noqa: E402

CAMPUSES_DIR = Path(__file__).resolve().parent.parent / "campuses"
AREA_COLORS = {"water": "#a9d3f5", "lawn": "#cde8b5", "court": "#f5c89a", "plaza": "#e4e1da"}
NODE_STYLE = {  # type -> (marker, colour, size)
    "room": ("s", "#4a6fa5", 40), "facility": ("D", "#2a9d8f", 40), "toilet": ("P", "#8e44ad", 60),
    "stairs": ("^", "#d35400", 70), "lift": ("v", "#16a085", 70), "entrance": ("*", "#c0392b", 140),
}


def load(campus_id):
    pack = CAMPUSES_DIR / campus_id
    with open(pack / "campus.json", encoding="utf-8") as f:
        campus = json.load(f)
    with open(pack / "branding.json", encoding="utf-8") as f:
        branding = json.load(f)
    return pack, campus, branding


def draw_footprint(ax, b, face, edge, alpha=1.0, z=2):
    ax.add_patch(Polygon(b["footprint"], closed=True, facecolor=face, edgecolor=edge, lw=1.5, alpha=alpha, zorder=z))


def plot_overview(pack, campus, branding):
    nodes = {n["id"]: n for n in campus["nodes"]}
    xs = [p[0] for b in campus["buildings"] for p in b["footprint"]] + [n["x"] for n in nodes.values()]
    ys = [p[1] for b in campus["buildings"] for p in b["footprint"]] + [n["y"] for n in nodes.values()]
    w, h = max(xs) + 10, max(ys) + 10
    fig, ax = plt.subplots(figsize=(16, 16 * h / w))
    ax.set_facecolor("#eef3e8")

    for area in campus.get("areas", []):
        ax.add_patch(Polygon(area["polygon"], closed=True, facecolor=AREA_COLORS.get(area["kind"], "#ddd"),
                             edgecolor="none", zorder=1))
    for e in campus["edges"]:
        a, b = nodes[e["from"]], nodes[e["to"]]
        if a["building"] is None and b["building"] is None:
            # roads: a wide grey band with a thin white centre line
            ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color="#9aa0a6", lw=7, solid_capstyle="round", zorder=2)
            ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color="white", lw=0.8, zorder=3)
        elif e["kind"] == "door":
            ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color="#2e7d32" if e["accessible"] else "#c62828",
                    lw=1.8, ls="--", zorder=3)

    primary = branding.get("primary_color", "#1e6fd9")
    for b in campus["buildings"]:
        draw_footprint(ax, b, primary if b["has_indoor"] else "#b8c1cc", "#37474f", 0.85 if b["has_indoor"] else 1, 4)
        cx, cy = geo.centroid([tuple(p) for p in b["footprint"]])
        ax.text(cx, cy, f"{b['id']}\n{b['name']['en']}" if b["name"]["en"] != f"Block {b['id']}" else b["id"],
                ha="center", va="center", fontsize=9, weight="bold", zorder=6,
                color="white" if b["has_indoor"] else "#263238")

    road = [n for n in nodes.values() if n["type"] == "outdoor"]
    ax.scatter([n["x"] for n in road], [n["y"] for n in road], s=6, color="#555", zorder=4)
    ents = [n for n in nodes.values() if n["type"] == "entrance"]
    ax.scatter([n["x"] for n in ents], [n["y"] for n in ents], marker="*", s=90, color="#c0392b", zorder=7)

    lms = {lm["id"]: lm for lm in campus["landmarks"]}
    for n in nodes.values():
        if n["type"] != "landmark":
            continue
        lm = lms[n["landmark_id"]]
        ax.scatter(n["x"], n["y"], s=130, color=lm["color"], edgecolor="black", lw=1, zorder=8)
        ax.annotate(f"{lm['id']} {lm['name']['en']}", (n["x"], n["y"]), xytext=(5, 5), textcoords="offset points",
                    fontsize=7.5, zorder=9, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
    for n in road:
        if not n["id"].startswith("OUT_r"):  # named outdoor points such as the main gate
            ax.annotate(n["name"]["en"], (n["x"], n["y"]), xytext=(4, -10), textcoords="offset points", fontsize=8,
                        weight="bold", zorder=9)

    legend = [Line2D([], [], color="#9aa0a6", lw=6, label="road / path"),
              Line2D([], [], color="#2e7d32", ls="--", label="step-free door"),
              Line2D([], [], color="#c62828", ls="--", label="door with steps"),
              Line2D([], [], marker="*", color="#c0392b", ls="", ms=10, label="entrance"),
              Line2D([], [], marker="o", color="#888", mec="black", ls="", ms=9, label="landmark")]
    ax.legend(handles=legend, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=9)
    ax.set_xlim(-5, w)
    ax.set_ylim(-5, h)
    ax.set_aspect("equal")
    ax.set_title(f"{branding['name']['en']} — campus overview (metres, north up)")
    ax.grid(color="white", lw=0.5, alpha=0.6)
    fig.tight_layout()
    fig.savefig(pack / "plots" / "overview.png", dpi=110)
    plt.close(fig)


def plot_floor(pack, campus, building, floor):
    nodes = {n["id"]: n for n in campus["nodes"] if n["building"] == building["id"] and n["floor"] == floor}
    label = building["floor_labels"][str(floor)]
    xs = [p[0] for p in building["footprint"]]
    ys = [p[1] for p in building["footprint"]]
    fig, ax = plt.subplots(figsize=(12, 12 * (max(ys) - min(ys) + 20) / (max(xs) - min(xs) + 20)))
    draw_footprint(ax, building, "#f7f4ee", "#37474f", 1, 1)

    for e in campus["edges"]:
        a, b = nodes.get(e["from"]), nodes.get(e["to"])
        if a and b:
            corridor = a["type"] == b["type"] == "junction"
            ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color="#90a4ae" if corridor else "#cfd8dc",
                    lw=6 if corridor else 1.5, solid_capstyle="round", zorder=2)
    for n in nodes.values():
        if n["type"] == "junction":
            ax.scatter(n["x"], n["y"], s=12, color="#607d8b", zorder=3)
            continue
        marker, color, size = NODE_STYLE.get(n["type"], ("o", "#555", 30))
        ax.scatter(n["x"], n["y"], marker=marker, s=size, color=color, zorder=4)
        text = n["name"]["en"].split(" (")[0]
        if n.get("room_number") and n["room_number"] not in text:
            text = f"{n['room_number']} {text}"
        ax.annotate(text, (n["x"], n["y"]), xytext=(4, 4), textcoords="offset points", fontsize=7.5, zorder=5)

    all_nodes = {n["id"]: n for n in campus["nodes"]}
    linked = {all_nodes[e["to"] if e["from"] in nodes else e["from"]]["floor"] for e in campus["edges"]
              if e["kind"] in ("stairs", "lift") and (e["from"] in nodes) != (e["to"] in nodes)}
    other = [building["floor_labels"][str(f)] for f in sorted(linked)]
    ax.set_title(f"{building['id']} {building['name']['en']} — floor {label}"
                 + (f"  (stairs/lift to {', '.join(other)})" if other else ""))
    legend = [Line2D([], [], marker=m, color=c, ls="", ms=8, label=t) for t, (m, c, _) in NODE_STYLE.items()]
    ax.legend(handles=legend, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8)
    ax.set_xlim(min(xs) - 10, max(xs) + 10)
    ax.set_ylim(min(ys) - 10, max(ys) + 10)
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
            plot_floor(pack, campus, b, f)
            count += 1
    print(f"[{campus_id}] wrote {count} plot(s) to {pack / 'plots'}")


if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(p.name for p in CAMPUSES_DIR.iterdir() if (p / "campus.json").is_file())
    for cid in ids:
        plot_pack(cid)
