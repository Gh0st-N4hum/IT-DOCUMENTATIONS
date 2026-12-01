"""Profiles page."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
                                QInputDialog, QLabel, QListWidget, QListWidgetItem,
                                QMessageBox, QVBoxLayout, QWidget)

from core.profile_manager import ProfileError, ProfileManager
from gui.widgets import confirm, make_button, make_label, show_error


class ProfilesPage(QWidget):
    profile_switched = Signal(str)
    profile_saved = Signal()

    def __init__(self, manager: ProfileManager, parent=None):
        super().__init__(parent)
        self._mgr = manager
        self._current: str = ""
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        root.addWidget(make_label("Profiles", "title"))
        root.addWidget(make_label(
            "Each profile holds its own set of macros. Switch profiles instantly.", "muted"))

        body = QHBoxLayout()
        body.setSpacing(16)

        self._list = QListWidget()
        self._list.setMaximumWidth(260)
        self._list.itemDoubleClicked.connect(self._on_switch)
        body.addWidget(self._list)

        btns = QVBoxLayout()
        btns.setSpacing(8)
        btns.setAlignment(Qt.AlignmentFlag.AlignTop)
        actions = [
            ("Switch to Selected", "primary", self._on_switch),
            ("New Profile", "", self._on_new),
            ("Rename", "", self._on_rename),
            ("Duplicate", "", self._on_duplicate),
            ("Export…", "", self._on_export),
            ("Import…", "", self._on_import),
            ("Delete", "danger", self._on_delete),
        ]
        for label, variant, slot in actions:
            b = make_button(label, variant=variant)
            b.clicked.connect(slot)
            btns.addWidget(b)
        body.addLayout(btns)
        body.addStretch()
        root.addLayout(body, 1)

    def refresh(self, current: str = "") -> None:
        if current:
            self._current = current
        self._list.clear()
        for name in self._mgr.list_profiles():
            item = QListWidgetItem(name)
            if name.lower() == self._current.lower():
                from PySide6.QtGui import QFont
                f = item.font(); f.setBold(True); item.setFont(f)
                item.setText(f"{name}  ✓")
            self._list.addItem(item)

    def _selected_name(self):
        item = self._list.currentItem()
        if not item:
            show_error(self, "Please select a profile first.")
            return None
        return item.text().replace("  ✓", "")

    def _on_switch(self) -> None:
        name = self._selected_name()
        if name:
            self.profile_switched.emit(name)

    def _on_new(self) -> None:
        name, ok = QInputDialog.getText(self, "New Profile", "Profile name:")
        if not ok or not name.strip():
            return
        try:
            self._mgr.create_profile(name.strip())
        except ProfileError as exc:
            show_error(self, exc)
            return
        self.refresh()

    def _on_rename(self) -> None:
        old = self._selected_name()
        if not old:
            return
        new, ok = QInputDialog.getText(self, "Rename Profile", "New name:", text=old)
        if not ok or not new.strip():
            return
        try:
            self._mgr.rename_profile(old, new.strip())
        except ProfileError as exc:
            show_error(self, exc)
            return
        if old.lower() == self._current.lower():
            self._current = new.strip()
        self.refresh()

    def _on_duplicate(self) -> None:
        name = self._selected_name()
        if not name:
            return
        try:
            copy = self._mgr.duplicate_profile(name)
        except ProfileError as exc:
            show_error(self, exc)
            return
        self.refresh()

    def _on_export(self) -> None:
        name = self._selected_name()
        if not name:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Profile", f"{name}.json",
                                               "JSON files (*.json)")
        if not path:
            return
        try:
            self._mgr.export_profile(name, path)
        except ProfileError as exc:
            show_error(self, exc)

    def _on_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Profile", "", "JSON files (*.json)")
        if not path:
            return
        try:
            profile, warns = self._mgr.import_profile(path)
        except ProfileError as exc:
            show_error(self, exc)
            return
        if warns:
            QMessageBox.information(self, "Profile Imported",
                                    "Imported with some issues:\n\n" + "\n".join(warns))
        self.refresh()

    def _on_delete(self) -> None:
        name = self._selected_name()
        if not name:
            return
        if not confirm(self, f"Delete profile '{name}'? This cannot be undone.", yes="Delete"):
            return
        try:
            self._mgr.delete_profile(name)
        except ProfileError as exc:
            show_error(self, exc)
            return
        if name.lower() == self._current.lower():
            names = self._mgr.list_profiles()
            if names:
                self.profile_switched.emit(names[0])
        self.refresh()
