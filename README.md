# pdf2cad

Convert vector geometry from PDF drawings into DXF/CAD files.

## CLI Usage

```bash
# Convert with default scale (1:1)
pdf2cad input.pdf

# Convert with explicit output path
pdf2cad input.pdf output.dxf

# Launch interactive GUI scale picker, then convert
pdf2cad input.pdf output.dxf --gui

# Apply a known scale factor without GUI
pdf2cad input.pdf output.dxf --scale 25.4
```

## GraphicalScale Picker (--gui mode)

When you run with `--gui`, an interactive viewer opens to measure and calibrate scale:

### Viewer Controls

| Control | Action |
|---------|--------|
| **Zoom** | Mouse wheel or `+` / `−` buttons |
| **Fit View** | `Fit` button zooms to all items |
| **Pan** | Middle-click drag or Shift+click drag |
| **Crop** | Click `Crop` button, then drag to select region |
| **Select Lines** | Click on lines to select them for scale measurement |

### Workflow

1. Launch with `--gui`: `pdf2cad input.pdf --gui`
2. **(Optional) Enable crop mode** to filter geometry to a region of interest:
    - Click the `Crop` button (or use Shift+click drag)
    - Drag to select a rectangular region (e.g., avoid title blocks)
    - Release to confirm → GUI zooms to region and stores bounds
3. Use zoom/pan to locate parallel lines (e.g., two walls)
4. **Click two lines** to select them for scale measurement
5. **Enter real-world distance**: dialog prompts for the distance between them
6. **Conversion begins**: Scale factor is calculated; if a crop region was selected, only geometry within that region is written to the DXF

### Region-of-Interest (ROI) Cropping

**Key feature**: Automatically filters PDF geometry to a user-selected rectangular region using Shapely.

- **Visual selection**: Draw a crop box in the viewer; lines that cross the box boundary are clipped at the boundary
- **Seamless integration**: Crop bounds are captured from the GUI and passed to Shapely for precise geometric filtering
- **Example use case**: Select only the main floor plan, excluding title blocks or annotations in the margins

## Installation

```bash
uv pip install -e .
# or
pip install -e .
```
