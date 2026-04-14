"""Legacy root entry point — the canonical code lives in src/pdf2cad/.

Run ``pdf2cad --help`` or ``python -m pdf2cad --help`` for full usage.
"""

from pdf2cad.main import main

if __name__ == "__main__":
    main()


# ---------------------------------------------------------------------------
# Everything below is kept only for reference during the transition. The
# active implementation is in src/pdf2cad/. Do not edit here.
# ---------------------------------------------------------------------------
def _flatten_segment_coords(path_segment):
    """Return all numeric coordinates from a PDF path segment after the command."""
    coords = []

    def _collect(value):
        if isinstance(value, (tuple, list)):
            for item in value:
                _collect(item)
        elif isinstance(value, (int, float)):
            coords.append(float(value))

    for value in path_segment[1:]:
        _collect(value)

    return coords


def convert_pdf_to_cad_high_accuracy(pdf_path, dxf_path):
    # Initialize a new DXF document
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    print(f"Extracting high-accuracy geometry from: {pdf_path}...")

    # Iterate through PDF pages and layout elements
    for page_layout in extract_pages(pdf_path):
        for element in page_layout:
            # Check if the element has a vector path we can follow
            if hasattr(element, "original_path") and element.original_path:
                current_point = None
                start_point = None

                # Parse the exact PDF drawing commands
                for path_segment in element.original_path:
                    if not path_segment:
                        continue

                    command = path_segment[0]
                    coords = _flatten_segment_coords(path_segment)

                    # 'm': Move To (Sets the starting point of a path)
                    if command == "m":
                        if len(coords) < 2:
                            continue
                        current_point = (coords[0], coords[1])
                        start_point = current_point

                    # 'l': Line To (Draws a straight line)
                    elif command == "l":
                        if len(coords) < 2:
                            continue
                        new_point = (coords[0], coords[1])
                        if current_point:
                            msp.add_line(current_point, new_point)
                        current_point = new_point

                    # 'c': Curve To (Standard Cubic Bézier Curve)
                    elif command == "c":
                        if len(coords) < 6:
                            continue
                        cp1 = (coords[0], coords[1])  # Control point 1
                        cp2 = (coords[2], coords[3])  # Control point 2
                        new_point = (coords[4], coords[5])  # End point

                        # Translate the Bézier curve into a DXF Spline
                        if current_point:
                            msp.add_spline(
                                fit_points=[current_point, cp1, cp2, new_point],
                                degree=3,
                            )
                        current_point = new_point

                    # 'v': Curve To (Cubic Bézier, where control point 1 matches the start point)
                    elif command == "v":
                        if len(coords) < 4:
                            continue
                        cp2 = (coords[0], coords[1])
                        new_point = (coords[2], coords[3])
                        if current_point:
                            msp.add_spline(
                                fit_points=[
                                    current_point,
                                    current_point,
                                    cp2,
                                    new_point,
                                ],
                                degree=3,
                            )
                        current_point = new_point

                    # 'y': Curve To (Cubic Bézier, where control point 2 matches the end point)
                    elif command == "y":
                        if len(coords) < 4:
                            continue
                        cp1 = (coords[0], coords[1])
                        new_point = (coords[2], coords[3])
                        if current_point:
                            msp.add_spline(
                                fit_points=[
                                    current_point,
                                    cp1,
                                    new_point,
                                    new_point,
                                ],
                                degree=3,
                            )
                        current_point = new_point

                    # 'h': Close Subpath (Draws a line back to the very first point)
                    elif command == "h":
                        if current_point and start_point:
                            msp.add_line(current_point, start_point)
                        current_point = start_point

            # Fallback for simple elements that might lack an 'original_path' but have discrete points
            elif hasattr(element, "pts") and element.pts:
                points = [(p[0], p[1]) for p in element.pts]
                if isinstance(element, LTRect) or isinstance(element, LTLine):
                    msp.add_lwpolyline(points, close=isinstance(element, LTRect))

    doc.saveas(dxf_path)
    print(f"Successfully saved CAD file to: {dxf_path}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert vector geometry from a PDF into a DXF file."
    )
    parser.add_argument(
        "input_pdf",
        help="Path to the input PDF file.",
    )
    parser.add_argument(
        "output_dxf",
        nargs="?",
        help="Path to the output DXF file. Defaults to input filename with .dxf extension.",
    )

    return parser.parse_args()


def main():
    args = parse_args()
    input_pdf = Path(args.input_pdf)

    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF does not exist: {input_pdf}")

    output_dxf = (
        Path(args.output_dxf) if args.output_dxf else input_pdf.with_suffix(".dxf")
    )
    convert_pdf_to_cad_high_accuracy(str(input_pdf), str(output_dxf))


if __name__ == "__main__":
    main()
