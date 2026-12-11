"""Visual keyboard mapper widget.

Displays a full layout. Keys assigned to macros are highlighted. Clicking a
key selects it and emits ``key_selected``. The widget also tracks which
modifier buttons are toggled to build combinations.
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                                QPushButton, QVBoxLayout, QWidget)

from core.keys import MODIFIERS, build_combo, format_combo

# (label, canonical key, weight)  — weight is relative column span (1=1 unit)
_ROWS: list[list[tuple[str, str, float]]] = [
    [("Esc","esc",1.5),("F1","f1",1),("F2","f2",1),("F3","f3",1),("F4","f4",1),
     ("","",0.5),("F5","f5",1),("F6","f6",1),("F7","f7",1),("F8","f8",1),
     ("","",0.5),("F9","f9",1),("F10","f10",1),("F11","f11",1),("F12","f12",1),
     ("","",0.5),("PrtSc","printscreen",1),("ScrLk","scrolllock",1),("Pause","pause",1)],
    [("","",0.25)],  # gap row
    [("`","` ",1),(  "1","1",1),("2","2",1),("3","3",1),("4","4",1),("5","5",1),
     ("6","6",1),("7","7",1),("8","8",1),("9","9",1),("0","0",1),("-","-",1),
     ("=","=",1),("⌫ Bksp","backspace",2)],
    [("Tab","tab",1.5),("Q","q",1),("W","w",1),("E","e",1),("R","r",1),("T","t",1),
     ("Y","y",1),("U","u",1),("I","i",1),("O","o",1),("P","p",1),("[","[",1),("]","]",1),
     ("\\","\\",1.5)],
    [("Caps Lk","capslock",1.75),("A","a",1),("S","s",1),("D","d",1),("F","f",1),
     ("G","g",1),("H","h",1),("J","j",1),("K","k",1),("L","l",1),(";",";",1),
     ("'","'",1),("Enter","enter",2.25)],
    [("⇧ Shift","shift",2.25),("Z","z",1),("X","x",1),("C","c",1),("V","v",1),
     ("B","b",1),("N","n",1),("M","m",1),(",",",",1),(".",". ",1),("/","/",1),
     ("⇧ Shift","shift",2.75)],
    [("Ctrl","ctrl",1.25),("Win","win",1.25),("Alt","alt",1.25),("Space","space",6.25),
     ("Alt","alt",1.25),("Win","win",1.25),("Menu","menu",1.25),("Ctrl","ctrl",1.25)],
]


class KeyCap(QPushButton):
    def __init__(self, label: str, canonical: str, min_w: int):
        super().__init__(label)
        self.canonical = canonical
        self.setObjectName("KeyCap")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("state", "")
        self.setMinimumWidth(min_w)
        self.setFixedHeight(36)
        self.setCheckable(True)


class ModButton(QPushButton):
    def __init__(self, label: str, canonical: str):
        super().__init__(label)
        self.canonical = canonical
        self.setObjectName("ModCap")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(36)


class KeyboardMapper(QWidget):
    key_selected = Signal(str)   # emits a canonical combo string

    UNIT = 42  # px per key unit

    def __init__(self, parent=None):
        super().__init__(parent)
        self._assigned: dict[str, str] = {}  # canonical key -> macro name
        self._selected_main: Optional[str] = None
        self._mods: set[str] = set()
        self._keys: list[KeyCap] = []
        self._mods_btns: list[ModButton] = []
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(4)
        root.setContentsMargins(0, 0, 0, 0)
        for row in _ROWS:
            if len(row) == 1 and row[0][1] == "":
                root.addSpacing(6)
                continue
            hl = QHBoxLayout()
            hl.setSpacing(4)
            hl.setContentsMargins(0, 0, 0, 0)
            for label, key, w in row:
                min_w = max(36, int(w * self.UNIT))
                if not key:
                    hl.addSpacing(min_w)
                    continue
                if key in MODIFIERS:
                    btn = ModButton(label, key)
                    btn.toggled.connect(self._on_mod_toggled)
                    self._mods_btns.append(btn)
                    hl.addWidget(btn, int(w * 10))
                else:
                    cap = KeyCap(label, key, min_w)
                    cap.clicked.connect(lambda checked, k=key: self._on_key_clicked(k))
                    self._keys.append(cap)
                    hl.addWidget(cap, int(w * 10))
            hl.addStretch()
            root.addLayout(hl)

    def _on_mod_toggled(self, checked: bool) -> None:
        sender = self.sender()
        if checked:
            self._mods.add(sender.canonical)
        else:
            self._mods.discard(sender.canonical)
        self._refresh()

    def _on_key_clicked(self, key: str) -> None:
        if self._selected_main == key:
            self._selected_main = None
        else:
            self._selected_main = key
        self._refresh()
        if self._selected_main:
            combo = build_combo(self._mods, self._selected_main)
            self.key_selected.emit(combo)

    def _refresh(self) -> None:
        from gui.widgets import repolish
        combo = build_combo(self._mods, self._selected_main) if self._selected_main else None
        for cap in self._keys:
            if cap.canonical == self._selected_main:
                state = "selected"
            elif cap.canonical in self._assigned:
                state = "enabled"
            else:
                state = ""
            cap.setProperty("state", state)
            cap.setChecked(state == "selected")
            tooltip = self._assigned.get(cap.canonical, "")
            cap.setToolTip(f"Assigned to: {tooltip}" if tooltip else "")
            repolish(cap)
        # update mod buttons' tooltips
        for btn in self._mods_btns:
            btn.setChecked(btn.canonical in self._mods)
            btn.setToolTip("Active modifier" if btn.canonical in self._mods else "")

    def set_assigned(self, mapping: dict[str, str]) -> None:
        """mapping: canonical combo -> macro name"""
        self._assigned = mapping
        self._refresh()

    def select_combo(self, combo: str) -> None:
        """Pre-select a combo from code (e.g. when editing an existing macro)."""
        from core.keys import split_combo
        mods, main = split_combo(combo)
        self._mods = set(mods)
        self._selected_main = main
        for btn in self._mods_btns:
            btn.setChecked(btn.canonical in self._mods)
        self._refresh()

    def clear_selection(self) -> None:
        self._selected_main = None
        self._mods.clear()
        for btn in self._mods_btns:
            btn.setChecked(False)
        self._refresh()

    def current_combo(self) -> Optional[str]:
        if self._selected_main is None:
            return None
        return build_combo(self._mods, self._selected_main)
