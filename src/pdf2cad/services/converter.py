"""Orchestrates the full PDF → DXF conversion pipeline.

This module is the only place that couples PDFExtractor and DXFWriter.
It does not know about the CLI, GUI, or any I/O framework.
"""

from __future__ import annotations

from pathlib import Path

from pdf2cad.core.cropping import CropBounds, crop_shapes
from pdf2cad.services.dxf_writer import DXFWriter
from pdf2cad.services.pdf_extractor import PDFExtractor


class Converter:
    """High-level facade: extract shapes from a PDF and write them to DXF.

    Both collaborators are injected (DIP), so they can be replaced or mocked.
    """

    def __init__(
        self,
        extractor: PDFExtractor | None = None,
        writer: DXFWriter | None = None,
    ) -> None:
        self._extractor: PDFExtractor = extractor or PDFExtractor()
        self._writer: DXFWriter = writer or DXFWriter()

    def convert(
        self,
        pdf_path: Path,
        dxf_path: Path,
        scale_factor: float = 1.0,
        crop_bounds: CropBounds | None = None,
    ) -> None:
        """Extract geometry from *pdf_path* and write it to *dxf_path*.

        Args:
            pdf_path: Source PDF file.
            dxf_path: Destination DXF file.
            scale_factor: Uniform scale applied to all coordinates.
            crop_bounds: Optional CropBounds to limit geometry to a region.
        """
        print(f"Extracting geometry from: {pdf_path}...")
        shapes = self._extractor.extract(pdf_path)

        if crop_bounds is not None:
            print(
                f"Applying crop region: "
                f"({crop_bounds.xmin:.1f}, {crop_bounds.ymin:.1f}) "
                f"to ({crop_bounds.xmax:.1f}, {crop_bounds.ymax:.1f})"
            )
            shapes = crop_shapes(shapes, crop_bounds)
            print(f"After cropping: {len(shapes)} shapes remain")

        self._writer.write(shapes, dxf_path, scale_factor)
        print(f"Saved CAD file to: {dxf_path}")
