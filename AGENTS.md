# AGENTS.md

## PEPs to follow

8, 526, 484, 794

## Project structure

```
pdf2cad/
├── src/
│   └── pdf2cad/
│       ├── __init__.py          # Public package docstring only
│       ├── __main__.py          # Enables `python -m pdf2cad`
│       ├── main.py              # Boring orchestration entry point
│       ├── core/
│       │   └── geometry.py      # Pure types + functions; zero I/O
│       ├── services/
│       │   ├── pdf_extractor.py # PDF → Shape objects (PDFExtractor)
│       │   ├── dxf_writer.py    # Shape objects → DXF file (DXFWriter)
│       │   └── converter.py     # Facade: wires extractor + writer (Converter)
│       └── gui/
│           └── scale_viewer.py  # PyQt6 scale-picker (PDFScaleViewer)
├── tests/
│   └── core/                    # Mirror src/ layout
├── data/                        # Sample / test PDF and DXF files
├── main.py                      # Legacy shim → forwards to pdf2cad.main:main
├── pyproject.toml
└── README.md
```

## Architecture rules

### SOLID

- **SRP** — one responsibility per class: `PDFExtractor` parses, `DXFWriter` serialises, `Converter` only orchestrates. GUI lives in its own module.
- **Cropping** — `crop_shapes()` (pure function) + `CropBounds` type in `core/cropping.py` handle ROI filtering. `Converter` applies cropping after extraction, before writing.
- **OCP** — extend `PathSegmentParser` by subclassing to add new PDF commands; don't modify existing handlers.
- **LSP** — `PathSegmentParser` can be swapped for a subclass in `PDFExtractor.__init__` without changing behaviour.
- **ISP** — `PDFScaleViewer` exposes both a `pyqtSignal` and an `on_scale` callback; callers use whichever interface suits them.
- **DIP** — `Converter` receives `PDFExtractor` and `DXFWriter` via constructor injection so they can be replaced in tests.

### General

- All new code goes under `src/pdf2cad/`; the root `main.py` is a legacy shim — do not add logic there.
- `main.py` (entry point) must stay boring: parse args, call services, return. No business logic.
- `core/` must have zero framework imports (no PyQt6, ezdxf, pdfminer). Pure Python only.
- Type annotations are required on every function and class variable (PEP 484 / 526).
- Use `match` statements for dispatch over finite sets of string commands (replaces long `elif` chains).
- Use `from __future__ import annotations` in every module to allow forward references.

## CLI usage

```bash
# Convert with default scale (1:1)
pdf2cad input.pdf

# Convert with explicit output path
pdf2cad input.pdf output.dxf

# Launch GUI scale picker, then convert
pdf2cad input.pdf output.dxf --gui

# Apply a known scale factor without GUI
pdf2cad input.pdf --scale 25.4
```

## Running

```bash
# Install in editable mode (requires pip / uv)
uv pip install -e .

# Or run directly (src/ must be on PYTHONPATH, or install editable)
python -m pdf2cad input.pdf
```
