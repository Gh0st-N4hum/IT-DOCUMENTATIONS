"""Settings page."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QCheckBox, QDoubleSpinBox, QFormLayout,
                                QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                                QVBoxLayout, QWidget)

from core.keys import format_combo, normalize_combo
from core.models import THEMES, Settings, ValidationError
from core import startup
from gui.widgets import make_button, make_label, show_error


class ShortcutCapture(QLineEdit):
    """Click → type a shortcut → press Enter to confirm."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("Click, then press your shortcut…")
        self.setReadOnly(True)
        self._pending: list[str] = []
        self._capturing = False
        self._engine = None

    def set_engine(self, engine) -> None:
        self._engine = engine

    def mousePressEvent(self, event) -> None:
        if not self._capturing:
            self._capturing = True
            self._pending.clear()
            self.setText("— press your shortcut —")
            if self._engine:
                self._engine.block("capturing shortcut")
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QKeySequence
        key = event.key()
        if not self._capturing:
            return
        if key == Qt.Key.Key_Escape:
            self._cancel()
            return
        seq = QKeySequence(event.keyCombination()).toString(QKeySequence.SequenceFormat.PortableText)
        if seq:
            self.setText(seq)

    def keyReleaseEvent(self, event) -> None:
        if not self._capturing:
            return
        from PySide6.QtCore import Qt
        mods = event.modifiers()
        # Only commit once all modifier keys are released
        no_mods = (mods == Qt.KeyboardModifier.NoModifier)
        from PySide6.QtGui import QKeySequence
        seq = QKeySequence(event.keyCombination()).toString(QKeySequence.SequenceFormat.PortableText)
        if seq and no_mods or (not seq and no_mods and self.text() not in ("— press your shortcut —", "")):
            self._commit()

    def _commit(self) -> None:
        self._capturing = False
        if self._engine:
            self._engine.unblock("capturing shortcut")

    def _cancel(self) -> None:
        self._capturing = False
        if self._engine:
            self._engine.unblock("capturing shortcut")
        self.clear()


class SettingsPage(QWidget):
    settings_changed = Signal(object)   # Settings

    def __init__(self, parent=None):
        super().__init__(parent)
        self._settings: Settings = Settings()
        self._engine = None
        self._build()

    def set_engine(self, engine) -> None:
        self._engine = engine
        for w in self.findChildren(ShortcutCapture):
            w.set_engine(engine)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)
        root.addWidget(make_label("Settings", "title"))

        # ----- General -----
        gen = QGroupBox("General")
        gf = QFormLayout(gen)
        self._start_on_launch = QCheckBox("Start automation when application opens")
        self._tray = QCheckBox("Minimize to system tray when closed")
        self._startup = QCheckBox("Launch automatically with Windows")
        if not startup.is_supported():
            self._startup.setEnabled(False)
            self._startup.setToolTip("Only available on Windows")
        gf.addRow("", self._start_on_launch)
        gf.addRow("", self._tray)
        gf.addRow("", self._startup)
        root.addWidget(gen)

        # ----- Hotkeys -----
        hk = QGroupBox("Hotkeys")
        hf = QFormLayout(hk)
        self._emergency_edit = ShortcutCapture()
        self._pause_edit = ShortcutCapture()
        self._picker_edit = ShortcutCapture()
        hf.addRow("Emergency stop:", self._emergency_edit)
        hf.addRow("Pause / resume:", self._pause_edit)
        hf.addRow("Picker confirm key:", self._picker_edit)
        root.addWidget(hk)

        # ----- Mouse -----
        ms = QGroupBox("Mouse defaults")
        mf = QFormLayout(ms)
        self._move_dur = QDoubleSpinBox(); self._move_dur.setRange(0, 10); self._move_dur.setDecimals(3); self._move_dur.setSuffix(" s")
        self._click_delay = QDoubleSpinBox(); self._click_delay.setRange(0, 10); self._click_delay.setDecimals(3); self._click_delay.setSuffix(" s")
        mf.addRow("Move duration:", self._move_dur)
        mf.addRow("Click delay:", self._click_delay)
        root.addWidget(ms)

        # ----- Theme -----
        ap = QGroupBox("Appearance")
        af = QFormLayout(ap)
        self._theme_combo = QComboBox()
        for t in THEMES:
            self._theme_combo.addItem(t.capitalize(), t)
        af.addRow("Theme:", self._theme_combo)
        root.addWidget(ap)

        root.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        reset_btn = make_button("Reset to defaults")
        reset_btn.clicked.connect(self._reset)
        save_btn = make_button("Save settings", variant="primary")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(reset_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def load_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._start_on_launch.setChecked(settings.start_automation_on_launch)
        self._tray.setChecked(settings.minimize_to_tray)
        self._startup.setChecked(startup.is_enabled() if startup.is_supported() else False)
        self._emergency_edit.setText(format_combo(settings.emergency_stop_key))
        self._pause_edit.setText(format_combo(settings.pause_key))
        self._picker_edit.setText(format_combo(settings.picker_confirm_key))
        self._move_dur.setValue(settings.default_move_duration)
        self._click_delay.setValue(settings.default_click_delay)
        idx = self._theme_combo.findData(settings.theme)
        if idx >= 0:
            self._theme_combo.setCurrentIndex(idx)

    def _harvest(self) -> Settings:
        def _parse_shortcut(widget: ShortcutCapture, name: str) -> str:
            text = widget.text().strip()
            if not text:
                raise ValidationError(f"{name} cannot be empty.")
            # QKeySequence uses e.g. "Ctrl+F12", normalize to our form
            try:
                return normalize_combo(text)
            except ValueError as exc:
                raise ValidationError(f"{name}: {exc}") from None

        s = Settings(
            start_automation_on_launch=self._start_on_launch.isChecked(),
            minimize_to_tray=self._tray.isChecked(),
            launch_on_startup=self._startup.isChecked() and startup.is_supported(),
            emergency_stop_key=_parse_shortcut(self._emergency_edit, "Emergency stop key"),
            pause_key=_parse_shortcut(self._pause_edit, "Pause key"),
            picker_confirm_key=_parse_shortcut(self._picker_edit, "Picker confirm key"),
            default_move_duration=self._move_dur.value(),
            default_click_delay=self._click_delay.value(),
            theme=self._theme_combo.currentData(),
        )
        s.validate()
        return s

    def _save(self) -> None:
        try:
            settings = self._harvest()
        except ValidationError as exc:
            show_error(self, str(exc))
            return
        if startup.is_supported():
            try:
                startup.set_enabled(settings.launch_on_startup)
            except OSError as exc:
                show_error(self, f"Could not change startup setting: {exc}")
        self._settings = settings
        self.settings_changed.emit(settings)

    def _reset(self) -> None:
        self.load_settings(Settings())
