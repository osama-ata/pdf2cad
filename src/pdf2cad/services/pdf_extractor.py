"""Extracts vector shapes from a PDF file.

Responsibilities (SRP):
    - Parse raw pdfminer layout elements into Shape instances.
    - Delegate per-command logic to PathSegmentParser (OCP).

No DXF / GUI knowledge lives here.
"""

from __future__ import annotations

from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTLine, LTRect

from pdf2cad.core.geometry import (
    Coord2D,
    LineShape,
    PolylineShape,
    Shape,
    SplineShape,
    flatten_segment_coords,
)


class PathSegmentParser:
    """Translates a single PDF path command into zero or more shapes.

    Open/Closed principle: add new command handlers by extending this class,
    or by subclassing and overriding ``parse``.
    """

    def parse(
        self,
        command: str,
        coords: list[float],
        current_point: Coord2D | None,
        start_point: Coord2D | None,
    ) -> tuple[list[Shape], Coord2D | None, Coord2D | None]:
        """Return ``(shapes, new_current_point, new_start_point)``."""
        shapes: list[Shape] = []

        match command:
            case "m":  # Move-to
                if len(coords) < 2:
                    return shapes, current_point, start_point
                new_pt: Coord2D = (coords[0], coords[1])
                return shapes, new_pt, new_pt

            case "l":  # Line-to
                if len(coords) < 2:
                    return shapes, current_point, start_point
                end: Coord2D = (coords[0], coords[1])
                if current_point:
                    shapes.append(LineShape(start=current_point, end=end))
                return shapes, end, start_point

            case "c":  # Cubic Bézier
                if len(coords) < 6:
                    return shapes, current_point, start_point
                cp1: Coord2D = (coords[0], coords[1])
                cp2: Coord2D = (coords[2], coords[3])
                ep: Coord2D = (coords[4], coords[5])
                if current_point:
                    shapes.append(
                        SplineShape(fit_points=(current_point, cp1, cp2, ep), degree=3)
                    )
                return shapes, ep, start_point

            case "v":  # Cubic Bézier, cp1 == current_point
                if len(coords) < 4:
                    return shapes, current_point, start_point
                cp2_v: Coord2D = (coords[0], coords[1])
                ep_v: Coord2D = (coords[2], coords[3])
                if current_point:
                    shapes.append(
                        SplineShape(
                            fit_points=(current_point, current_point, cp2_v, ep_v),
                            degree=3,
                        )
                    )
                return shapes, ep_v, start_point

            case "y":  # Cubic Bézier, cp2 == end_point
                if len(coords) < 4:
                    return shapes, current_point, start_point
                cp1_y: Coord2D = (coords[0], coords[1])
                ep_y: Coord2D = (coords[2], coords[3])
                if current_point:
                    shapes.append(
                        SplineShape(
                            fit_points=(current_point, cp1_y, ep_y, ep_y), degree=3
                        )
                    )
                return shapes, ep_y, start_point

            case "h":  # Close sub-path
                if current_point and start_point:
                    shapes.append(LineShape(start=current_point, end=start_point))
                return shapes, start_point, start_point

        return shapes, current_point, start_point


class PDFExtractor:
    """Extracts all vector shapes from a PDF file.

    Accepts a ``PathSegmentParser`` via constructor injection (DIP) so the
    parsing strategy can be swapped or mocked in tests.
    """

    def __init__(self, parser: PathSegmentParser | None = None) -> None:
        self._parser: PathSegmentParser = parser or PathSegmentParser()

    def extract(self, pdf_path: Path) -> list[Shape]:
        """Return every shape found across all pages of *pdf_path*."""
        shapes: list[Shape] = []
        for page_layout in extract_pages(str(pdf_path)):
            for element in page_layout:
                shapes.extend(self._from_element(element))
        return shapes

    # ── Private helpers ───────────────────────────────────────────────────────

    def _from_element(self, element: object) -> list[Shape]:
        if hasattr(element, "original_path") and element.original_path:  # type: ignore[union-attr]
            return self._parse_original_path(element.original_path)  # type: ignore[arg-type]
        if hasattr(element, "pts") and element.pts:  # type: ignore[union-attr]
            return self._parse_pts(element)
        return []

    def _parse_original_path(self, path: list[tuple[object, ...]]) -> list[Shape]:
        shapes: list[Shape] = []
        current_point: Coord2D | None = None
        start_point: Coord2D | None = None

        for segment in path:
            if not segment:
                continue
            command: str = str(segment[0])
            coords: list[float] = flatten_segment_coords(segment)
            new_shapes, current_point, start_point = self._parser.parse(
                command, coords, current_point, start_point
            )
            shapes.extend(new_shapes)

        return shapes

    def _parse_pts(self, element: object) -> list[Shape]:
        pts = element.pts  # type: ignore[union-attr]
        points: tuple[Coord2D, ...] = tuple((float(p[0]), float(p[1])) for p in pts)
        if isinstance(element, (LTRect, LTLine)):
            return [PolylineShape(points=points, close=isinstance(element, LTRect))]
        return []
