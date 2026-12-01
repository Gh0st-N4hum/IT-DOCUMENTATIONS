"""About page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from core import APP_NAME, __version__
from gui.widgets import make_label


class AboutPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 32, 28, 28)
        root.setSpacing(10)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)
        root.addWidget(make_label(APP_NAME, "title"))
        root.addWidget(make_label(f"Version {__version__}", "muted"))
        root.addSpacing(16)
        root.addWidget(make_label("Technology stack", "section"))
        for line in ("Python 3.11+  ·  PySide6 (Qt 6)", "pynput  ·  PyAutoGUI",
                     "JSON config  ·  PyInstaller packaging"):
            root.addWidget(make_label(line))
        root.addSpacing(16)
        root.addWidget(make_label("Key bindings", "section"))
        for combo, desc in [("Ctrl + Alt + F12", "Emergency stop"),
                             ("Ctrl + Alt + F11", "Pause / resume"),
                             ("F8", "Confirm coordinate (picker)")]:
            row = make_label(f"<b>{combo}</b>  —  {desc}")
            row.setTextFormat(Qt.TextFormat.RichText)
            root.addWidget(row)
        root.addStretch()
        note = QLabel("Coordinates are stored as absolute physical-pixel screen coordinates.\n"
                      "DPI awareness is set to per-monitor-v2 on supported Windows versions.")
        note.setWordWrap(True)
        note.setProperty("role", "muted")
        root.addWidget(note)
