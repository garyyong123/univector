"""Recent searches / recent activity for logged-in users.

Recording is best-effort: a failure here must never break navigation, so errors are logged and swallowed.
"""
from typing import Optional

from flask import current_app
from sqlalchemy import select

from db.models import Building, Facility, RecentActivity, RecentSearch, RouteNode, User
from db.session import db_session
from services.campus_store import Campus


def lookup_building_id(db, campus: Campus, code: Optional[str]) -> Optional[int]:
    if not code:
        return None
    return db.scalar(
        select(Building.building_id).where(Building.campus_id == campus.campus_id, Building.building_code == code)
    )


def lookup_facility_id(db, campus: Campus, node_key: str) -> Optional[int]:
    return db.scalar(
        select(Facility.facility_id)
        .join(RouteNode, Facility.node_id == RouteNode.node_id)
        .where(Facility.campus_id == campus.campus_id, RouteNode.node_key == node_key)
    )


def record_search(user: Optional[User], campus: Campus, query: str) -> None:
    if user is None:
        return
    db = db_session()
    try:
        db.add(RecentSearch(user_id=user.user_id, campus_id=campus.campus_id, search_query=query[:500]))
        db.commit()
    except Exception:  # noqa: BLE001 - best effort
        db.rollback()
        current_app.logger.exception("could not record recent search")


def record_activity(user: Optional[User], campus: Campus, node_key: str) -> None:
    if user is None:
        return
    db = db_session()
    try:
        node = campus.nodes.get(node_key) or {}
        db.add(RecentActivity(
            user_id=user.user_id,
            campus_id=campus.campus_id,
            building_id=lookup_building_id(db, campus, node.get("building")),
            facility_id=lookup_facility_id(db, campus, node_key),
        ))
        db.commit()
    except Exception:  # noqa: BLE001 - best effort
        db.rollback()
        current_app.logger.exception("could not record recent activity")
