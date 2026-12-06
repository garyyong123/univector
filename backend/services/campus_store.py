"""In-memory campus store.

At startup every *published* campus is loaded from MySQL into a Campus object.
All later service functions take a Campus object and never query the database themselves.
"""
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock
from typing import Any, Callable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import Campus as CampusRow
from services.campus_pack import campus_to_dict, is_facility_node
from services.categories import category_group


@dataclass
class Campus:
    slug: str
    campus_id: int
    status: str
    is_default: bool
    branding: dict                    # branding.json incl. location / country / description / cover_image
    pack_dir: Path
    model: Optional[str]
    buildings: list[dict]
    nodes: dict[str, dict]            # node id -> node (pack format)
    edges: list[dict]
    university: str = ""
    campus_name: str = ""
    buildings_by_id: dict[str, dict] = field(default_factory=dict)
    # adjacency list: node id -> [(neighbour id, edge)]; edges are undirected
    adj: dict[str, list[tuple[str, dict]]] = field(default_factory=dict)

    @classmethod
    def from_pack_dict(cls, row: CampusRow, data: dict, branding: dict, pack_dir: Path) -> "Campus":
        nodes = {n["id"]: n for n in data["nodes"]}
        adj: dict[str, list[tuple[str, dict]]] = {nid: [] for nid in nodes}
        for e in data["edges"]:
            adj[e["from"]].append((e["to"], e))
            adj[e["to"]].append((e["from"], e))
        return cls(
            slug=row.slug,
            campus_id=row.campus_id,
            status=row.status,
            is_default=row.is_default,
            branding=branding,
            pack_dir=pack_dir,
            model=data.get("model"),
            buildings=data["buildings"],
            nodes=nodes,
            edges=data["edges"],
            university=row.university.name if row.university else "",
            campus_name=row.campus_name,
            buildings_by_id={b["id"]: b for b in data["buildings"]},
            adj=adj,
        )

    @property
    def languages(self) -> list[str]:
        return list(self.branding.get("languages") or ["en"])

    @property
    def walking_speed(self) -> float:
        return float(self.branding.get("walking_speed_mps") or 1.2)

    @property
    def facility_count(self) -> int:
        """Number of facilities rows (room / facility nodes with a category)."""
        return sum(1 for n in self.nodes.values() if is_facility_node(n))

    @property
    def start_point_ids(self) -> list[str]:
        """Common starting points (main gate, bus stop, ...), in campus order."""
        return [nid for nid, n in self.nodes.items() if n.get("is_start_point")]

    @property
    def highlight_ids(self) -> list[str]:
        """Popular destinations from branding.highlights (validated to exist on import)."""
        return [h for h in self.branding.get("highlights") or [] if h in self.nodes]

    def category_groups(self) -> dict[str, str]:
        """{category: group} for every building / node category used on this campus (including multi-category tokens)."""
        raw = {b.get("category") for b in self.buildings} | {n.get("category") for n in self.nodes.values()}
        cats: set[str] = set()
        for entry in raw:
            if not entry:
                continue
            cats.add(entry)
            for part in entry.split(","):
                token = part.strip()
                if token:
                    cats.add(token)
        return {c: category_group(c) for c in sorted(cats)}

    def to_json(self) -> dict[str, Any]:
        """Full campus for the 3D scene (GET /api/campus). The scene contains only buildings."""
        return {
            "slug": self.slug,
            "model": self.model,
            "buildings": self.buildings,
            "nodes": list(self.nodes.values()),
            "edges": self.edges,
            "category_groups": self.category_groups(),
            "branding": self.branding,
        }


class CampusStore:
    """Holds the published campuses. One instance per Flask app (app.extensions['campus_store'])."""

    def __init__(self, session_factory: Callable[[], Session], campuses_dir: Path):
        self._session_factory = session_factory
        self.campuses_dir = Path(campuses_dir)
        self._campuses: dict[str, Campus] = {}
        self._default: Optional[str] = None
        self._lock = RLock()

    # -- loading
    def _build(self, session: Session, row: CampusRow) -> Campus:
        data, branding = campus_to_dict(session, row)
        return Campus.from_pack_dict(row, data, branding, self.campuses_dir / row.slug)

    def load_all(self) -> None:
        session = self._session_factory()
        try:
            rows = session.scalars(
                select(CampusRow).where(CampusRow.status == "published").order_by(CampusRow.slug)
            ).all()
            campuses = {row.slug: self._build(session, row) for row in rows}
        finally:
            session.close()
        with self._lock:
            self._campuses = campuses
            self._refresh_default()

    def reload_campus(self, slug: str) -> Optional[Campus]:
        """Re-read one campus (after import / publish / unpublish). Returns it if published."""
        session = self._session_factory()
        try:
            row = session.scalar(select(CampusRow).where(CampusRow.slug == slug))
            campus = self._build(session, row) if row is not None and row.status == "published" else None
            # the default flag may have moved to / from another campus
            defaults = set(session.scalars(select(CampusRow.slug).where(CampusRow.is_default.is_(True))))
        finally:
            session.close()
        with self._lock:
            if campus is None:
                self._campuses.pop(slug, None)
            else:
                self._campuses[slug] = campus
            for c in self._campuses.values():
                c.is_default = c.slug in defaults
            self._refresh_default()
        return campus

    def load_unpublished(self, slug: str) -> Optional[Campus]:
        """Admins may preview a draft / archived campus; it is read on demand and not cached."""
        session = self._session_factory()
        try:
            row = session.scalar(select(CampusRow).where(CampusRow.slug == slug))
            return self._build(session, row) if row is not None else None
        finally:
            session.close()

    def _refresh_default(self) -> None:
        defaults = [c.slug for c in self._campuses.values() if c.is_default]
        if defaults:
            self._default = defaults[0]
        else:
            self._default = min(self._campuses) if self._campuses else None

    # -- queries
    def get_campus(self, slug: str) -> Optional[Campus]:
        return self._campuses.get(slug)

    def list_campuses(self) -> list[Campus]:
        return [self._campuses[s] for s in sorted(self._campuses)]

    def default_slug(self) -> Optional[str]:
        return self._default


# Module-level helpers so services can call get_campus(slug) etc. without passing the store around.
_store: Optional[CampusStore] = None


def init_store(store: CampusStore) -> CampusStore:
    global _store
    _store = store
    store.load_all()
    return store


def _require_store() -> CampusStore:
    if _store is None:
        raise RuntimeError("campus store not initialised")
    return _store


def get_campus(slug: str) -> Optional[Campus]:
    return _require_store().get_campus(slug)


def list_campuses() -> list[Campus]:
    return _require_store().list_campuses()


def default_slug() -> Optional[str]:
    return _require_store().default_slug()


def reload_campus(slug: str) -> Optional[Campus]:
    return _require_store().reload_campus(slug)


def get_store() -> CampusStore:
    return _require_store()
