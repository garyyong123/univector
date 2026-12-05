"""Campus pack <-> database: load, validate, import, export.

A campus pack is a folder backend/campuses/<slug>/ with campus.json + branding.json (+ images/models).
Runtime data lives in MySQL; packs are only the import/export format.
The CLI tools in backend/tools/ are thin wrappers around these functions.
"""
import json
import re
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from db.models import (
    EDGE_KINDS,
    NODE_TYPES,
    Building,
    Campus,
    Facility,
    Favourite,
    RecentActivity,
    RecentSearch,
    RouteEdge,
    RouteNode,
    University,
)

FLOOR_HEIGHT = 4.0
SUPPORTED_LANGUAGES = ("zh", "en", "ms")
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
# Model / logo file names: a plain file name, no folders (prevents path tricks).
FILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
CAMPUS_KEYS = ("model", "buildings", "nodes", "edges")  # allowed top-level keys of campus.json
# branding.json keys that are stored in their own campuses columns (not inside campuses.branding)
CAMPUS_INFO_KEYS = ("location", "country", "description", "cover_image")
CONTACT_KEYS = ("phone", "email", "url")


def is_facility_node(node: dict) -> bool:
    """Room / facility nodes with a category get a facilities row (opening hours, contact, description)."""
    return node.get("type") in ("room", "facility") and bool(node.get("category"))


class PackError(Exception):
    """Raised when a pack fails validation; .errors lists every problem found."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors[:5]) + (" ..." if len(errors) > 5 else ""))
        self.errors = errors


# ---------------------------------------------------------------- loading

def load_pack(pack_dir: Path) -> tuple[dict, dict]:
    """Read campus.json and branding.json from a pack folder."""
    pack_dir = Path(pack_dir)
    errors = []
    data = {}
    for name in ("campus.json", "branding.json"):
        path = pack_dir / name
        if not path.is_file():
            errors.append(f"missing {path}")
            continue
        try:
            data[name] = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{name}: invalid JSON ({exc})")
    if errors:
        raise PackError(errors)
    return data["campus.json"], data["branding.json"]


# ---------------------------------------------------------------- validation

def _check_text(obj: Any, where: str, languages: list[str], errors: list[str], required: bool = True) -> None:
    """A multilingual field must be an object holding every language the school offers."""
    if obj is None:
        if required:
            errors.append(f"{where}: missing")
        return
    if not isinstance(obj, dict):
        errors.append(f"{where}: must be an object like {{\"en\": \"...\"}}")
        return
    for lang in languages:
        if not isinstance(obj.get(lang), str) or not obj[lang].strip():
            errors.append(f"{where}: missing language '{lang}'")


def validate_branding(branding: dict) -> list[str]:
    errors: list[str] = []
    langs = branding.get("languages")
    if not isinstance(langs, list) or not langs or any(l not in SUPPORTED_LANGUAGES for l in langs):
        errors.append(f"branding.languages must be a non-empty subset of {list(SUPPORTED_LANGUAGES)}")
        langs = ["en"]
    if branding.get("default_language") not in langs:
        errors.append("branding.default_language must be one of branding.languages")
    _check_text(branding.get("name"), "branding.name", langs, errors)
    if not isinstance(branding.get("short_name"), str) or not branding["short_name"].strip():
        errors.append("branding.short_name: required string")
    for key in ("primary_color", "accent_color"):
        if key in branding and not HEX_COLOR.match(str(branding[key])):
            errors.append(f"branding.{key}: must look like #22d3ee")
    if not HEX_COLOR.match(str(branding.get("primary_color", ""))):
        errors.append("branding.primary_color: required")
    speed = branding.get("walking_speed_mps")
    if not isinstance(speed, (int, float)) or speed <= 0:
        errors.append("branding.walking_speed_mps: must be a positive number")
    logo = branding.get("logo")
    if logo is not None and not FILE_NAME_RE.match(str(logo)):
        errors.append("branding.logo: must be a plain file name such as logo.png")
    cover = branding.get("cover_image")
    if cover is not None and (not FILE_NAME_RE.match(str(cover)) or not str(cover).lower().endswith(IMAGE_EXTS)):
        errors.append("branding.cover_image: must be an image file name such as cover.png")
    for key in ("location", "country"):
        if branding.get(key) is not None and not isinstance(branding[key], str):
            errors.append(f"branding.{key}: must be a string")
    _check_text(branding.get("description"), "branding.description", langs, errors, required=False)
    highlights = branding.get("highlights")
    if highlights is not None and (
        not isinstance(highlights, list) or not all(isinstance(h, str) and h for h in highlights)
    ):
        errors.append("branding.highlights: must be a list of node ids")
    return errors


def _check_points(points: Any) -> bool:
    return isinstance(points, list) and all(
        isinstance(p, list) and len(p) == 2 and all(isinstance(c, (int, float)) for c in p) for p in points
    )


def validate_pack(campus: dict, branding: dict) -> list[str]:
    """Check the basic structure. Returns a list of human-readable errors (empty = valid)."""
    errors = validate_branding(branding)
    langs = branding.get("languages") if isinstance(branding.get("languages"), list) else ["en"]
    langs = [l for l in langs if l in SUPPORTED_LANGUAGES] or ["en"]

    for key in ("buildings", "nodes", "edges"):
        if not isinstance(campus.get(key), list):
            errors.append(f"campus.{key}: must be a list")
    for key in campus:
        if key not in CAMPUS_KEYS:
            errors.append(f"campus.{key}: unknown key (allowed: {', '.join(CAMPUS_KEYS)})")
    if campus.get("model") is not None and not FILE_NAME_RE.match(str(campus["model"])):
        errors.append("campus.model: must be a file name in models/ or null")
    if errors and any(e.startswith("campus.") for e in errors):
        return errors

    # buildings
    buildings: dict[str, dict] = {}
    for i, b in enumerate(campus["buildings"]):
        where = f"buildings[{i}]"
        bid = b.get("id")
        if not isinstance(bid, str) or not bid:
            errors.append(f"{where}.id: required string")
            continue
        where = f"building {bid}"
        if bid in buildings:
            errors.append(f"{where}: duplicate id")
        buildings[bid] = b
        _check_text(b.get("name"), f"{where}.name", langs, errors)
        _check_text(b.get("description"), f"{where}.description", langs, errors, required=False)
        fp = b.get("footprint")
        if not _check_points(fp) or len(fp) < 3:
            errors.append(f"{where}.footprint: needs at least 3 [x, y] points")
        floors = b.get("floors")
        if not isinstance(floors, list) or not floors or not all(isinstance(f, int) for f in floors):
            errors.append(f"{where}.floors: must be a non-empty list of integers")
        labels = b.get("floor_labels")
        if not isinstance(labels, dict) or (isinstance(floors, list) and any(str(f) not in labels for f in floors)):
            errors.append(f"{where}.floor_labels: needs a label for every floor")
        if not isinstance(b.get("height_m"), (int, float)) or b["height_m"] <= 0:
            errors.append(f"{where}.height_m: must be a positive number")
        if not isinstance(b.get("has_indoor"), bool):
            errors.append(f"{where}.has_indoor: must be true or false")
        if b.get("model") is not None and not FILE_NAME_RE.match(str(b["model"])):
            errors.append(f"{where}.model: must be a file name in models/ or null")

    # nodes
    nodes: dict[str, dict] = {}
    for i, n in enumerate(campus["nodes"]):
        nid = n.get("id")
        if not isinstance(nid, str) or not nid:
            errors.append(f"nodes[{i}].id: required string")
            continue
        where = f"node {nid}"
        if nid in nodes:
            errors.append(f"{where}: duplicate id")
        nodes[nid] = n
        if n.get("type") not in NODE_TYPES:
            errors.append(f"{where}.type: must be one of {list(NODE_TYPES)}")
        if not isinstance(n.get("floor"), int):
            errors.append(f"{where}.floor: must be an integer")
        for c in ("x", "y"):
            if not isinstance(n.get(c), (int, float)):
                errors.append(f"{where}.{c}: must be a number")
        bid = n.get("building")
        if bid is not None:
            if bid not in buildings:
                errors.append(f"{where}.building: unknown building '{bid}'")
            elif isinstance(buildings[bid].get("floors"), list) and n.get("floor") not in buildings[bid]["floors"]:
                errors.append(f"{where}.floor: {n.get('floor')} is not a floor of {bid}")
        if "name" in n and n["name"] is not None:
            _check_text(n["name"], f"{where}.name", langs, errors)
        if n.get("aliases") is not None and not isinstance(n["aliases"], list):
            errors.append(f"{where}.aliases: must be a list")
        if n.get("is_start_point") is not None:
            if not isinstance(n["is_start_point"], bool):
                errors.append(f"{where}.is_start_point: must be true or false")
            elif n["is_start_point"] and not n.get("name"):
                errors.append(f"{where}: a common starting point needs a name")
        # description / opening hours / contact are stored on the facilities row
        for key in ("description", "operating_hours", "contact"):
            if n.get(key) is not None and not is_facility_node(n):
                errors.append(f"{where}.{key}: only room / facility nodes with a category can have it")
        _check_text(n.get("description"), f"{where}.description", langs, errors, required=False)
        if n.get("operating_hours") is not None and (
            not isinstance(n["operating_hours"], str) or not n["operating_hours"].strip()
        ):
            errors.append(f"{where}.operating_hours: must be a non-empty string")
        contact = n.get("contact")
        if contact is not None and (
            not isinstance(contact, dict) or not contact
            or any(k not in CONTACT_KEYS or not isinstance(v, str) or not v.strip() for k, v in contact.items())
        ):
            errors.append(f"{where}.contact: must be an object with phone / email / url strings")

    # edges
    for i, e in enumerate(campus["edges"]):
        where = f"edges[{i}] {e.get('from')}->{e.get('to')}"
        a, b = nodes.get(e.get("from")), nodes.get(e.get("to"))
        if a is None:
            errors.append(f"{where}: unknown node '{e.get('from')}'")
        if b is None:
            errors.append(f"{where}: unknown node '{e.get('to')}'")
        kind = e.get("kind")
        if kind not in EDGE_KINDS:
            errors.append(f"{where}.kind: must be one of {list(EDGE_KINDS)}")
        if not isinstance(e.get("length_m"), (int, float)) or e["length_m"] < 0:
            errors.append(f"{where}.length_m: must be a non-negative number")
        if not isinstance(e.get("accessible"), bool):
            errors.append(f"{where}.accessible: must be true or false")
        if e.get("hint") is not None:
            _check_text(e["hint"], f"{where}.hint", langs, errors)
        if e.get("points") is not None and not _check_points(e["points"]):
            errors.append(f"{where}.points: must be a list of [x, y] points")
        if a and b:
            if a.get("floor") != b.get("floor") and kind not in ("stairs", "lift"):
                errors.append(f"{where}: different floors connect only through stairs or lift")
            if (a.get("building") is None) != (b.get("building") is None) and kind != "door":
                errors.append(f"{where}: inside and outside connect only through a door edge")

    # highlights ("popular destinations" on the campus overview) must be named nodes
    highlights = branding.get("highlights") if isinstance(branding.get("highlights"), list) else []
    for h in highlights:
        if isinstance(h, str) and h not in nodes:
            errors.append(f"branding.highlights: unknown node '{h}'")
        elif isinstance(h, str) and not nodes[h].get("name"):
            errors.append(f"branding.highlights: node '{h}' has no name")
    return errors


# ---------------------------------------------------------------- import

def _model_path(name: Optional[str]) -> Optional[str]:
    return f"models/{name}" if name else None


def _model_name(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    return path[len("models/"):] if path.startswith("models/") else path


def _centroid(points: list[list[float]]) -> tuple[float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def delete_campus_rows(session: Session, campus_id: int) -> None:
    """Delete one campus and everything that points at it (child tables first)."""
    for model in (Favourite, RecentActivity, RecentSearch, Facility, RouteEdge):
        session.execute(delete(model).where(model.campus_id == campus_id))
    session.execute(delete(RouteNode).where(RouteNode.campus_id == campus_id))
    session.execute(delete(Building).where(Building.campus_id == campus_id))
    session.execute(delete(Campus).where(Campus.campus_id == campus_id))
    session.flush()


def _get_or_create_university(session: Session, branding: dict) -> University:
    info = branding.get("university") or {}
    name = info.get("name") or branding["name"].get("en") or branding["short_name"]
    uni = session.scalar(select(University).where(University.name == name))
    if uni is None:
        uni = University(name=name, country=info.get("country"), description=info.get("description"))
        session.add(uni)
        session.flush()
    return uni


def import_pack(
    session: Session,
    slug: str,
    pack_dir: Path,
    publish: bool = False,
    make_default: bool = False,
) -> Campus:
    """Validate and import one pack inside the caller's transaction.

    The caller commits; on any exception the caller rolls back, so nothing is left behind.
    An existing campus with the same slug is deleted first (in the same transaction).
    Status / default flag of a re-imported campus are kept unless publish / make_default ask otherwise.
    """
    if not SLUG_RE.match(slug):
        raise PackError([f"invalid slug '{slug}' (lowercase letters, digits, - and _)"])
    campus_data, branding = load_pack(pack_dir)
    errors = validate_pack(campus_data, branding)
    if errors:
        raise PackError(errors)

    old = session.scalar(select(Campus).where(Campus.slug == slug))
    status = "published" if publish else (old.status if old else "draft")
    is_default = True if make_default else (old.is_default if old else False)
    if old is not None:
        delete_campus_rows(session, old.campus_id)

    if is_default:
        for other in session.scalars(select(Campus).where(Campus.is_default.is_(True))):
            other.is_default = False

    uni = _get_or_create_university(session, branding)
    default_lang = branding["default_language"]
    campus = Campus(
        university_id=uni.university_id,
        slug=slug,
        campus_name=branding["name"].get(default_lang) or branding["short_name"],
        location=branding.get("location"),
        country=branding.get("country"),
        description=branding.get("description"),
        cover_image=branding.get("cover_image"),
        model_path=_model_path(campus_data.get("model")),
        status=status,
        is_default=is_default,
        # campus info lives in its own columns; export merges it back into branding.json
        branding={k: v for k, v in branding.items() if k not in CAMPUS_INFO_KEYS},
    )
    session.add(campus)
    session.flush()

    buildings: dict[str, Building] = {}
    for b in campus_data["buildings"]:
        cx, cy = _centroid(b["footprint"])
        row = Building(
            campus_id=campus.campus_id,
            building_code=b["id"],
            name=b["name"],
            category=b.get("category"),
            position_x=cx,
            position_y=cy,
            position_z=0.0,
            footprint=b["footprint"],
            floors=b["floors"],
            floor_labels={str(k): v for k, v in b["floor_labels"].items()},
            height_m=b["height_m"],
            has_indoor=b["has_indoor"],
            model_path=_model_path(b.get("model")),
            rotation_deg=b.get("rotation_deg"),
            appearance=b.get("appearance"),
            description=b.get("description"),
        )
        session.add(row)
        buildings[b["id"]] = row
    session.flush()

    nodes: dict[str, RouteNode] = {}
    for n in campus_data["nodes"]:
        building = buildings.get(n["building"]) if n.get("building") else None
        row = RouteNode(
            campus_id=campus.campus_id,
            building_id=building.building_id if building else None,
            node_key=n["id"],
            type=n["type"],
            floor=n["floor"],
            position_x=n["x"],
            position_y=n["y"],
            position_z=n["floor"] * FLOOR_HEIGHT,
            name=n.get("name"),
            aliases=n.get("aliases"),
            category=n.get("category"),
            room_number=n.get("room_number"),
            is_start_point=bool(n.get("is_start_point")),
        )
        session.add(row)
        nodes[n["id"]] = row
    session.flush()

    for e in campus_data["edges"]:
        session.add(RouteEdge(
            campus_id=campus.campus_id,
            start_node_id=nodes[e["from"]].node_id,
            end_node_id=nodes[e["to"]].node_id,
            distance_m=e["length_m"],
            kind=e["kind"],
            accessible=e["accessible"],
            hint=e.get("hint"),
            points=e.get("points"),
        ))

    # Every room / facility node with a category also becomes a facilities row.
    for n in campus_data["nodes"]:
        if is_facility_node(n):
            session.add(_facility_row(campus.campus_id, nodes[n["id"]], n))
    session.flush()
    return campus


def _facility_row(campus_id: int, node: RouteNode, n: dict) -> Facility:
    return Facility(
        campus_id=campus_id,
        building_id=node.building_id,
        node_id=node.node_id,
        facility_name=n.get("name"),
        category=n["category"],
        room_number=n.get("room_number"),
        floor=n["floor"],
        description=n.get("description"),
        aliases=n.get("aliases"),
        operating_hours=n.get("operating_hours"),
        contact=n.get("contact"),
    )


# ---------------------------------------------------------------- export

def _num(value: Optional[float]) -> Optional[float]:
    """Write 60.0 as 60 so exported JSON stays tidy."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _drop_none(d: dict) -> dict:
    return {k: v for k, v in d.items() if v is not None}


def campus_to_dict(session: Session, campus: Campus) -> tuple[dict, dict]:
    """Rebuild (campus.json, branding.json) contents for one campus row."""
    cid = campus.campus_id
    building_rows = session.scalars(
        select(Building).where(Building.campus_id == cid).order_by(Building.building_id)
    ).all()
    code_by_id = {b.building_id: b.building_code for b in building_rows}
    node_rows = session.scalars(
        select(RouteNode).where(RouteNode.campus_id == cid).order_by(RouteNode.node_id)
    ).all()
    key_by_id = {n.node_id: n.node_key for n in node_rows}
    edge_rows = session.scalars(
        select(RouteEdge).where(RouteEdge.campus_id == cid).order_by(RouteEdge.edge_id)
    ).all()
    facility_rows = {
        f.node_id: f for f in session.scalars(select(Facility).where(Facility.campus_id == cid))
    }

    buildings = [
        {
            "id": b.building_code,
            "name": b.name,
            "category": b.category,
            "footprint": [[_num(float(x)), _num(float(y))] for x, y in b.footprint],
            "floors": b.floors,
            "floor_labels": b.floor_labels,
            "height_m": _num(b.height_m),
            "has_indoor": b.has_indoor,
            "model": _model_name(b.model_path),
            "rotation_deg": _num(b.rotation_deg),
            "appearance": b.appearance,
            "description": b.description,
        }
        for b in building_rows
    ]
    nodes = []
    for n in node_rows:
        node = {
            "id": n.node_key,
            "type": n.type,
            "building": code_by_id.get(n.building_id) if n.building_id else None,
            "floor": n.floor,
            "x": _num(n.position_x),
            "y": _num(n.position_y),
        }
        facility = facility_rows.get(n.node_id)
        node.update(_drop_none({
            "name": n.name,
            "aliases": n.aliases,
            "category": n.category,
            "room_number": n.room_number,
            "is_start_point": True if n.is_start_point else None,  # written only when true
            "description": facility.description if facility else None,
            "operating_hours": facility.operating_hours if facility else None,
            "contact": facility.contact if facility else None,
        }))
        nodes.append(node)
    edges = []
    for e in edge_rows:
        edge = {
            "from": key_by_id[e.start_node_id],
            "to": key_by_id[e.end_node_id],
            "kind": e.kind,
            "length_m": _num(e.distance_m),
            "accessible": e.accessible,
        }
        if e.hint:
            edge["hint"] = e.hint
        if e.points:
            edge["points"] = e.points
        edges.append(edge)
    data: dict[str, Any] = {}
    if campus.model_path:
        data["model"] = _model_name(campus.model_path)
    data.update({"buildings": buildings, "nodes": nodes, "edges": edges})
    branding = dict(campus.branding)
    for key in CAMPUS_INFO_KEYS:
        value = getattr(campus, key)
        if value is not None:
            branding[key] = value
    return data, branding


def export_pack(session: Session, slug: str, out_dir: Path) -> Path:
    """Write campus.json + branding.json for `slug` into out_dir (created if needed)."""
    campus = session.scalar(select(Campus).where(Campus.slug == slug))
    if campus is None:
        raise PackError([f"campus '{slug}' is not in the database"])
    data, branding = campus_to_dict(session, campus)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "campus.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "branding.json").write_text(json.dumps(branding, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_dir
