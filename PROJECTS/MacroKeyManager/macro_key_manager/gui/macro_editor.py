"""Macro editor dialog — creates and edits a single macro.

Supports three macro types selectable via tab strip:
  Mouse click  — move to coordinates + click
  Type text    — type a string (with optional enter at the end)
  Send hotkey  — press a key combination
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QFormLayout,
                                QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                                QPushButton, QComboBox, QPlainTextEdit,
                                QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from core.coordinate_manager import CoordinateManager
from core.keys import format_combo, normalize_combo
from core.models import (ACTION_LABELS, MACRO_TYPE_LABELS, Macro, MacroType,
                          MouseAction, ValidationError, _new_id, find_key_conflict)
from gui.coordinate_picker import PickerOverlay
from gui.keyboard_mapper import KeyboardMapper
from gui.widgets import make_button, make_label, show_error


class MacroEditorDialog(QDialog):
    saved = Signal(object)   # Macro

    def __init__(self, coords: CoordinateManager, existing_macros: list,
                 macro: Optional[Macro] = None, engine=None, parent=None,
                 confirm_key: str = "f8"):
        super().__init__(parent)
        self.setWindowTitle("Edit Macro" if macro else "New Macro")
        self.setMinimumSize(1050, 680)
        self.setModal(True)

        self._coords = coords
        self._all_macros = existing_macros
        self._original = macro
        self._engine = engine
        self._confirm_key = confirm_key
        self._overlay: Optional[PickerOverlay] = None

        self._build()
        if macro:
            self._load(macro)
        else:
            self._on_type_changed(0)   # default to Mouse

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(20, 20, 20, 20)

        # ---- LEFT: keyboard mapper ----
        left = QVBoxLayout()
        left.addWidget(make_label("Keyboard Mapper", "section"))
        left.addWidget(make_label("Select the trigger key (then toggle modifiers)", "muted"))
        left.addSpacing(8)
        self._mapper = KeyboardMapper()
        self._mapper.key_selected.connect(self._on_mapper_key)
        left.addWidget(self._mapper)

        combo_row = QHBoxLayout()
        self._key_display = make_label("— none —", "key")
        self._key_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._clear_key_btn = make_button("Clear", variant="ghost")
        self._clear_key_btn.clicked.connect(self._clear_key)
        combo_row.addWidget(self._key_display)
        combo_row.addWidget(self._clear_key_btn)
        left.addSpacing(8)
        left.addLayout(combo_row)

        self._conflict_label = make_label("", "error")
        self._conflict_label.setWordWrap(True)
        left.addWidget(self._conflict_label)
        left.addStretch()
        root.addLayout(left, 6)

        # ---- RIGHT: form ----
        right = QVBoxLayout()
        right.setSpacing(12)
        right.addWidget(make_label("Macro Settings", "section"))

        # Name
        name_row = QFormLayout()
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("My Macro")
        name_row.addRow("Name:", self._name_edit)
        right.addLayout(name_row)

        # Macro type tabs
        type_row = QHBoxLayout()
        type_row.addWidget(make_label("Type:", "muted"))
        self._type_btns: list[QPushButton] = []
        for i, (key, label) in enumerate(MACRO_TYPE_LABELS.items()):
            b = QPushButton(label)
            b.setProperty("variant", "segment")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _, idx=i: self._on_type_changed(idx))
            self._type_btns.append(b)
            type_row.addWidget(b)
        type_row.addStretch()
        right.addLayout(type_row)

        # Stacked panels
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_mouse_panel())
        self._stack.addWidget(self._build_text_panel())
        self._stack.addWidget(self._build_hotkey_panel())
        right.addWidget(self._stack)

        # Enabled
        self._enabled_check = QCheckBox("Macro is active")
        self._enabled_check.setChecked(True)
        right.addWidget(self._enabled_check)

        right.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        self._save_btn = make_button("Save macro", variant="primary")
        self._save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel)
        btn_row.addWidget(self._save_btn)
        right.addLayout(btn_row)

        root.addLayout(right, 4)

    def _build_mouse_panel(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)

        form = QFormLayout()

        # Speed slider
        speed_row = QHBoxLayout()
        self._instant_check = QCheckBox("Instant (no animation)")
        self._instant_check.setChecked(True)
        self._instant_check.stateChanged.connect(self._on_instant_toggled)
        self._move_dur = QDoubleSpinBox()
        self._move_dur.setRange(0, 5)
        self._move_dur.setDecimals(2)
        self._move_dur.setSuffix(" s")
        self._move_dur.setValue(0.0)
        self._move_dur.setEnabled(False)
        speed_row.addWidget(self._instant_check)
        speed_row.addWidget(self._move_dur)
        speed_row.addStretch()
        form.addRow("Speed:", speed_row)

        # Coordinates
        coord_row = QHBoxLayout()
        self._x_edit = QSpinBox(); self._x_edit.setRange(-32768, 32767); self._x_edit.setFixedWidth(90)
        self._y_edit = QSpinBox(); self._y_edit.setRange(-32768, 32767); self._y_edit.setFixedWidth(90)
        self._pick_btn = make_button("⊕  Pick on screen", variant="primary")
        self._pick_btn.clicked.connect(self._start_picker)
        for w2 in (QLabel("X:"), self._x_edit, QLabel("Y:"), self._y_edit, self._pick_btn):
            coord_row.addWidget(w2)
        coord_row.addStretch()
        form.addRow("Position:", coord_row)

        self._mon_label = make_label("", "muted")
        form.addRow("", self._mon_label)
        self._x_edit.valueChanged.connect(self._update_mon_label)
        self._y_edit.valueChanged.connect(self._update_mon_label)

        self._action_combo = QComboBox()
        for key, label in ACTION_LABELS.items():
            self._action_combo.addItem(label, key)
        form.addRow("Action:", self._action_combo)

        self._click_delay = QDoubleSpinBox()
        self._click_delay.setRange(0, 5); self._click_delay.setDecimals(3); self._click_delay.setSuffix(" s")
        form.addRow("Click delay:", self._click_delay)

        v.addLayout(form)
        v.addStretch()
        return w

    def _build_text_panel(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        v.addWidget(make_label(
            "The text below will be typed character by character when the trigger key is pressed.",
            "muted", wrap=True))

        self._text_edit = QPlainTextEdit()
        self._text_edit.setPlaceholderText("Type your text here…\nUse Shift+Enter for a new line inside this box.")
        self._text_edit.setMaximumHeight(120)
        v.addWidget(self._text_edit)

        opts = QFormLayout()
        self._append_enter = QCheckBox("Press Enter after typing")
        self._append_enter.setChecked(True)
        opts.addRow("", self._append_enter)

        self._type_interval = QDoubleSpinBox()
        self._type_interval.setRange(0, 1); self._type_interval.setDecimals(3); self._type_interval.setSuffix(" s")
        self._type_interval.setToolTip("Delay between each keystroke. 0 = instant.")
        opts.addRow("Keystroke interval:", self._type_interval)
        v.addLayout(opts)
        v.addStretch()
        return w

    def _build_hotkey_panel(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        v.addWidget(make_label(
            "Send a key combination — e.g. Ctrl+C, Ctrl+Alt+Delete, Win+D.",
            "muted", wrap=True))

        hk_row = QHBoxLayout()
        hk_row.addWidget(make_label("Hotkey to send:"))
        self._hotkey_edit = QLineEdit()
        self._hotkey_edit.setPlaceholderText("e.g.  ctrl+c  or  win+d")
        self._hotkey_edit.setToolTip(
            "Type the key combination using + as separator.\n"
            "Modifiers: ctrl, alt, shift, win\n"
            "Examples: ctrl+c   ctrl+shift+esc   win+d   alt+f4")
        hk_row.addWidget(self._hotkey_edit)
        v.addLayout(hk_row)

        self._hotkey_error = make_label("", "error")
        v.addWidget(self._hotkey_error)
        self._hotkey_edit.textChanged.connect(self._validate_hotkey_live)

        # Quick-pick common hotkeys
        v.addWidget(make_label("Quick picks:", "muted"))
        grid = QHBoxLayout()
        for combo in ("ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+a",
                       "ctrl+s", "win+d", "alt+f4", "ctrl+shift+esc"):
            b = QPushButton(combo)
            b.setProperty("variant", "ghost")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(26)
            b.clicked.connect(lambda _, c=combo: self._hotkey_edit.setText(c))
            grid.addWidget(b)
        grid.addStretch()
        v.addLayout(grid)
        v.addStretch()
        return w

    # ---------------------------------------------------------------- helpers
    def _on_type_changed(self, idx: int) -> None:
        self._stack.setCurrentIndex(idx)
        for i, b in enumerate(self._type_btns):
            b.setChecked(i == idx)

    def _on_instant_toggled(self, state: int) -> None:
        instant = bool(state)
        self._move_dur.setEnabled(not instant)
        if instant:
            self._move_dur.setValue(0.0)

    def _update_mon_label(self) -> None:
        self._mon_label.setText(self._coords.describe(self._x_edit.value(), self._y_edit.value()))

    def _on_mapper_key(self, combo: str) -> None:
        self._key_display.setText(format_combo(combo))
        self._check_conflict(combo)

    def _clear_key(self) -> None:
        self._mapper.clear_selection()
        self._key_display.setText("— none —")
        self._conflict_label.clear()

    def _check_conflict(self, combo: str) -> None:
        exclude = self._original.id if self._original else None
        from core.models import find_key_conflict
        conflict = find_key_conflict(self._all_macros, combo, exclude)
        if conflict:
            self._conflict_label.setText(
                f"⚠  '{format_combo(combo)}' is already used by '{conflict.name}'.")
        else:
            self._conflict_label.clear()

    def _validate_hotkey_live(self, text: str) -> None:
        if not text.strip():
            self._hotkey_error.clear()
            return
        try:
            normalize_combo(text.strip())
            self._hotkey_error.clear()
        except ValueError as exc:
            self._hotkey_error.setText(f"⚠  {exc}")

    # ---- coordinate picker ----
    def _start_picker(self) -> None:
        if self._engine:
            self._engine.block("picking a screen position")
        if self._overlay is None:
            self._overlay = PickerOverlay(self._coords, self._confirm_key)
            self._overlay.captured.connect(self._on_captured)
            self._overlay.captured.connect(lambda x, y: self._on_picker_closed())
            self._overlay.cancelled.connect(self._on_picker_closed)
        from PySide6.QtWidgets import QApplication
        screen = QApplication.primaryScreen().geometry()
        self._overlay.start(near_x=screen.width() - 320, near_y=40)

    def _on_captured(self, x: int, y: int) -> None:
        self._x_edit.setValue(x)
        self._y_edit.setValue(y)

    def _on_picker_closed(self) -> None:
        self._overlay = None
        if self._engine:
            self._engine.unblock("picking a screen position")

    # ------------------------------------------------------------------ load
    def _load(self, m: Macro) -> None:
        self._name_edit.setText(m.name)
        self._enabled_check.setChecked(m.enabled)

        mtype = getattr(m, "macro_type", MacroType.MOUSE.value)
        type_idx = {MacroType.MOUSE.value: 0, MacroType.TYPE_TEXT.value: 1,
                    MacroType.HOTKEY.value: 2}.get(mtype, 0)
        self._on_type_changed(type_idx)

        # Mouse panel
        self._x_edit.setValue(m.x)
        self._y_edit.setValue(m.y)
        idx = self._action_combo.findData(m.action)
        if idx >= 0:
            self._action_combo.setCurrentIndex(idx)
        if m.move_duration and m.move_duration > 0:
            self._instant_check.setChecked(False)
            self._move_dur.setValue(m.move_duration)
            self._move_dur.setEnabled(True)
        else:
            self._instant_check.setChecked(True)
            self._move_dur.setValue(0.0)
        if m.click_delay:
            self._click_delay.setValue(m.click_delay)
        self._update_mon_label()

        # Text panel
        text = getattr(m, "text_payload", "")
        if getattr(m, "macro_type", "") == MacroType.TYPE_TEXT.value:
            # Strip trailing \n that was added by append_enter
            if text.endswith("\n"):
                self._append_enter.setChecked(True)
                text = text[:-1]
            else:
                self._append_enter.setChecked(False)
        self._text_edit.setPlainText(text)
        self._type_interval.setValue(getattr(m, "type_interval", 0.0))

        # Hotkey panel
        self._hotkey_edit.setText(getattr(m, "hotkey_payload", ""))

        # Keyboard mapper
        self._mapper.set_assigned({mc.key: mc.name for mc in self._all_macros
                                   if not self._original or mc.id != self._original.id})
        if m.key:
            self._mapper.select_combo(m.key)
            self._key_display.setText(format_combo(m.key))

    # ------------------------------------------------------------------ save
    def _save(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            show_error(self, "Please enter a name for this macro.")
            return
        combo = self._mapper.current_combo()
        if not combo:
            show_error(self, "Please select a trigger key on the keyboard mapper.")
            return
        exclude = self._original.id if self._original else None
        from core.models import find_key_conflict
        conflict = find_key_conflict(self._all_macros, combo, exclude)
        if conflict:
            show_error(self, f"'{format_combo(combo)}' is already used by '{conflict.name}'.")
            return

        type_idx = self._stack.currentIndex()
        mtype_keys = list(MACRO_TYPE_LABELS.keys())
        mtype = mtype_keys[type_idx]

        # Validate type-specific fields
        text_payload = ""
        hotkey_payload = ""
        type_interval = 0.0

        if mtype == MacroType.TYPE_TEXT.value:
            text = self._text_edit.toPlainText()
            if self._append_enter.isChecked():
                text += "\n"
            if not text.strip():
                show_error(self, "Please enter some text to type.")
                return
            text_payload = text
            type_interval = self._type_interval.value()

        elif mtype == MacroType.HOTKEY.value:
            raw = self._hotkey_edit.text().strip()
            if not raw:
                show_error(self, "Please enter a hotkey combination.")
                return
            try:
                hotkey_payload = normalize_combo(raw)
            except ValueError as exc:
                show_error(self, f"Invalid hotkey: {exc}")
                return

        move_dur = None if self._instant_check.isChecked() else self._move_dur.value()
        delay = self._click_delay.value() or None

        try:
            macro = Macro(
                name=name, key=combo,
                x=self._x_edit.value(), y=self._y_edit.value(),
                action=self._action_combo.currentData(),
                enabled=self._enabled_check.isChecked(),
                move_duration=move_dur, click_delay=delay,
                id=self._original.id if self._original else _new_id(),
                macro_type=mtype,
                text_payload=text_payload,
                hotkey_payload=hotkey_payload,
                type_interval=type_interval,
            ).validated()
        except ValidationError as exc:
            show_error(self, str(exc))
            return

        self.saved.emit(macro)
        self.accept()
