"""Coordinate picker — Windows-reliable implementation.

Instead of a fullscreen transparent overlay (which has hit-test and focus
problems on many Windows configurations), this uses a small always-on-top
HUD window that:
  * Shows live X / Y of the cursor via a poll timer
  * Has a large "Capture" button the user clicks to confirm
  * Has a "Cancel" button to abort
  * Also listens for F8 (or the configured key) via a pynput hotkey thread
    so the user can confirm without clicking the HUD itself

The HUD is intentionally small and semi-transparent so it doesn't block the
target area — the user moves their mouse to the target, reads the coords in
the HUD, then either clicks Capture or presses the confirm key.
"""
from __future__ import annotations

import threading
from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.coordinate_manager import CoordinateManager


class PickerHUD(QWidget):
    """Small always-on-top HUD. No transparency tricks needed."""

    captured = Signal(int, int)
    cancelled = Signal()

    def __init__(self, coords: CoordinateManager, confirm_key: str = "f8"):
        super().__init__(
            None,
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool,
        )
        self._coords = coords
        self._confirm_key = confirm_key
        self._listener_thread: Optional[threading.Thread] = None
        self._stop_listener = threading.Event()

        self.setFixedSize(300, 180)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._refresh)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.setStyleSheet("""
            QWidget {
                background: #0d1117;
                border: 2px solid #4c8dff;
                border-radius: 10px;
            }
            QLabel#title {
                color: #4c8dff;
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 1px;
                background: transparent;
                border: none;
            }
            QLabel#hint {
                color: #8a93a3;
                font-size: 10px;
                background: transparent;
                border: none;
            }
            QLabel#coords {
                color: #e7eaf0;
                font-family: 'Cascadia Mono', 'Consolas', monospace;
                font-size: 20px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
            QLabel#monitor {
                color: #3fb68b;
                font-size: 10px;
                background: transparent;
                border: none;
            }
            QPushButton#capture {
                background: #4c8dff;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
                padding: 8px 0;
            }
            QPushButton#capture:hover { background: #3a7be0; }
            QPushButton#capture:pressed { background: #2a5bbf; }
            QPushButton#cancel_btn {
                background: #1b1f27;
                color: #8a93a3;
                border: 1px solid #262b35;
                border-radius: 6px;
                font-size: 12px;
                padding: 8px 0;
            }
            QPushButton#cancel_btn:hover { color: #e5575f; border-color: #e5575f; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)

        self._title = QLabel("COORDINATE PICKER")
        self._title.setObjectName("title")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._coords_label = QLabel("—,  —")
        self._coords_label.setObjectName("coords")
        self._coords_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._monitor_label = QLabel("Move cursor to your target")
        self._monitor_label.setObjectName("monitor")
        self._monitor_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._hint = QLabel(f"Click Capture  or  press {self._confirm_key.upper()}")
        self._hint.setObjectName("hint")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self._capture_btn = QPushButton(f"⊕  Capture")
        self._capture_btn.setObjectName("capture")
        self._capture_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._capture_btn.clicked.connect(self._on_capture_clicked)

        self._cancel_btn = QPushButton("✕  Cancel")
        self._cancel_btn.setObjectName("cancel_btn")
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self._do_cancel)

        btn_row.addWidget(self._capture_btn, 2)
        btn_row.addWidget(self._cancel_btn, 1)

        root.addWidget(self._title)
        root.addWidget(self._coords_label)
        root.addWidget(self._monitor_label)
        root.addWidget(self._hint)
        root.addLayout(btn_row)

    # ---------------------------------------------------------------- public
    def start(self, near_x: int = 100, near_y: int = 100) -> None:
        """Show the HUD near (near_x, near_y), start polling and key listener."""
        # Place HUD so it doesn't cover the top-left of the screen
        self.move(near_x, near_y)
        self._stop_listener.clear()
        self._start_key_listener()
        self.show()
        self.raise_()
        self._timer.start()

    # --------------------------------------------------------------- internal
    def _refresh(self) -> None:
        x, y = self._coords.cursor_position()
        self._coords_label.setText(f"{x},  {y}")
        mon = self._coords.monitor_at(x, y)
        if mon:
            tag = " (primary)" if mon.primary else f" — Display {mon.index + 1}"
            self._monitor_label.setText(f"{mon.width}×{mon.height}{tag}")
        else:
            self._monitor_label.setText("Outside displays")

    def _on_capture_clicked(self) -> None:
        x, y = self._coords.cursor_position()
        self._close_hud()
        self.captured.emit(x, y)

    def _do_cancel(self) -> None:
        self._close_hud()
        self.cancelled.emit()

    def _close_hud(self) -> None:
        self._timer.stop()
        self._stop_listener.set()
        self.hide()

    def closeEvent(self, event) -> None:
        self._close_hud()
        event.ignore()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._do_cancel()

    # ------------------------------------------------ pynput confirm-key thread
    def _start_key_listener(self) -> None:
        """Background thread listens for the confirm key via pynput."""
        self._stop_listener.clear()
        t = threading.Thread(target=self._listen_for_key, daemon=True)
        t.start()
        self._listener_thread = t

    def _listen_for_key(self) -> None:
        try:
            from pynput import keyboard as kb
            from core.keys import VK_TO_NAME
            import sys

            target = self._confirm_key.lower()

            def on_press(key):
                if self._stop_listener.is_set():
                    return False   # stop listener
                name = None
                # Try VK first (Windows)
                if sys.platform == "win32":
                    vk = getattr(key, "vk", None)
                    if vk and vk in VK_TO_NAME:
                        name = VK_TO_NAME[vk]
                # Fallback to enum name
                if name is None:
                    enum_name = getattr(key, "name", None)
                    if enum_name:
                        name = enum_name.lower()
                if name == target:
                    # Emit on the Qt thread
                    from PySide6.QtCore import QMetaObject, Qt
                    QMetaObject.invokeMethod(
                        self, "_on_capture_clicked",
                        Qt.ConnectionType.QueuedConnection,
                    )
                    return False   # stop listener

            with kb.Listener(on_press=on_press) as listener:
                listener.join()
        except Exception:
            pass   # pynput unavailable — user must click the button


# Keep the old name so macro_editor.py import still works
PickerOverlay = PickerHUD
