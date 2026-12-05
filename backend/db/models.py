"""SQLAlchemy 2.x ORM models.

The same models run on MySQL/MariaDB (production) and SQLite (tests):
- JSON columns use the generic sqlalchemy.JSON type.
- Every MySQL table is InnoDB + utf8mb4 so Chinese names round-trip.
"""
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NODE_TYPES = ("room", "entrance", "junction", "stairs", "lift", "toilet", "facility", "landmark", "outdoor")
EDGE_KINDS = ("walk", "stairs", "lift", "door")
CAMPUS_STATUSES = ("draft", "published", "archived")
ROLES = ("admin", "user")

MYSQL_TABLE_ARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class University(Base):
    __tablename__ = "universities"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    university_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[Optional[str]] = mapped_column(String(100))
    description: Mapped[Optional[str]] = mapped_column(Text)


class Campus(Base):
    __tablename__ = "campuses"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    campus_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.university_id"), nullable=False)
    # slug == campus pack folder name
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    campus_name: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255))
    # optional campus-wide model (e.g. terrain), relative to the pack folder
    model_path: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        Enum(*CAMPUS_STATUSES, name="campus_status"), nullable=False, default="draft"
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    branding: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    university: Mapped[University] = relationship()


class Building(Base):
    __tablename__ = "buildings"
    __table_args__ = (UniqueConstraint("campus_id", "building_code"), MYSQL_TABLE_ARGS)

    building_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False, index=True)
    building_code: Mapped[str] = mapped_column(String(64), nullable=False)  # campus.json buildings[].id
    name: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(64))
    # footprint centroid (x east, y north, z = ground level)
    position_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    position_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    position_z: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    footprint: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    floors: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    floor_labels: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    height_m: Mapped[float] = mapped_column(Float, nullable=False)
    has_indoor: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    model_path: Mapped[Optional[str]] = mapped_column(String(255))  # e.g. "models/A1.glb"
    rotation_deg: Mapped[Optional[float]] = mapped_column(Float)
    appearance: Mapped[Optional[str]] = mapped_column(Text)


class RouteNode(Base):
    __tablename__ = "route_nodes"
    __table_args__ = (UniqueConstraint("campus_id", "node_key"), MYSQL_TABLE_ARGS)

    node_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False, index=True)
    building_id: Mapped[Optional[int]] = mapped_column(ForeignKey("buildings.building_id"))
    node_key: Mapped[str] = mapped_column(String(128), nullable=False)  # campus.json nodes[].id
    type: Mapped[str] = mapped_column(Enum(*NODE_TYPES, name="node_type"), nullable=False)
    floor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    position_x: Mapped[float] = mapped_column(Float, nullable=False)
    position_y: Mapped[float] = mapped_column(Float, nullable=False)
    position_z: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)  # floor * FLOOR_HEIGHT
    name: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    aliases: Mapped[Optional[list[Any]]] = mapped_column(JSON)
    category: Mapped[Optional[str]] = mapped_column(String(64))
    room_number: Mapped[Optional[str]] = mapped_column(String(64))
    landmark_key: Mapped[Optional[str]] = mapped_column(String(64))

    building: Mapped[Optional[Building]] = relationship()


class RouteEdge(Base):
    __tablename__ = "route_edges"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    edge_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False, index=True)
    start_node_id: Mapped[int] = mapped_column(ForeignKey("route_nodes.node_id"), nullable=False)
    end_node_id: Mapped[int] = mapped_column(ForeignKey("route_nodes.node_id"), nullable=False)
    distance_m: Mapped[float] = mapped_column(Float, nullable=False)
    kind: Mapped[str] = mapped_column(Enum(*EDGE_KINDS, name="edge_kind"), nullable=False)
    accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    hint: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)


class Facility(Base):
    __tablename__ = "facilities"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    facility_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False, index=True)
    building_id: Mapped[Optional[int]] = mapped_column(ForeignKey("buildings.building_id"))
    node_id: Mapped[int] = mapped_column(ForeignKey("route_nodes.node_id"), nullable=False)
    facility_name: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    category: Mapped[Optional[str]] = mapped_column(String(64))
    room_number: Mapped[Optional[str]] = mapped_column(String(64))
    floor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    aliases: Mapped[Optional[list[Any]]] = mapped_column(JSON)

    node: Mapped[RouteNode] = relationship()
    building: Mapped[Optional[Building]] = relationship()


class Landmark(Base):
    __tablename__ = "landmarks"
    __table_args__ = (UniqueConstraint("campus_id", "landmark_key"), MYSQL_TABLE_ARGS)

    landmark_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False, index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("route_nodes.node_id"), nullable=False)
    landmark_key: Mapped[str] = mapped_column(String(64), nullable=False)  # campus.json landmarks[].id
    name: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    aliases: Mapped[Optional[list[Any]]] = mapped_column(JSON)
    description: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    model_path: Mapped[Optional[str]] = mapped_column(String(255))
    color: Mapped[Optional[str]] = mapped_column(String(16))
    shape: Mapped[Optional[str]] = mapped_column(String(32))
    size_m: Mapped[Optional[float]] = mapped_column(Float)
    rotation_deg: Mapped[Optional[float]] = mapped_column(Float)

    node: Mapped[RouteNode] = relationship()


class User(Base):
    __tablename__ = "users"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(Enum(*ROLES, name="user_role"), nullable=False, default="user")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class UserSettings(Base):
    __tablename__ = "user_settings"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    setting_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), unique=True, nullable=False)
    theme: Mapped[str] = mapped_column(String(16), nullable=False, default="dark")
    language: Mapped[Optional[str]] = mapped_column(String(8))
    accessible_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class RecentSearch(Base):
    __tablename__ = "recent_searches"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    search_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False)
    search_query: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class RecentActivity(Base):
    __tablename__ = "recent_activity"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    activity_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False)
    building_id: Mapped[Optional[int]] = mapped_column(ForeignKey("buildings.building_id"))
    facility_id: Mapped[Optional[int]] = mapped_column(ForeignKey("facilities.facility_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    building: Mapped[Optional[Building]] = relationship()
    facility: Mapped[Optional[Facility]] = relationship()


class Favourite(Base):
    __tablename__ = "favourites"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    favourite_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.campus_id"), nullable=False)
    building_id: Mapped[Optional[int]] = mapped_column(ForeignKey("buildings.building_id"))
    facility_id: Mapped[Optional[int]] = mapped_column(ForeignKey("facilities.facility_id"))

    building: Mapped[Optional[Building]] = relationship()
    facility: Mapped[Optional[Facility]] = relationship()
