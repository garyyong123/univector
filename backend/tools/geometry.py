"""Small 2D geometry helpers shared by the campus tools (generator, validator, plotter).

Points are (x, y) tuples in metres; polygons are lists of points (not closed: last != first).
Polylines are lists of points walked in order.
"""
import math

EPS = 1e-9


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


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


def bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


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


# ---------------------------------------------------------------- polylines and curves

def polyline_length(pts):
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def bezier(ctrl, samples):
    """Points of a quadratic (3 control points) or cubic (4) Bezier curve, both ends included.

    B(t) is a weighted average of the control points (Bernstein polynomials), so the curve starts
    at ctrl[0], ends at ctrl[-1] and always stays inside the convex hull of the control points.
    """
    n = len(ctrl) - 1
    out = []
    for k in range(samples + 1):
        t = k / samples
        w = [math.comb(n, i) * (1 - t) ** (n - i) * t ** i for i in range(n + 1)]
        out.append((sum(wi * p[0] for wi, p in zip(w, ctrl)), sum(wi * p[1] for wi, p in zip(w, ctrl))))
    return out


class Polyline:
    """A polyline with arc-length parameterisation: s = metres walked from the first point."""

    def __init__(self, pts):
        self.pts = [tuple(p) for p in pts]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + dist(a, b))
        self.length = self.cum[-1]

    def segments(self):
        """(segment index, a, b) for every piece."""
        return [(i, a, b) for i, (a, b) in enumerate(zip(self.pts, self.pts[1:]))]

    def at(self, s):
        """Point at arc length s (clamped to the ends)."""
        s = max(0.0, min(self.length, s))
        for i in range(len(self.pts) - 1):
            if s <= self.cum[i + 1] or i == len(self.pts) - 2:
                seg = self.cum[i + 1] - self.cum[i]
                return lerp(self.pts[i], self.pts[i + 1], 0.0 if seg < EPS else (s - self.cum[i]) / seg)
        return self.pts[-1]

    def project(self, p):
        """Closest point on the polyline: (point, s, distance)."""
        best = None
        for i, a, b in self.segments():
            q, t, d = project(p, a, b)
            if best is None or d < best[2]:
                best = (q, self.cum[i] + t * (self.cum[i + 1] - self.cum[i]), d)
        return best

    def sub(self, s0, s1):
        """The piece between arc lengths s0 < s1, as a point list (inner vertices included)."""
        pts = [self.at(s0)]
        pts += [p for p, c in zip(self.pts, self.cum) if s0 + 1e-6 < c < s1 - 1e-6]
        pts.append(self.at(s1))
        return pts
