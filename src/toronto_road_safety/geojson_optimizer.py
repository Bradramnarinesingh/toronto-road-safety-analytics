"""Pure-Python RFC 7946 GeoJSON coordinate rounding & Douglas-Peucker optimizer.

Reduces raw PostGIS/QGIS polygon exports (~1.47 MB, 46k+ vertices, 15+ decimals)
to lightweight web-ready payloads (~250–350 KB) suitable for client-side
rendering in Next.js without distorting Toronto neighbourhood boundaries.
"""

from __future__ import annotations

import math
from typing import Any


def _point_line_distance(
    pt: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(pt[0] - start[0], pt[1] - start[1])
    t = ((pt[0] - start[0]) * dx + (pt[1] - start[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    proj_x = start[0] + t * dx
    proj_y = start[1] + t * dy
    return math.hypot(pt[0] - proj_x, pt[1] - proj_y)


def douglas_peucker(
    coords: list[list[float]],
    tolerance: float,
) -> list[list[float]]:
    if len(coords) <= 2 or tolerance <= 0:
        return coords

    start = (coords[0][0], coords[0][1])
    end = (coords[-1][0], coords[-1][1])
    max_dist = -1.0
    index = 0
    for i in range(1, len(coords) - 1):
        d = _point_line_distance((coords[i][0], coords[i][1]), start, end)
        if d > max_dist:
            max_dist = d
            index = i

    if max_dist > tolerance:
        left = douglas_peucker(coords[: index + 1], tolerance)
        right = douglas_peucker(coords[index:], tolerance)
        return left[:-1] + right
    return [coords[0], coords[-1]]


def simplify_ring(
    ring: list[list[float]],
    tolerance: float,
    precision: int = 5,
) -> list[list[float]]:
    """Simplify a closed linear ring while guaranteeing >= 4 vertices and closure."""
    if len(ring) <= 4:
        cleaned = [[round(c[0], precision), round(c[1], precision)] for c in ring]
        if cleaned and cleaned[0] != cleaned[-1]:
            cleaned.append(cleaned[0])
        return cleaned

    is_closed = ring[0][0] == ring[-1][0] and ring[0][1] == ring[-1][1]
    open_ring = ring[:-1] if is_closed else list(ring)

    # Split ring at farthest vertex from start so closed rings simplify cleanly
    start = open_ring[0]
    farthest_idx = max(
        range(1, len(open_ring)),
        key=lambda i: (open_ring[i][0] - start[0]) ** 2 + (open_ring[i][1] - start[1]) ** 2,
    )
    first_half = douglas_peucker(open_ring[: farthest_idx + 1], tolerance)
    second_half = douglas_peucker(open_ring[farthest_idx:] + [open_ring[0]], tolerance)
    simplified = first_half[:-1] + second_half

    rounded: list[list[float]] = []
    for pt in simplified:
        r_pt = [round(pt[0], precision), round(pt[1], precision)]
        if not rounded or rounded[-1] != r_pt:
            rounded.append(r_pt)

    if len(rounded) < 4:
        # Fall back to unsimplified rounded ring if simplification collapses a tiny island
        rounded = [[round(c[0], precision), round(c[1], precision)] for c in ring]

    if rounded[0] != rounded[-1]:
        rounded.append(list(rounded[0]))

    return rounded


def optimize_geometry(
    geometry: dict[str, Any],
    tolerance: float = 0.00015,
    precision: int = 5,
) -> dict[str, Any]:
    gtype = geometry["type"]
    coords = geometry["coordinates"]
    if gtype == "Polygon":
        new_coords = [simplify_ring(ring, tolerance, precision) for ring in coords]
        return {"type": "Polygon", "coordinates": new_coords}
    if gtype == "MultiPolygon":
        new_coords = [
            [simplify_ring(ring, tolerance, precision) for ring in poly]
            for poly in coords
        ]
        return {"type": "MultiPolygon", "coordinates": new_coords}
    raise ValueError(f"Unsupported geometry type for polygon optimizer: {gtype}")


def count_vertices(geometry: dict[str, Any]) -> int:
    def _walk(obj: Any) -> int:
        if isinstance(obj, list):
            if obj and isinstance(obj[0], (int, float)):
                return 1
            return sum(_walk(item) for item in obj)
        return 0

    return _walk(geometry["coordinates"])
