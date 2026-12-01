"""Coordinate picker: a fullscreen transparent overlay that follows the cursor
and captures exact screen coordinates with no accidental clicks.

Workflow
  1. CoordinatePicker.start() blocks macros and shows the overlay.
  2. Mouse moves update the live readout.
  3. User confirms with the configured key (default F8) or the in-overlay button.
  4. The overlay hides; coordinates are emitted via ``captured`` signal; macros unblock.
"""
from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from core.coordinate_manager import CoordinateManager


class PickerOverlay(QWidget):
    """The fullscreen crosshair layer. One instance; shown/hidden as needed."""
    captured = Signal(int, int)

    _BORDER = 24
    _READOUT_W, _READOUT_H = 260, 110
    _CROSSHAIR_LEN = 40
    _CIRCLE_R = 10

    def __init__(self, coords: CoordinateManager, confirm_key: str, parent=None):
        super().__init__(parent, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.X11BypassWindowManagerHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._coords = coords
        self._confirm_key = confirm_key

        self._cx, self._cy = 0, 0
        self._screen_w, self._screen_h = 1920, 1080
        self._virt_x, self._virt_y = 0, 0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll_cursor)
        self._timer.setInterval(16)

        # Escape button in the corner
        self._cancel_btn = QPushButton("✕  Cancel  (Esc)", self)
        self._cancel_btn.setObjectName("PickerCancel")
        self._cancel_btn.setStyleSheet(
            "QPushButton{background:#1a2030;border:1px solid #444;color:#aaa;"
            "border-radius:7px;padding:5px 14px;font-size:12px;}"
            "QPushButton:hover{color:#fff;}"
        )
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self.close)

        self.setMouseTracking(True)

    def start(self) -> None:
        self._extend_to_virtual()
        self.showFullScreen()
        self.activateWindow()
        self.raise_()
        self._timer.start()

    def _extend_to_virtual(self) -> None:
        vl, vt, vw, vh = self._coords.virtual_rect()
        self._virt_x, self._virt_y = vl, vt
        self._screen_w, self._screen_h = vw, vh
        self.setGeometry(vl, vt, vw, vh)
        self._cancel_btn.move(self._screen_w - 160, 16)

    def _poll_cursor(self) -> None:
        x, y = self._coords.cursor_position()
        # map from virtual space to widget-local space
        self._cx = x - self._virt_x
        self._cy = y - self._virt_y
        self.update()

    def _confirm(self) -> None:
        x, y = self._coords.cursor_position()
        self.captured.emit(x, y)
        self.close()

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        # Map Qt key to our canonical confirm key so config is honoured
        qt_key = event.key()
        mapping = {Qt.Key.Key_F8: "f8", Qt.Key.Key_F5: "f5", Qt.Key.Key_Space: "space",
                   Qt.Key.Key_Return: "enter", Qt.Key.Key_Enter: "enter"}
        if mapping.get(qt_key) == self._confirm_key or qt_key == Qt.Key.Key_Return:
            self._confirm()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._confirm()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # dim overlay
        p.fillRect(0, 0, self._screen_w, self._screen_h, QColor(0, 0, 0, 100))
        cx, cy = self._cx, self._cy
        # crosshair lines
        pen = QPen(QColor(80, 200, 100, 200), 1, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawLine(0, cy, self._screen_w, cy)
        p.drawLine(cx, 0, cx, self._screen_h)
        # bright cross at cursor
        pen2 = QPen(QColor("#50c864"), 2)
        p.setPen(pen2)
        L = self._CROSSHAIR_LEN
        p.drawLine(cx - L, cy, cx - 10, cy)
        p.drawLine(cx + 10, cy, cx + L, cy)
        p.drawLine(cx, cy - L, cx, cy - 10)
        p.drawLine(cx, cy + 10, cx, cy + L)
        p.drawEllipse(QPoint(cx, cy), self._CIRCLE_R, self._CIRCLE_R)
        # readout box
        self._draw_readout(p, cx, cy)
        p.end()

    def _draw_readout(self, p: QPainter, cx: int, cy: int) -> None:
        rw, rh = self._READOUT_W, self._READOUT_H
        b = self._BORDER
        # keep the box inside the visible area
        rx = cx + 24 if cx + 24 + rw < self._screen_w else cx - 24 - rw
        ry = cy + 24 if cy + 24 + rh < self._screen_h else cy - 24 - rh
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(14, 18, 28, 220))
        p.drawRoundedRect(rx, ry, rw, rh, 10, 10)
        p.setPen(QColor("#4c8dff"))
        font = QFont("Segoe UI Variable Text", 10, QFont.Weight.Bold)
        p.setFont(font)
        # real cursor position in virtual-space coordinates
        x, y = self._coords.cursor_position()
        mon = self._coords.monitor_at(x, y)
        label = f"Display {mon.index + 1}  {'(primary)' if mon and mon.primary else ''}" if mon else "Off screen"
        p.drawText(rx + 14, ry + 20, label)
        p.setPen(QColor("#e7eaf0"))
        big = QFont("Cascadia Mono", 20, QFont.Weight.Bold)
        p.setFont(big)
        p.drawText(rx + 14, ry + 60, f"{x : >6},  {y : >6}")
        p.setPen(QColor("#8a93a3"))
        small = QFont("Segoe UI Variable Text", 9)
        p.setFont(small)
        key_name = self._confirm_key.upper() if self._confirm_key else "CLICK"
        p.drawText(rx + 14, ry + 86, f"Click or press {key_name} to capture · Esc to cancel")
