"""In-memory campus packs.

load_all() runs once at startup and loads every folder under campuses/ that contains
campus.json + branding.json. Each pack becomes a Campus object with its own indexes;
services receive the Campus object, so nothing depends on a global "current campus".
"""
import json
from pathlib import Path

REQUIRED_FILES = ("campus.json", "branding.json")

_campuses = {}  # campus_id -> Campus


class Campus:
    """One loaded campus pack: data + branding + lookup indexes (read-only after load)."""

    def __init__(self, campus_id, folder):
        self.id = campus_id
        self.dir = Path(folder)
        self.data = _read_json(self.dir / "campus.json")
        self.branding = _read_json(self.dir / "branding.json")
        self.nodes = {n["id"]: n for n in self.data["nodes"]}
        self.edges = {frozenset((e["from"], e["to"])): e for e in self.data["edges"]}
        self.landmarks = {l["id"]: l for l in self.data["landmarks"]}
        self.buildings = {b["id"]: b for b in self.data["buildings"]}
        # Adjacency list for graph services: node_id -> [(neighbour_id, edge), ...]
        self.adjacency = {nid: [] for nid in self.nodes}
        for e in self.data["edges"]:
            self.adjacency[e["from"]].append((e["to"], e))
            self.adjacency[e["to"]].append((e["from"], e))
        # Per-pack folders
        self.refs_dir = self.dir / "landmark_refs"
        self.test_dir = self.dir / "test"
        self.test_signs_dir = self.dir / "test_signs"
        # CLIP reference index (ref_index.npz) is loaded here once that step exists.
        self.ref_index = None

    # --- lookups ---
    def has_node(self, node_id):
        return node_id in self.nodes

    def get_node(self, node_id):
        return self.nodes.get(node_id)

    def all_nodes(self):
        return list(self.nodes.values())

    def get_edge(self, a, b):
        return self.edges.get(frozenset((a, b)))

    def has_landmark(self, landmark_id):
        return landmark_id in self.landmarks

    def all_landmarks(self):
        return list(self.landmarks.values())

    def get_building(self, building_id):
        return self.buildings.get(building_id)

    def nodes_by_category(self, category):
        return [n for n in self.nodes.values() if n.get("category") == category]

    def require_nodes(self, node_ids):
        """Guard for AI/mock output: every returned place must exist in this campus.json."""
        missing = [n for n in node_ids if n not in self.nodes]
        if missing:
            raise ValueError(f"Unknown node ids in campus {self.id}: {missing}")
        return node_ids

    # --- API views ---
    def logo_url(self):
        return f"/api/campus/logo?campus={self.id}" if self.branding.get("logo") else None

    def summary(self, is_default=False):
        """Entry for GET /api/campuses."""
        b = self.branding
        return {"id": self.id, "name": b["name"], "short_name": b.get("short_name", self.id),
                "primary_color": b.get("primary_color"), "logo_url": self.logo_url(),
                "default": is_default}

    def full(self):
        """Body for GET /api/campus: campus.json plus a "branding" field."""
        return {**self.data, "branding": self.branding}


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_all(campuses_dir):
    """Load every valid pack folder. Returns {campus_id: Campus}."""
    global _campuses
    loaded = {}
    for folder in sorted(Path(campuses_dir).iterdir()):
        if not folder.is_dir():
            continue
        if not all((folder / f).is_file() for f in REQUIRED_FILES):
            print(f"[campus_store] skipping {folder.name}: needs {', '.join(REQUIRED_FILES)}")
            continue
        loaded[folder.name] = Campus(folder.name, folder)
    if not loaded:
        raise RuntimeError(f"No campus packs found in {campuses_dir}")
    _campuses = loaded
    return loaded


def get_campus(campus_id):
    """Campus object for an id, or None if unknown."""
    return _campuses.get(campus_id)


def list_campuses(default_id=None):
    """Summaries of all packs; the one whose id == default_id gets "default": true."""
    return [c.summary(c.id == default_id) for c in _campuses.values()]


def pick(ml, lang):
    """Pick a language from a {"zh","en","ms"} object, falling back to en."""
    if not ml:
        return ""
    return ml.get(lang) or ml.get("en") or ""
