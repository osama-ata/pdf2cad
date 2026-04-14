"""Interactive PyQt6 viewer for selecting two parallel lines to derive a scale factor.

Single responsibility: present extracted lines, capture a user-selected scale,
and report it via a callback and a Qt signal (ISP: caller chooses which to use).

Features:
    - Zoom: mouse wheel, +/- buttons, fit-to-view
    - Pan: middle-click drag or spacebar+drag
    - Crop: select and zoom to region
    - Line selection: click to select for scale measurement
    - Line snapping: hover highlight for easy selection
"""

from __future__ import annotations

import math
from typing import Callable, ClassVar

from PyQt6.QtCore import Qt, pyqtSignal, QPoint, QRect, QRectF
from PyQt6.QtGui import QColor, QPen, QWheelEvent, QMouseEvent, QKeyEvent
from PyQt6.QtWidgets import (
    QGraphicsLineItem,
    QGraphicsScene,
    QGraphicsView,
    QGraphicsRectItem,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QToolBar,
    QLabel,
)

from pdf2cad.core.geometry import LineShape, are_lines_parallel, distance_point_to_line


class InteractiveGraphicsView(QGraphicsView):
    """Enhanced QGraphicsView with zoom, pan, and crop capabilities."""

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setRenderHint(self.renderHints().Antialiasing)
        # Default to rubber-band selection so users can drag-select lines.
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)

        self._zoom_factor: float = 1.2
        self._pan_active: bool = False
        self._pan_start: QPoint = QPoint()
        self._crop_active: bool = False
        self._crop_start: QPoint = QPoint()
        self._crop_rect: QGraphicsRectItem | None = None
        self._parent_viewer: PDFScaleViewer | None = None
        self._hot_line: QGraphicsLineItem | None = None
        self._base_snap_tolerance: float = 8.0  # pixels at 1:1 zoom
        self._snap_distance: float = float("inf")

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zoom on mouse wheel."""
        if event.angleDelta().y() > 0:
            self.zoom_in()
        else:
            self.zoom_out()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Handle pan (spacebar) and crop modes."""
        if event.button() == Qt.MouseButton.MiddleButton or (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            # Middle-click or Shift+left → pan
            self._pan_active = True
            self._pan_start = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.LeftButton and self._crop_active:
            # Left-click in crop mode → select region
            self._crop_start = event.pos()
        else:
            # Normal line selection
            self._pan_active = False
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Pan, draw crop rectangle, or highlight nearby lines for snapping."""
        if self._pan_active:
            delta: QPoint = event.pos() - self._pan_start
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            self._pan_start = event.pos()
        elif self._crop_active and event.buttons() & Qt.MouseButton.LeftButton:
            # Draw crop rectangle
            if self._crop_rect is None:
                self._crop_rect = self.scene().addRect(QRectF(), QPen(QColor("red")))
            rect: QRect = QRect(self._crop_start, event.pos()).normalized()
            scene_rect = self.mapToScene(rect).boundingRect()
            self._crop_rect.setRect(scene_rect)
        else:
            # Detect and highlight lines near cursor for snapping.
            scene_pos = self.mapToScene(event.pos())
            nearest_line: QGraphicsLineItem | None = None
            min_dist: float = self._get_adaptive_snap_tolerance()

            for item in self.scene().items():
                # Skip decorative elements (crop rect, etc.); keep only drawn lines.
                if isinstance(item, QGraphicsLineItem) and item is not self._crop_rect:
                    line = item.line()
                    dist = self._distance_to_line(
                        scene_pos.x(),
                        scene_pos.y(),
                        line.x1(),
                        line.y1(),
                        line.x2(),
                        line.y2(),
                    )
                    if dist < min_dist:
                        min_dist = dist
                        nearest_line = item

            # Update highlight: unhighlight old, highlight new.
            if nearest_line != self._hot_line:
                if self._hot_line is not None:
                    self._unhighlight_line(self._hot_line)
                self._hot_line = nearest_line
                self._snap_distance = min_dist if nearest_line else float("inf")
                if self._hot_line is not None:
                    self._highlight_line(self._hot_line)
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    if self._parent_viewer:
                        self._parent_viewer._update_snap_status(min_dist)
                else:
                    self.setCursor(Qt.CursorShape.ArrowCursor)
                    if self._parent_viewer:
                        self._parent_viewer._update_snap_status(None)

            super().mouseMoveEvent(event)

    def _get_adaptive_snap_tolerance(self) -> float:
        """Return snap tolerance scaled by current zoom level.
        Zoomed in → smaller tolerance (precision). Zoomed out → larger tolerance (accessibility).
        """
        # Transform a 1-pixel distance from view coords to scene coords.
        view_vec = self.mapToScene(QPoint(1, 0)) - self.mapToScene(QPoint(0, 0))
        zoom_scale = view_vec.x() if view_vec.x() > 0 else 1.0
        return self._base_snap_tolerance * zoom_scale

    def _distance_to_line(
        self,
        px: float,
        py: float,
        lx1: float,
        ly1: float,
        lx2: float,
        ly2: float,
    ) -> float:
        """Return perpendicular distance from point to line in scene coordinates."""
        denom: float = math.sqrt((lx2 - lx1) ** 2 + (ly2 - ly1) ** 2)
        if denom == 0:
            return math.hypot(px - lx1, py - ly1)
        numer: float = abs((lx2 - lx1) * (ly1 - py) - (lx1 - px) * (ly2 - ly1))
        return numer / denom

    def _highlight_line(self, line_item: QGraphicsLineItem) -> None:
        """Highlight a line with green glow to indicate snappability."""
        pen: QPen = line_item.pen()
        pen.setColor(QColor("#00cc00"))  # Bright green
        pen.setWidthF(2.5)  # Slightly thicker for visibility
        line_item.setPen(pen)
        # Raise z-order so highlighted line appears on top.
        line_item.setZValue(1.0)

    def _unhighlight_line(self, line_item: QGraphicsLineItem) -> None:
        """Restore line to normal appearance."""
        pen: QPen = line_item.pen()
        pen.setColor(QColor("black"))
        pen.setWidthF(1.5)
        line_item.setPen(pen)
        line_item.setZValue(0.0)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """End pan or crop."""
        if event.button() == Qt.MouseButton.MiddleButton or (
            self._pan_active and event.button() == Qt.MouseButton.LeftButton
        ):
            self._pan_active = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        elif self._crop_active and event.button() == Qt.MouseButton.LeftButton:
            if self._crop_rect is not None:
                crop_rect = self._crop_rect.rect()
                self.fitInView(crop_rect, Qt.AspectRatioMode.KeepAspectRatio)
                self.scene().removeItem(self._crop_rect)
                self._crop_rect = None
                self.set_crop_mode(False)
                if self._parent_viewer is not None:
                    self._parent_viewer._on_crop_finalized(
                        (
                            crop_rect.left(),
                            crop_rect.top(),
                            crop_rect.right(),
                            crop_rect.bottom(),
                        )
                    )
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Pan mode with spacebar."""
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._pan_active = True
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        """End pan mode."""
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._pan_active = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            super().keyReleaseEvent(event)

    def leaveEvent(self, event) -> None:
        """Clean up highlight when mouse leaves the view."""
        if self._hot_line is not None:
            self._unhighlight_line(self._hot_line)
            self._hot_line = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if self._parent_viewer:
                self._parent_viewer._update_snap_status(None)
        super().leaveEvent(event)

    def zoom_in(self) -> None:
        """Zoom 20% closer."""
        self.scale(self._zoom_factor, self._zoom_factor)

    def zoom_out(self) -> None:
        """Zoom 20% farther."""
        self.scale(1 / self._zoom_factor, 1 / self._zoom_factor)

    def fit_to_view(self) -> None:
        """Fit all scene items in the view."""
        self.fitInView(
            self.scene().itemsBoundingRect(),
            Qt.AspectRatioMode.KeepAspectRatio,
        )

    def set_crop_mode(self, enabled: bool) -> None:
        """Enable/disable crop mode."""
        self._crop_active = enabled
        self.setDragMode(
            QGraphicsView.DragMode.NoDrag
            if enabled
            else QGraphicsView.DragMode.RubberBandDrag
        )
        self.setCursor(
            Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor
        )


class PDFScaleViewer(QMainWindow):
    """QMainWindow that lets the user pick two lines and enter a real-world distance.

    When exactly two lines are selected the viewer:
    1. Calculates the perpendicular PDF distance between them.
    2. Prompts the user for the real-world equivalent.
    3. Emits ``scale_factor_obtained`` and calls the ``on_scale`` callback.
    4. Closes itself.

    Features:
    - Click lines to select them (for scale measurement)
    - Mouse wheel or ±buttons to zoom
    - Middle-click drag or Shift+drag to pan
    - Crop button to select and zoom to region
    - Fit button to zoom to all items
    - Status bar showing zoom level and coordinates

    Usage::

        viewer = PDFScaleViewer(lines, on_scale=my_callback)
        viewer.show_and_fit()
        app.exec()
    """

    # PEP 526 class-variable annotation for the Qt signal.
    scale_factor_obtained: ClassVar[pyqtSignal] = pyqtSignal(float)
    crop_bounds_obtained: ClassVar[pyqtSignal] = pyqtSignal(float, float, float, float)

    def __init__(
        self,
        lines: list[LineShape],
        on_scale: Callable[[float], None] | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("CAD Scaling Tool — Select 2 Parallel Lines")
        self.resize(1200, 900)

        self._on_scale: Callable[[float], None] | None = on_scale

        # ── Scene and View ────────────────────────────────────────────────────
        scene: QGraphicsScene = QGraphicsScene()
        self._view: InteractiveGraphicsView = InteractiveGraphicsView(scene)
        self._view._parent_viewer = self
        self.setCentralWidget(self._view)

        # ── Draw lines ────────────────────────────────────────────────────────
        pen: QPen = QPen(QColor("black"))
        pen.setWidthF(1.5)
        # Keep line thickness visually consistent across zoom levels.
        pen.setCosmetic(True)

        for line in lines:
            x1, y1 = line.start
            x2, y2 = line.end
            item: QGraphicsLineItem = scene.addLine(x1, -y1, x2, -y2, pen)
            item.setFlag(QGraphicsLineItem.GraphicsItemFlag.ItemIsSelectable)

        scene.selectionChanged.connect(self._on_selection_changed)

        # ── Toolbar ───────────────────────────────────────────────────────────
        toolbar: QToolBar = self.addToolBar("Controls")
        toolbar.setMovable(False)

        toolbar.addAction("Zoom In (+)", self._view.zoom_in)
        toolbar.addAction("Zoom Out (−)", self._view.zoom_out)
        toolbar.addAction("Fit View", self._view.fit_to_view)
        toolbar.addSeparator()

        self._crop_button = toolbar.addAction("Crop Mode", self._toggle_crop)
        self._crop_button.setCheckable(True)
        proceed_action = toolbar.addAction("Proceed", self._proceed)
        proceed_action.setToolTip("Continue conversion with current/default scale")
        toolbar.addSeparator()

        helper_label: QLabel = QLabel(
            "Select 2 parallel lines -> Enter real distance -> Auto compute scale."
        )
        helper_label.setStyleSheet("color: #4b5563; font-size: 11px;")
        toolbar.addWidget(helper_label)

        # ── Status bar ────────────────────────────────────────────────────────
        self._status_label: QLabel = QLabel(
            "Ready. Ctrl+Click or drag-box to select two parallel lines."
        )
        self.statusBar().addWidget(self._status_label)

    def show_and_fit(self) -> None:
        """Show the window and zoom to fit all drawn items."""
        self.show()
        self._view.fit_to_view()

    # ── Private slots ─────────────────────────────────────────────────────────

    def _toggle_crop(self) -> None:
        """Toggle crop mode."""
        enabled: bool = self._crop_button.isChecked()
        self._view.set_crop_mode(enabled)
        msg: str = "Crop mode: drag to select region." if enabled else "Crop mode off."
        self._status_label.setText(msg)

    def _proceed(self) -> None:
        """Close the viewer and continue conversion with current/default scale."""
        self._status_label.setText("Proceeding with current scale...")
        self.close()

    def _update_snap_status(self, snap_distance: float | None) -> None:
        """Update status bar with snap feedback."""
        if snap_distance is not None and snap_distance != float("inf"):
            self._status_label.setText(
                f"📌 Line within snap range ({snap_distance:.2f} units). Click to select."
            )
        else:
            selected_count = len(self._view.scene().selectedItems())
            if selected_count > 0:
                self._status_label.setText(f"Selected: {selected_count} line(s)")
            else:
                self._status_label.setText(
                    "Ready. Hover to snap, Ctrl+Click or drag-box to select two parallel lines."
                )

    def _on_selection_changed(self) -> None:
        selected = self._view.scene().selectedItems()
        count: int = len(selected)
        self._status_label.setText(f"Selected: {count} line(s)")

        if count != 2:
            return

        line1 = selected[0].line()
        line2 = selected[1].line()

        if not are_lines_parallel(
            line1.x1(),
            line1.y1(),
            line1.x2(),
            line1.y2(),
            line2.x1(),
            line2.y1(),
            line2.x2(),
            line2.y2(),
        ):
            QMessageBox.warning(
                self,
                "Invalid Selection",
                "Please select two parallel lines.",
            )
            self._view.scene().clearSelection()
            return

        mid_x: float = (line1.x1() + line1.x2()) / 2.0
        mid_y: float = (line1.y1() + line1.y2()) / 2.0

        pdf_distance: float = distance_point_to_line(
            mid_x,
            mid_y,
            line2.x1(),
            line2.y1(),
            line2.x2(),
            line2.y2(),
        )

        if pdf_distance == 0:
            QMessageBox.warning(
                self,
                "Invalid Selection",
                "The selected lines appear to overlap or are the same line.",
            )
            self._view.scene().clearSelection()
            return

        real_distance, ok = QInputDialog.getDouble(
            self,
            "Scale DXF",
            (
                f"PDF distance: {pdf_distance:.4f} units.\n\n"
                "Enter the real-world distance between these lines:"
            ),
            value=1000.0,
            min=0.0001,
            decimals=4,
        )

        if ok:
            factor: float = real_distance / pdf_distance
            print(f"Scale factor: {factor:.6f}")
            self._status_label.setText(
                f"Scale factor: {factor:.4f}. Closing and converting…"
            )
            QMessageBox.information(
                self,
                "Scale factor calculated",
                f"Factor: {factor:.4f}\n\nTriggering conversion…",
            )
            if self._on_scale is not None:
                self._on_scale(factor)
            self.scale_factor_obtained.emit(factor)
            self.close()

        self._view.scene().clearSelection()

    def _on_crop_finalized(self, bounds: tuple[float, float, float, float]) -> None:
        """Normalize scene crop bounds and emit them in PDF coordinate space."""
        scene_xmin, scene_ymin, scene_xmax, scene_ymax = bounds

        pdf_xmin: float = min(scene_xmin, scene_xmax)
        pdf_xmax: float = max(scene_xmin, scene_xmax)
        # Scene is drawn with flipped Y (y -> -y), so convert back to PDF coords.
        pdf_ymin: float = min(-scene_ymax, -scene_ymin)
        pdf_ymax: float = max(-scene_ymax, -scene_ymin)

        self.crop_bounds_obtained.emit(pdf_xmin, pdf_ymin, pdf_xmax, pdf_ymax)
        self._status_label.setText(
            (
                "Crop selected: "
                f"[{pdf_xmin:.2f}, {pdf_ymin:.2f}] -> "
                f"[{pdf_xmax:.2f}, {pdf_ymax:.2f}]"
            )
        )
