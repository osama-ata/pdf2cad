"""Pure geometry types and functions — no I/O, no framework dependencies."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

# ── Type aliases (PEP 613) ────────────────────────────────────────────────────
Coord2D = tuple[float, float]


# ── Shape value objects (PEP 526 / PEP 484) ──────────────────────────────────
@dataclass(frozen=True)
class LineShape:
    """A straight line segment between two points."""

    start: Coord2D
    end: Coord2D


@dataclass(frozen=True)
class SplineShape:
    """A cubic spline defined by fit points."""

    fit_points: tuple[Coord2D, ...]
    degree: int = 3


@dataclass(frozen=True)
class PolylineShape:
    """An ordered sequence of connected points, optionally closed."""

    points: tuple[Coord2D, ...]
    close: bool = False


# Union of all representable shapes.
Shape = LineShape | SplineShape | PolylineShape


# ── Pure functions ────────────────────────────────────────────────────────────
def distance_point_to_line(
    px: float,
    py: float,
    lx1: float,
    ly1: float,
    lx2: float,
    ly2: float,
) -> float:
    """Return the perpendicular distance from point (px, py) to a line."""
    denominator: float = math.sqrt((lx2 - lx1) ** 2 + (ly2 - ly1) ** 2)
    if denominator == 0:
        return 0.0
    numerator: float = abs((lx2 - lx1) * (ly1 - py) - (lx1 - px) * (ly2 - ly1))
    return numerator / denominator


def are_lines_parallel(
    l1x1: float,
    l1y1: float,
    l1x2: float,
    l1y2: float,
    l2x1: float,
    l2y1: float,
    l2x2: float,
    l2y2: float,
    *,
    tolerance: float = 1e-3,
) -> bool:
    """Return True when two lines are parallel within tolerance.

    The check compares the normalized 2D cross product magnitude of direction
    vectors, which is proportional to ``sin(theta)`` between them.
    """
    dx1: float = l1x2 - l1x1
    dy1: float = l1y2 - l1y1
    dx2: float = l2x2 - l2x1
    dy2: float = l2y2 - l2y1

    len1: float = math.hypot(dx1, dy1)
    len2: float = math.hypot(dx2, dy2)
    if len1 == 0 or len2 == 0:
        return False

    cross: float = abs(dx1 * dy2 - dy1 * dx2)
    normalized_cross: float = cross / (len1 * len2)
    return normalized_cross <= tolerance


def flatten_segment_coords(path_segment: Sequence[object]) -> list[float]:
    """Return all numeric coordinates from a PDF path segment (skips the command)."""
    coords: list[float] = []

    def _collect(value: object) -> None:
        if isinstance(value, (tuple, list)):
            for item in value:
                _collect(item)
        elif isinstance(value, (int, float)):
            coords.append(float(value))

    for value in path_segment[1:]:
        _collect(value)

    return coords
