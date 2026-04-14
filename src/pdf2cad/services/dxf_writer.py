"""Writes a collection of Shape objects to a DXF file.

Single responsibility: translate in-memory shapes → ezdxf entities on disk.
Scale factor is applied here so callers remain scale-agnostic.
"""

from __future__ import annotations

from pathlib import Path

import ezdxf
from ezdxf.document import Drawing

from pdf2cad.core.geometry import Coord2D, LineShape, PolylineShape, Shape, SplineShape


class DXFWriter:
    """Serialises shapes to a DXF file, optionally applying a scale factor."""

    def write(
        self,
        shapes: list[Shape],
        output_path: Path,
        scale_factor: float = 1.0,
    ) -> None:
        """Save *shapes* to *output_path*.

        Args:
            shapes: Geometry to write.
            output_path: Destination ``.dxf`` file.
            scale_factor: Multiply all coordinates by this value before writing.
        """
        doc: Drawing = ezdxf.new("R2010")
        msp = doc.modelspace()

        for shape in shapes:
            if isinstance(shape, LineShape):
                msp.add_line(
                    self._scale(shape.start, scale_factor),
                    self._scale(shape.end, scale_factor),
                )
            elif isinstance(shape, SplineShape):
                msp.add_spline(
                    fit_points=[self._scale(p, scale_factor) for p in shape.fit_points],
                    degree=shape.degree,
                )
            elif isinstance(shape, PolylineShape):
                msp.add_lwpolyline(
                    [self._scale(p, scale_factor) for p in shape.points],
                    close=shape.close,
                )

        doc.saveas(str(output_path))

    @staticmethod
    def _scale(point: Coord2D, factor: float) -> Coord2D:
        return (point[0] * factor, point[1] * factor)
