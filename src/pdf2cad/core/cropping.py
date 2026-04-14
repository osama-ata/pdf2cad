"""Geometry cropping using Shapely — zero I/O, pure functions.

Implements region-of-interest filtering:
- Accepts a bounding box as (xmin, ymin, xmax, ymax)
- Clips shapes to that box, splitting lines at boundaries
- Returns clipped geometry for DXF serialization
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from shapely.geometry import (
    LineString,
    MultiLineString,
    Polygon,
    box,
)

from pdf2cad.core.geometry import (
    Coord2D,
    LineShape,
    PolylineShape,
    Shape,
    SplineShape,
)


@dataclass(frozen=True)
class CropBounds:
    """A rectangular region-of-interest for clipping geometry."""

    xmin: float
    ymin: float
    xmax: float
    ymax: float

    def to_polygon(self) -> Polygon:
        """Return a Shapely Polygon for intersection tests."""
        return box(self.xmin, self.ymin, self.xmax, self.ymax)


def crop_line_shape(line: LineShape, bounds: CropBounds) -> list[LineShape]:
    """Crop a line to a bounding box, returning zero or more line segments.

    If the line crosses the box boundary, it is clipped at the boundary.
    If the line is entirely outside the box, an empty list is returned.
    """
    clip_polygon: Polygon = bounds.to_polygon()
    start, end = line.start, line.end
    shapely_line: LineString = LineString([start, end])
    clipped: LineString | MultiLineString | Polygon = clip_polygon.intersection(
        shapely_line
    )

    if clipped.is_empty:
        return []

    result: list[LineShape] = []
    if clipped.geom_type == "LineString":
        coords: Sequence[Coord2D] = clipped.coords  # type: ignore
        if len(coords) >= 2:
            result.append(LineShape(start=coords[0], end=coords[-1]))
    elif clipped.geom_type == "MultiLineString":
        for part in clipped.geoms:  # type: ignore
            coords = part.coords  # type: ignore
            if len(coords) >= 2:
                result.append(LineShape(start=coords[0], end=coords[-1]))

    return result


def crop_spline_shape(spline: SplineShape, bounds: CropBounds) -> list[SplineShape]:
    """Crop a spline to a bounding box.

    Splines are approximated as lines through their fit points for cropping.
    """
    if len(spline.fit_points) < 2:
        return []

    clip_polygon: Polygon = bounds.to_polygon()
    shapely_line: LineString = LineString(spline.fit_points)
    clipped = clip_polygon.intersection(shapely_line)

    if clipped.is_empty:
        return []

    result: list[SplineShape] = []
    if clipped.geom_type == "LineString":
        coords: Sequence[Coord2D] = clipped.coords  # type: ignore
        if len(coords) >= 2:
            result.append(SplineShape(fit_points=tuple(coords), degree=spline.degree))
    elif clipped.geom_type == "MultiLineString":
        for part in clipped.geoms:  # type: ignore
            coords = part.coords  # type: ignore
            if len(coords) >= 2:
                result.append(
                    SplineShape(fit_points=tuple(coords), degree=spline.degree)
                )

    return result


def crop_polyline_shape(
    polyline: PolylineShape, bounds: CropBounds
) -> list[PolylineShape]:
    """Crop a polyline to a bounding box.

    Handles closed polylines (polygons) and open sequences.
    """
    if len(polyline.points) < 2:
        return []

    clip_polygon: Polygon = bounds.to_polygon()
    shapely_line: LineString = LineString(polyline.points)
    clipped = clip_polygon.intersection(shapely_line)

    if clipped.is_empty:
        return []

    result: list[PolylineShape] = []
    if clipped.geom_type == "LineString":
        coords: Sequence[Coord2D] = clipped.coords  # type: ignore
        if len(coords) >= 2:
            result.append(PolylineShape(points=tuple(coords), close=polyline.close))
    elif clipped.geom_type == "MultiLineString":
        for part in clipped.geoms:  # type: ignore
            coords = part.coords  # type: ignore
            if len(coords) >= 2:
                result.append(PolylineShape(points=tuple(coords), close=polyline.close))

    return result


def crop_shapes(shapes: list[Shape], bounds: CropBounds | None) -> list[Shape]:
    """Crop a collection of shapes to a bounding box.

    If bounds is None, all shapes are returned unchanged.
    """
    if bounds is None:
        return shapes

    clipped: list[Shape] = []
    for shape in shapes:
        if isinstance(shape, LineShape):
            clipped.extend(crop_line_shape(shape, bounds))
        elif isinstance(shape, SplineShape):
            clipped.extend(crop_spline_shape(shape, bounds))
        elif isinstance(shape, PolylineShape):
            clipped.extend(crop_polyline_shape(shape, bounds))

    return clipped
