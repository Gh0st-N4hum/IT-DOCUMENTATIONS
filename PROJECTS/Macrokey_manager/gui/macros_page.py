"""Macros page: sortable table of all macros with inline controls."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QHeaderView, QLabel,
                                QMessageBox, QPushButton, QTableWidget,
                                QTableWidgetItem, QVBoxLayout, QWidget)

from core.coordinate_manager import CoordinateManager
from core.keys import format_combo
from core.models import ACTION_LABELS, Macro
from gui.macro_editor import MacroEditorDialog
from gui.widgets import make_button, make_label, confirm, show_error

_COL = ["", "Name", "Key", "Position", "Action", ""]  # 0=enabled, 5=actions


class MacrosPage(QWidget):
    macros_changed = Signal()

    def __init__(self, coords: CoordinateManager, parent=None):
        super().__init__(parent)
        self._coords = coords
        self._macros: list[Macro] = []
        self._engine = None
        self._settings = None
        self._build()

    def set_engine(self, engine) -> None:
        self._engine = engine

    def set_settings(self, settings) -> None:
        self._settings = settings

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        hdr = QHBoxLayout()
        hdr.addWidget(make_label("Macros", "title"))
        hdr.addStretch()
        en_all = make_button("Enable All", variant="ghost")
        dis_all = make_button("Disable All", variant="ghost")
        en_all.clicked.connect(lambda: self._toggle_all(True))
        dis_all.clicked.connect(lambda: self._toggle_all(False))
        add_btn = make_button("⊕  New Macro", variant="primary")
        add_btn.clicked.connect(self._add_macro)
        for w in (en_all, dis_all, add_btn):
            hdr.addWidget(w)
        root.addLayout(hdr)
        root.addWidget(make_label("Assign keyboard shortcuts to mouse positions and clicks.", "muted"))

        # table
        self._table = QTableWidget(0, len(_COL))
        self._table.setHorizontalHeaderLabels(_COL)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setColumnWidth(0, 44)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setShowGrid(False)
        self._table.doubleClicked.connect(self._edit_selected)
        root.addWidget(self._table, 1)

        # bottom bar
        bot = QHBoxLayout()
        self._count_label = make_label("", "muted")
        bot.addWidget(self._count_label)
        bot.addStretch()
        bot.addWidget(make_label("Double-click a row to edit · Drag to reorder", "muted"))
        root.addLayout(bot)

    def load_macros(self, macros: list[Macro]) -> None:
        self._macros = list(macros)
        self._refresh_table()

    def _refresh_table(self) -> None:
        self._table.setRowCount(0)
        for m in self._macros:
            self._append_row(m)
        total = len(self._macros)
        active = sum(1 for m in self._macros if m.enabled)
        self._count_label.setText(f"{total} macro{'s' if total != 1 else ''}  ·  {active} active")

    def _append_row(self, m: Macro) -> None:
        r = self._table.rowCount()
        self._table.insertRow(r)
        self._table.setRowHeight(r, 44)

        # enabled checkbox
        chk = QCheckBox()
        chk.setChecked(m.enabled)
        chk.stateChanged.connect(lambda _, row=r: self._on_enabled_toggle(row))
        cell_w = QWidget()
        hl = QHBoxLayout(cell_w)
        hl.addWidget(chk)
        hl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.setContentsMargins(0, 0, 0, 0)
        self._table.setCellWidget(r, 0, cell_w)

        def _item(text, align=Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft):
            it = QTableWidgetItem(text)
            it.setTextAlignment(align)
            return it

        self._table.setItem(r, 1, _item(m.name))
        combo_text = format_combo(m.key)
        combo_item = _item(combo_text, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter)
        combo_item.setFont(self._table.font())
        self._table.setItem(r, 2, combo_item)
        self._table.setItem(r, 3, _item(f"({m.x}, {m.y})",
                                        Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter))
        self._table.setItem(r, 4, _item(ACTION_LABELS.get(m.action, m.action)))

        # action buttons
        btn_w = QWidget()
        bhl = QHBoxLayout(btn_w)
        bhl.setContentsMargins(4, 2, 4, 2)
        bhl.setSpacing(4)
        edit_btn = make_button("Edit", variant="ghost")
        edit_btn.setFixedHeight(30)
        edit_btn.clicked.connect(lambda _, row=r: self._edit_row(row))
        dup_btn = make_button("⊕", variant="ghost", tooltip="Duplicate")
        dup_btn.setFixedHeight(30)
        dup_btn.setFixedWidth(30)
        dup_btn.clicked.connect(lambda _, row=r: self._duplicate_row(row))
        del_btn = make_button("✕", variant="ghost", tooltip="Delete")
        del_btn.setFixedHeight(30)
        del_btn.setFixedWidth(30)
        del_btn.setStyleSheet("QPushButton{color:#e5575f;}")
        del_btn.clicked.connect(lambda _, row=r: self._delete_row(row))
        for b in (edit_btn, dup_btn, del_btn):
            bhl.addWidget(b)
        self._table.setCellWidget(r, 5, btn_w)

        if not m.enabled:
            for col in range(1, 5):
                item = self._table.item(r, col)
                if item:
                    item.setForeground(self._table.palette().color(
                        self._table.palette().ColorRole.PlaceholderText))

    def _macro_at(self, row: int) -> Optional[Macro]:
        if 0 <= row < len(self._macros):
            return self._macros[row]
        return None

    def _on_enabled_toggle(self, row: int) -> None:
        m = self._macro_at(row)
        if m is None:
            return
        cell_w = self._table.cellWidget(row, 0)
        chk = cell_w.findChild(QCheckBox) if cell_w else None
        if chk:
            m.enabled = chk.isChecked()
        self.macros_changed.emit()

    def _toggle_all(self, enabled: bool) -> None:
        for m in self._macros:
            m.enabled = enabled
        self._refresh_table()
        self.macros_changed.emit()

    def _open_editor(self, macro: Optional[Macro] = None) -> None:
        confirm_key = self._settings.picker_confirm_key if self._settings else "f8"
        dlg = MacroEditorDialog(self._coords, self._macros, macro=macro,
                                engine=self._engine, parent=self, confirm_key=confirm_key)
        dlg.saved.connect(self._on_saved)
        dlg.exec()

    def _add_macro(self) -> None:
        self._open_editor()

    def _edit_row(self, row: int) -> None:
        m = self._macro_at(row)
        if m:
            self._open_editor(m)

    def _edit_selected(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if rows:
            self._edit_row(rows[0].row())

    def _duplicate_row(self, row: int) -> None:
        m = self._macro_at(row)
        if m is None:
            return
        from copy import deepcopy
        from core.models import _new_id
        copy = deepcopy(m)
        copy.id = _new_id()
        copy.name = f"{m.name} copy"
        copy.enabled = False
        self._macros.append(copy)
        self._refresh_table()
        self.macros_changed.emit()

    def _delete_row(self, row: int) -> None:
        m = self._macro_at(row)
        if m is None:
            return
        if not confirm(self, f"Delete macro '{m.name}'?", yes="Delete"):
            return
        self._macros.pop(row)
        self._refresh_table()
        self.macros_changed.emit()

    def _on_saved(self, macro: Macro) -> None:
        for i, m in enumerate(self._macros):
            if m.id == macro.id:
                self._macros[i] = macro
                break
        else:
            self._macros.append(macro)
        self._refresh_table()
        self.macros_changed.emit()
