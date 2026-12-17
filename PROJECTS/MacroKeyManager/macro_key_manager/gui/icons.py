"""Vector icons painted in code (crisp at any DPI, no image assets to ship)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

import sys
from pathlib import Path
_CURSOR = [(16, 8), (16, 50), (27, 40), (35, 55), (42, 51), (34, 36), (49, 36)]


def _canvas(draw, color, size=64, fill=False):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(QColor(color) if fill else Qt.BrushStyle.NoBrush)
    draw(p)
    p.end()
    return pm


def _dashboard(p):
    for x, y in ((10, 10), (36, 10), (10, 36), (36, 36)):
        p.drawRoundedRect(x, y, 18, 18, 4, 4)


def _macros(p):
    p.drawPolygon(QPolygonF([QPointF(*pt) for pt in _CURSOR]))


def _profiles(p):
    p.drawRoundedRect(8, 8, 36, 28, 5, 5)
    p.drawRoundedRect(20, 26, 36, 28, 5, 5)


def _settings(p):
    for y, cx in ((18, 22), (32, 42), (46, 28)):
        p.drawLine(10, y, 54, y)
        p.setBrush(p.pen().color())
        p.drawEllipse(QPointF(cx, y), 5, 5)
        p.setBrush(Qt.BrushStyle.NoBrush)


def _about(p):
    p.drawEllipse(QPointF(32, 32), 22, 22)
    p.drawLine(32, 29, 32, 44)
    p.drawPoint(32, 20)


_DRAW = {"dashboard": _dashboard, "macros": _macros, "profiles": _profiles,
         "settings": _settings, "about": _about}


def nav_icon(name: str, off_color: str, on_color: str) -> QIcon:
    icon = QIcon()
    icon.addPixmap(_canvas(_DRAW[name], off_color), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(_canvas(_DRAW[name], on_color), QIcon.Mode.Normal, QIcon.State.On)
    return icon


def _resource(rel: str) -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return str(base / rel)


def app_icon(status_color: str | None = None) -> QIcon:
    pm = QPixmap(_resource("assets/icons/app.png")).scaled(
        64, 64, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation)
    if status_color:
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(status_color))
        p.setPen(QPen(QColor("#0e1014"), 4))
        p.drawEllipse(QPointF(50, 50), 10, 10)
        p.end()
    return QIcon(pm)
