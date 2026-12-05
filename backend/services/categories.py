"""Category groups: every building / node category belongs to exactly one of eight groups.

The frontend's category buttons are one button per group. The mapping is documented in CLAUDE.md;
a category that is not listed here falls into "other", so a new school can use its own words.
"""
from typing import Optional

GROUPS = (
    "academic",
    "administration",
    "library",
    "accommodation",
    "food_beverage",
    "facilities",
    "transport",
    "other",
)

CATEGORY_GROUPS: dict[str, str] = {
    # academic
    "academic": "academic", "lecture_hall": "academic", "classroom": "academic", "tutorial_room": "academic",
    "lab": "academic", "studio": "academic", "faculty": "academic", "department": "academic",
    # administration
    "administration": "administration", "office": "administration", "registrar": "administration",
    "finance": "administration", "admissions": "administration", "student_service": "administration",
    # library
    "library": "library", "study_room": "library", "reading_room": "library",
    # accommodation
    "accommodation": "accommodation", "residence": "accommodation", "hostel": "accommodation",
    "dormitory": "accommodation",
    # food & beverage
    "food_beverage": "food_beverage", "dining": "food_beverage", "canteen": "food_beverage", "cafe": "food_beverage",
    "restaurant": "food_beverage", "food_court": "food_beverage", "convenience_store": "food_beverage",
    "minimart": "food_beverage",
    # facilities
    "facilities": "facilities", "sports": "facilities", "gym": "facilities", "auditorium": "facilities",
    "hall": "facilities", "clinic": "facilities", "atm": "facilities", "bank": "facilities", "parcel": "facilities",
    "printing": "facilities", "shop": "facilities", "laundry": "facilities", "swimming_pool": "facilities",
    # transport
    "transport": "transport", "parking": "transport", "car_park": "transport", "bus_stop": "transport",
    "drop_off": "transport", "gate": "transport",
    # other
    "other": "other", "toilet": "other", "prayer_room": "other", "lounge": "other",
}


def category_group(category: Optional[str]) -> Optional[str]:
    """The primary group of a category (supports comma-separated multi-category strings)."""
    if not category:
        return None
    primary = category.split(",")[0].strip()
    if not primary:
        return None
    return CATEGORY_GROUPS.get(primary, "other")
