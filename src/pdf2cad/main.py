"""CLI entry point — orchestrates only, contains zero business logic.

Commands
--------
    # Direct conversion (no GUI)
    pdf2cad input.pdf [output.dxf] [--scale 25.4]

    # GUI scale picker first, then convert
    pdf2cad input.pdf [output.dxf] --gui
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pdf2cad.services.converter import Converter
from pdf2cad.services.pdf_extractor import PDFExtractor
from pdf2cad.core.cropping import CropBounds


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="pdf2cad",
        description="Convert vector geometry from a PDF into a DXF file.",
    )
    parser.add_argument("input_pdf", help="Path to the input PDF file.")
    parser.add_argument(
        "output_dxf",
        nargs="?",
        help="Destination DXF file. Defaults to <input>.dxf.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch the interactive scaling GUI before converting.",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=1.0,
        metavar="FACTOR",
        help="Uniform scale factor (default: 1.0). Ignored when --gui is used.",
    )
    return parser.parse_args()


def _run_gui(pdf_path: Path, default_scale: float) -> tuple[float, CropBounds | None]:
    """Open the scale-picker GUI and return (scale_factor, crop_bounds) tuple."""
    from PyQt6.QtWidgets import QApplication

    from pdf2cad.core.geometry import LineShape
    from pdf2cad.gui.scale_viewer import PDFScaleViewer

    shapes = PDFExtractor().extract(pdf_path)
    lines: list[LineShape] = [s for s in shapes if isinstance(s, LineShape)]

    chosen: list[float] = [default_scale]

    def _capture(factor: float) -> None:
        chosen[0] = factor

    app: QApplication = QApplication(sys.argv)
    viewer = PDFScaleViewer(lines=lines, on_scale=_capture)
    crop_bounds_result: list[CropBounds | None] = [None]

    def _capture_crop(xmin: float, ymin: float, xmax: float, ymax: float) -> None:
        crop_bounds_result[0] = CropBounds(xmin=xmin, ymin=ymin, xmax=xmax, ymax=ymax)

    viewer.crop_bounds_obtained.connect(_capture_crop)
    viewer.show_and_fit()
    app.exec()

    return chosen[0], crop_bounds_result[0]


def main() -> None:
    args = _parse_args()

    input_pdf: Path = Path(args.input_pdf)
    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_pdf}")

    output_dxf: Path = (
        Path(args.output_dxf) if args.output_dxf else input_pdf.with_suffix(".dxf")
    )

    if args.gui:
        scale_factor, crop_bounds = _run_gui(input_pdf, args.scale)
    else:
        scale_factor = float(args.scale)
        crop_bounds = None
    Converter().convert(input_pdf, output_dxf, scale_factor, crop_bounds)


if __name__ == "__main__":
    main()
