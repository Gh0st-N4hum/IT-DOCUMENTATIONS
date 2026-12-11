"""Theme palettes and the application stylesheet."""
from __future__ import annotations

from string import Template

PALETTES = {
    "dark": dict(
        bg="#0e1014", surface="#14171d", raised="#1b1f27", border="#262b35", hover="#1f242d",
        text="#e7eaf0", muted="#8a93a3", accent="#4c8dff", accent_text="#ffffff",
        success="#3fb68b", warning="#e0a43a", danger="#e5575f", select="#1f2a3f",
    ),
    "light": dict(
        bg="#f4f5f8", surface="#ffffff", raised="#eef0f4", border="#d9dce3", hover="#e8ebf1",
        text="#1a1d24", muted="#667085", accent="#2f6fe4", accent_text="#ffffff",
        success="#1f9d70", warning="#b7791f", danger="#d13b44", select="#dbe7ff",
    ),
}
MONO = '"Cascadia Mono", "Consolas", "Courier New", monospace'


def palette(theme: str) -> dict:
    return PALETTES.get(theme, PALETTES["dark"])


_QSS = Template(r"""
* { font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", sans-serif; font-size: 13px; }
QWidget { background: $bg; color: $text; }
QLabel { background: transparent; }
QLabel[role="title"] { font-size: 22px; font-weight: 600; }
QLabel[role="section"] { font-size: 14px; font-weight: 600; }
QLabel[role="muted"] { color: $muted; }
QLabel[role="caption"] { color: $muted; font-size: 11px; font-weight: 600; letter-spacing: 1px; }
QLabel[role="stat"] { font-size: 26px; font-weight: 600; }
QLabel[role="mono"] { font-family: $mono; font-size: 22px; }
QLabel[role="key"] { font-family: $mono; font-size: 18px; font-weight: 600; padding: 8px 14px;
    background: $surface; border: 1px solid $border; border-radius: 8px; }
QLabel[role="error"] { color: $danger; }
QToolTip { background: $raised; color: $text; border: 1px solid $border; padding: 4px 6px; }

#Sidebar { background: $surface; border-right: 1px solid $border; }
#Brand { font-size: 15px; font-weight: 700; }
QPushButton#NavButton { text-align: left; padding: 10px 12px; border: none; border-radius: 8px;
    background: transparent; color: $muted; }
QPushButton#NavButton:hover { background: $hover; color: $text; }
QPushButton#NavButton:checked { background: $raised; color: $text; font-weight: 600; }
QLabel#StatusChip { padding: 7px 10px; border: 1px solid $border; border-radius: 14px; background: $bg; }

QFrame#Card { background: $surface; border: 1px solid $border; border-radius: 10px; }
QFrame#Card QLabel { background: transparent; }
QFrame#Banner { background: $raised; border: 1px solid $warning; border-radius: 10px; }

QPushButton { background: $raised; border: 1px solid $border; border-radius: 7px; padding: 7px 14px; }
QPushButton:hover { border-color: $muted; }
QPushButton:pressed { background: $hover; }
QPushButton:disabled { color: $muted; background: $surface; border-color: $border; }
QPushButton[variant="primary"] { background: $accent; border-color: $accent; color: $accent_text; font-weight: 600; }
QPushButton[variant="primary"]:hover { border-color: $text; }
QPushButton[variant="primary"]:disabled { background: $raised; color: $muted; border-color: $border; }
QPushButton[variant="danger"] { background: transparent; border-color: $danger; color: $danger; font-weight: 600; }
QPushButton[variant="danger"]:hover { background: $danger; color: #ffffff; }
QPushButton[variant="ghost"] { background: transparent; border-color: transparent; color: $muted; }
QPushButton[variant="ghost"]:hover { color: $text; background: $hover; }
QPushButton[variant="segment"] { border-radius: 0; padding: 6px 16px; }
QPushButton[variant="segment"]:checked { background: $accent; border-color: $accent; color: $accent_text; }

QPushButton#KeyCap { padding: 0; border-radius: 6px; font-size: 12px; min-height: 34px; background: $raised; }
QPushButton#KeyCap:hover { border-color: $accent; }
QPushButton#KeyCap[state="enabled"] { background: $accent; border-color: $accent; color: $accent_text; font-weight: 600; }
QPushButton#KeyCap[state="disabled"] { border: 1px dashed $muted; color: $muted; }
QPushButton#KeyCap[state="blocked"] { background: $surface; color: $danger; border-color: $danger; }
QPushButton#KeyCap[state="selected"] { border: 2px solid $success; font-weight: 700; }
QPushButton#ModCap { padding: 6px 16px; border-radius: 6px; font-weight: 600; }
QPushButton#ModCap:checked { background: $success; border-color: $success; color: #ffffff; }

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {
    background: $surface; border: 1px solid $border; border-radius: 6px; padding: 6px 8px;
    selection-background-color: $accent; selection-color: $accent_text; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border-color: $accent; }
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled { color: $muted; }
QComboBox QAbstractItemView { background: $raised; border: 1px solid $border; selection-background-color: $select; }

QCheckBox { spacing: 8px; background: transparent; }
QCheckBox::indicator, QTableView::indicator { width: 16px; height: 16px; border: 1px solid $muted;
    border-radius: 4px; background: $surface; }
QCheckBox::indicator:checked, QTableView::indicator:checked { background: $accent; border-color: $accent; }
QCheckBox::indicator:disabled { border-color: $border; }

QTableWidget, QListWidget { background: $surface; border: 1px solid $border; border-radius: 8px;
    outline: 0; alternate-background-color: $surface; selection-background-color: $select; }
QTableWidget::item, QListWidget::item { padding: 6px 8px; border: none; }
QTableWidget::item:selected, QListWidget::item:selected { background: $select; color: $text; }
QHeaderView { background: $surface; }
QHeaderView::section { background: $surface; color: $muted; border: none; border-bottom: 1px solid $border;
    padding: 8px; font-weight: 600; }
QTableCornerButton::section { background: $surface; border: none; }

QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $border; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $muted; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $border; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QMenu { background: $raised; border: 1px solid $border; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 4px; }
QMenu::item:selected { background: $select; }
QDialog, QMessageBox { background: $bg; }
""")


def stylesheet(theme: str) -> str:
    from string import Template as _T  # noqa: F401 (kept local for clarity)

    return _QSS.substitute(mono=MONO, **palette(theme))


def apply_theme(app, theme: str) -> None:
    app.setStyle("Fusion")
    app.setStyleSheet(stylesheet(theme))
