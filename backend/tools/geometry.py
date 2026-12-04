"""Small 2D geometry helpers shared by the campus tools (generator, validator, plotter).

Points are (x, y) tuples in metres; polygons are lists of points (not closed: last != first).
"""
import math

EPS = 1e-9


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def signed_area(poly):
    """Shoelace formula: > 0 for counter-clockwise polygons, < 0 for clockwise."""
    return 0.5 * sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]))


def ensure_ccw(poly):
    return list(poly) if signed_area(poly) > 0 else list(poly)[::-1]


def centroid(poly):
    """Area-weighted centroid of a simple polygon."""
    a = signed_area(poly)
    if abs(a) < EPS:
        return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        f = x1 * y2 - x2 * y1
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    return (cx / (6 * a), cy / (6 * a))


def project(p, a, b):
    """Closest point to p on segment ab. Returns (point, t, distance) with t in [0, 1]."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    q = (a[0] + t * dx, a[1] + t * dy)
    return q, t, dist(p, q)


def edges_of(poly):
    return list(zip(poly, poly[1:] + poly[:1]))


def point_in_polygon(p, poly):
    """Ray casting: count crossings of a horizontal ray from p to the right."""
    x, y = p
    inside = False
    for (x1, y1), (x2, y2) in edges_of(poly):
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xc > x:
                inside = not inside
    return inside


def dist_to_boundary(p, poly):
    return min(project(p, a, b)[2] for a, b in edges_of(poly))


def inside_with_tolerance(p, poly, tol):
    return point_in_polygon(p, poly) or dist_to_boundary(p, poly) <= tol


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segment_intersection(a, b, c, d, eps=1e-7):
    """Intersection of segments ab and cd as (t, u) parameters, or None.

    Touching counts (a T-junction where an endpoint lies on the other segment).
    Parallel / collinear segments return None.
    """
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    denom = r[0] * s[1] - r[1] * s[0]
    if abs(denom) < EPS:
        return None
    ca = (c[0] - a[0], c[1] - a[1])
    t = (ca[0] * s[1] - ca[1] * s[0]) / denom
    u = (ca[0] * r[1] - ca[1] * r[0]) / denom
    if -eps <= t <= 1 + eps and -eps <= u <= 1 + eps:
        return min(1.0, max(0.0, t)), min(1.0, max(0.0, u))
    return None


def segments_distance(a, b, c, d):
    if segment_intersection(a, b, c, d) is not None:
        return 0.0
    return min(project(a, c, d)[2], project(b, c, d)[2], project(c, a, b)[2], project(d, a, b)[2])


def segment_polygon_distance(a, b, poly):
    """0 if the segment touches or enters the polygon, else the smallest gap."""
    if point_in_polygon(a, poly) or point_in_polygon(b, poly):
        return 0.0
    return min(segments_distance(a, b, c, d) for c, d in edges_of(poly))


def polygon_distance(p, q):
    """0 if the polygons overlap or touch, else the smallest gap between their outlines."""
    if point_in_polygon(p[0], q) or point_in_polygon(q[0], p):
        return 0.0
    return min(segments_distance(a, b, c, d) for a, b in edges_of(p) for c, d in edges_of(q))
