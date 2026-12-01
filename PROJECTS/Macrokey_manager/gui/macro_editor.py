"""Macro editor dialog — creates and edits a single macro.

Layout:
  Left column  — visual keyboard mapper
  Right column — coordinate picker + action selector + toggles
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFormLayout, QGroupBox,
                                QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                                QPushButton, QVBoxLayout, QComboBox, QCheckBox, QWidget)

from core.coordinate_manager import CoordinateManager
from core.keys import format_combo, is_valid_combo, normalize_combo
from core.models import ACTION_LABELS, Macro, MouseAction, ValidationError, _new_id, find_key_conflict
from gui.coordinate_picker import PickerOverlay
from gui.keyboard_mapper import KeyboardMapper
from gui.widgets import make_button, make_label, repolish, show_error


class MacroEditorDialog(QDialog):
    saved = Signal(object)  # emits Macro

    def __init__(self, coords: CoordinateManager, existing_macros: list,
                 macro: Optional[Macro] = None, engine=None, parent=None,
                 confirm_key: str = "f8"):
        super().__init__(parent)
        self.setWindowTitle("Edit Macro" if macro else "New Macro")
        self.setMinimumSize(1050, 620)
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

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(20, 20, 20, 20)

        # ---- LEFT: keyboard mapper ----
        left = QVBoxLayout()
        left.addWidget(make_label("Keyboard Mapper", "section"))
        left.addWidget(make_label("Select a key (then toggle modifiers)", "muted"))
        left.addSpacing(8)
        self._mapper = KeyboardMapper()
        self._mapper.key_selected.connect(self._on_mapper_key)
        left.addWidget(self._mapper)

        # Key display
        combo_row = QHBoxLayout()
        self._key_display = make_label("— none —", "key")
        self._key_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        combo_row.addWidget(self._key_display)
        self._clear_key_btn = make_button("Clear", variant="ghost")
        self._clear_key_btn.clicked.connect(self._clear_key)
        combo_row.addWidget(self._clear_key_btn)
        left.addSpacing(8)
        left.addLayout(combo_row)
        left.addStretch()
        root.addLayout(left, 6)

        # ---- RIGHT: form ----
        right = QVBoxLayout()
        right.setSpacing(12)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(10)

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("My Macro")
        form.addRow("Name:", self._name_edit)

        # Coordinate row
        coord_row = QHBoxLayout()
        self._x_edit = self._spin(-32768, 32767, "X")
        self._y_edit = self._spin(-32768, 32767, "Y")
        self._pick_btn = make_button("⊕  Pick on screen", variant="primary")
        self._pick_btn.clicked.connect(self._start_picker)
        coord_row.addWidget(QLabel("X:"))
        coord_row.addWidget(self._x_edit)
        coord_row.addSpacing(10)
        coord_row.addWidget(QLabel("Y:"))
        coord_row.addWidget(self._y_edit)
        coord_row.addSpacing(10)
        coord_row.addWidget(self._pick_btn)
        form.addRow("Position:", coord_row)

        self._mon_label = make_label("", "muted")
        form.addRow("", self._mon_label)
        self._x_edit.valueChanged.connect(self._update_mon_label)
        self._y_edit.valueChanged.connect(self._update_mon_label)

        self._action_combo = QComboBox()
        for key, label in ACTION_LABELS.items():
            self._action_combo.addItem(label, key)
        form.addRow("Action:", self._action_combo)

        self._enabled_check = QCheckBox("Macro is active")
        self._enabled_check.setChecked(True)
        form.addRow("", self._enabled_check)

        right.addWidget(make_label("Macro Settings", "section"))
        right.addLayout(form)

        # Timing overrides
        timing_box = QGroupBox("Timing (blank = use defaults)")
        timing_form = QFormLayout(timing_box)
        self._move_dur = self._dspin(0.0, 10.0, "s", optional=True)
        self._click_delay = self._dspin(0.0, 10.0, "s", optional=True)
        timing_form.addRow("Move duration:", self._move_dur)
        timing_form.addRow("Click delay:", self._click_delay)
        right.addWidget(timing_box)

        self._conflict_label = make_label("", "error")
        self._conflict_label.setWordWrap(True)
        right.addWidget(self._conflict_label)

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

    # ---- helpers ----
    def _spin(self, lo, hi, placeholder):
        from PySide6.QtWidgets import QSpinBox
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setFixedWidth(100)
        return s

    def _dspin(self, lo, hi, suffix, optional=False):
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(3)
        s.setSuffix(f" {suffix}")
        if optional:
            s.setSpecialValueText("default")
            s.setValue(lo)
        return s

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
        conflict = find_key_conflict(self._all_macros, combo, exclude)
        if conflict:
            self._conflict_label.setText(f"⚠  '{format_combo(combo)}' is already used by '{conflict.name}'.")
        else:
            self._conflict_label.clear()

    # ---- coordinate picker ----
    def _start_picker(self) -> None:
        if self._engine:
            self._engine.block("picking a screen position")
        if self._overlay is None:
            self._overlay = PickerOverlay(self._coords, self._confirm_key)
            self._overlay.captured.connect(self._on_captured)
            self._overlay.destroyed.connect(self._on_picker_closed)
        self._overlay.start()

    def _on_captured(self, x: int, y: int) -> None:
        self._x_edit.setValue(x)
        self._y_edit.setValue(y)

    def _on_picker_closed(self) -> None:
        self._overlay = None
        if self._engine:
            self._engine.unblock("picking a screen position")

    # ---- load / save ----
    def _load(self, m: Macro) -> None:
        self._name_edit.setText(m.name)
        self._x_edit.setValue(m.x)
        self._y_edit.setValue(m.y)
        idx = self._action_combo.findData(m.action)
        if idx >= 0:
            self._action_combo.setCurrentIndex(idx)
        self._enabled_check.setChecked(m.enabled)
        if m.move_duration is not None:
            self._move_dur.setValue(m.move_duration)
        if m.click_delay is not None:
            self._click_delay.setValue(m.click_delay)
        self._mapper.set_assigned({mc.key: mc.name for mc in self._all_macros
                                   if not self._original or mc.id != self._original.id})
        if m.key:
            self._mapper.select_combo(m.key)
            self._key_display.setText(format_combo(m.key))
        self._update_mon_label()

    def _save(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            show_error(self, "Please enter a name for this macro.")
            return
        combo = self._mapper.current_combo()
        if not combo:
            show_error(self, "Please select a key on the keyboard mapper.")
            return
        exclude = self._original.id if self._original else None
        conflict = find_key_conflict(self._all_macros, combo, exclude)
        if conflict:
            show_error(self, f"'{format_combo(combo)}' is already used by '{conflict.name}'.\n"
                       "Please choose a different key.")
            return
        move = self._move_dur.value() if self._move_dur.value() > 0 else None
        delay = self._click_delay.value() if self._click_delay.value() > 0 else None
        try:
            macro = Macro(
                name=name, key=combo,
                x=self._x_edit.value(), y=self._y_edit.value(),
                action=self._action_combo.currentData(),
                enabled=self._enabled_check.isChecked(),
                move_duration=move, click_delay=delay,
                id=self._original.id if self._original else _new_id(),
            ).validated()
        except ValidationError as exc:
            show_error(self, str(exc))
            return
        self.saved.emit(macro)
        self.accept()
