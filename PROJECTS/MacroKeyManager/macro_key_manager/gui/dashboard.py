"""Dashboard page — engine status overview and activity log."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGroupBox, QHBoxLayout, QLabel, QPlainTextEdit,
                                QPushButton, QScrollArea, QVBoxLayout, QWidget)

from core import APP_NAME
from core.macro_engine import EngineState
from gui.widgets import Card, make_button, make_label


def _stat_card(title: str, value_role: str = "stat") -> tuple[QFrame, QLabel]:
    card = Card()
    v = QVBoxLayout(card)
    v.setContentsMargins(16, 12, 16, 12)
    v.setSpacing(2)
    cap = make_label(title.upper(), "caption")
    val = make_label("—", value_role)
    v.addWidget(cap)
    v.addWidget(val)
    return card, val


class Dashboard(QWidget):
    start_requested = Signal()
    stop_requested = Signal()
    goto_macros = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)

        # Header
        hdr = QHBoxLayout()
        title = make_label(APP_NAME, "title")
        self._status_chip = QLabel("● STOPPED")
        self._status_chip.setObjectName("StatusChip")
        self._status_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(self._status_chip)
        root.addLayout(hdr)

        # Stat cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self._stat_cards = {}
        for key, title in [("macros", "Configured"), ("active", "Active"),
                            ("executed", "Executed"), ("listener", "Listener")]:
            card, lbl = _stat_card(title)
            self._stat_cards[key] = lbl
            cards_row.addWidget(card, 1)
        root.addLayout(cards_row)

        # Controls
        ctrl = QHBoxLayout()
        self._start_btn = make_button("▶  Start Automation", variant="primary")
        self._stop_btn = make_button("■  Stop")
        self._start_btn.clicked.connect(self.start_requested)
        self._stop_btn.clicked.connect(self.stop_requested)
        ctrl.addWidget(self._start_btn)
        ctrl.addWidget(self._stop_btn)
        ctrl.addStretch()
        q_btn = make_button("⊞  Open Macros")
        q_btn.clicked.connect(self.goto_macros)
        ctrl.addWidget(q_btn)
        root.addLayout(ctrl)

        # Banner (warnings)
        self._banner = QFrame()
        self._banner.setObjectName("Banner")
        bhl = QHBoxLayout(self._banner)
        self._banner_label = make_label("", wrap=True)
        bhl.addWidget(self._banner_label)
        self._banner.setVisible(False)
        root.addWidget(self._banner)

        # Activity log
        log_hdr = QHBoxLayout()
        log_hdr.addWidget(make_label("Activity Log", "section"))
        clear_btn = make_button("Clear", variant="ghost")
        clear_btn.clicked.connect(self._clear_log)
        log_hdr.addStretch()
        log_hdr.addWidget(clear_btn)
        root.addLayout(log_hdr)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(400)
        self._log.setPlaceholderText("Activity will appear here once automation is running…")
        root.addWidget(self._log, 1)

    def _clear_log(self) -> None:
        self._log.clear()

    def on_engine_event(self, event) -> None:
        import datetime
        ts = datetime.datetime.fromtimestamp(event.ts).strftime("%H:%M:%S")
        line = f"[{ts}]  {event.message}"
        self._log.appendPlainText(line)
        cursor = self._log.textCursor()
        from PySide6.QtGui import QTextCursor
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self._log.setTextCursor(cursor)

    def update_status(self, state: EngineState, stats: dict, warnings: list[str]) -> None:
        running = state is EngineState.RUNNING
        paused = state is EngineState.PAUSED
        active = running or paused

        chip_text = {
            EngineState.RUNNING: "● RUNNING",
            EngineState.PAUSED:  "⏸ PAUSED",
            EngineState.STOPPED: "■ STOPPED",
        }[state]
        chip_color = {
            EngineState.RUNNING: "#3fb68b",
            EngineState.PAUSED: "#e0a43a",
            EngineState.STOPPED: "#8a93a3",
        }[state]
        self._status_chip.setText(chip_text)
        self._status_chip.setStyleSheet(f"QLabel#StatusChip{{color:{chip_color};}}")

        self._start_btn.setEnabled(not active)
        self._stop_btn.setEnabled(active)

        s = self._stat_cards
        s["macros"].setText(str(stats.get("total", 0)))
        s["active"].setText(str(stats.get("active", 0)))
        s["executed"].setText(str(stats.get("executed", 0)))
        listener_ok = stats.get("listener_running", False)
        s["listener"].setText("OK" if listener_ok else "—")
        s["listener"].setStyleSheet(f"color: {'#3fb68b' if listener_ok else '#8a93a3'};")

        if warnings:
            self._banner_label.setText("\n".join(f"⚠  {w}" for w in warnings[:3]))
            self._banner.setVisible(True)
        else:
            self._banner.setVisible(False)
