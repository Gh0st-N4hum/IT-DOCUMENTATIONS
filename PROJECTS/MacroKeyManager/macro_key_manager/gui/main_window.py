"""Main application window: sidebar + stacked pages + system tray."""
from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow,
                                QPushButton, QSizePolicy, QStackedWidget,
                                QSystemTrayIcon, QMenu, QVBoxLayout, QWidget)

from core import APP_NAME
from core.coordinate_manager import CoordinateManager
from core.macro_engine import EngineState, MacroEngine
from core.models import Settings
from core.profile_manager import ProfileManager
from gui.about_page import AboutPage
from gui.dashboard import Dashboard
from gui.icons import app_icon, nav_icon
from gui.macros_page import MacrosPage
from gui.profiles_page import ProfilesPage
from gui.settings_page import SettingsPage
from gui.styles import palette
from gui.widgets import make_button, make_label


class MainWindow(QMainWindow):
    def __init__(self, engine: MacroEngine, manager: ProfileManager,
                 coords: CoordinateManager, settings: Settings):
        super().__init__()
        self._engine = engine
        self._manager = manager
        self._coords = coords
        self._settings = settings
        self._current_profile_name = ""
        self._warnings: list[str] = []

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1100, 680)
        self.resize(1250, 760)
        self.setWindowIcon(app_icon())

        self._build()
        self._setup_tray()
        self._connect_engine()
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._tick)
        self._status_timer.start(500)

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        hl = QHBoxLayout(central)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        hl.addWidget(self._build_sidebar())
        hl.addWidget(self._build_stack(), 1)

    def _build_sidebar(self) -> QWidget:
        sb = QWidget()
        sb.setObjectName("Sidebar")
        sb.setFixedWidth(200)
        vl = QVBoxLayout(sb)
        vl.setContentsMargins(12, 20, 12, 20)
        vl.setSpacing(4)

        brand = QLabel(APP_NAME)
        brand.setObjectName("Brand")
        vl.addWidget(brand)
        vl.addSpacing(16)

        self._nav_btns: list[QPushButton] = []
        nav_items = [
            ("dashboard", "Dashboard"),
            ("macros", "Macros"),
            ("profiles", "Profiles"),
            ("settings", "Settings"),
            ("about", "About"),
        ]
        pal = palette(self._settings.theme)
        for i, (name, label) in enumerate(nav_items):
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setIcon(nav_icon(name, pal["muted"], pal["text"]))
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, idx=i: self._switch_page(idx))
            self._nav_btns.append(btn)
            vl.addWidget(btn)

        vl.addStretch()

        self._profile_label = make_label("", "muted")
        self._profile_label.setWordWrap(True)
        vl.addWidget(make_label("PROFILE", "caption"))
        vl.addWidget(self._profile_label)
        vl.addSpacing(8)

        pause_btn = make_button("⏸  Pause", variant="ghost")
        pause_btn.clicked.connect(self._engine.toggle_pause)
        stop_btn = make_button("■  Stop", variant="ghost")
        stop_btn.clicked.connect(lambda: self._engine.stop())
        vl.addWidget(pause_btn)
        vl.addWidget(stop_btn)
        return sb

    def _build_stack(self) -> QStackedWidget:
        self._stack = QStackedWidget()
        self._dash = Dashboard()
        self._dash.start_requested.connect(self._start_engine)
        self._dash.stop_requested.connect(lambda: self._engine.stop())
        self._dash.goto_macros.connect(lambda: self._switch_page(1))
        self._stack.addWidget(self._dash)

        self._macros_page = MacrosPage(self._coords)
        self._macros_page.set_engine(self._engine)
        self._macros_page.macros_changed.connect(self._on_macros_changed)
        self._stack.addWidget(self._macros_page)

        self._profiles_page = ProfilesPage(self._manager)
        self._profiles_page.profile_switched.connect(self._switch_profile)
        self._stack.addWidget(self._profiles_page)

        self._settings_page = SettingsPage()
        self._settings_page.set_engine(self._engine)
        self._settings_page.settings_changed.connect(self._on_settings_changed)
        self._stack.addWidget(self._settings_page)

        self._stack.addWidget(AboutPage())
        return self._stack

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray = None
            return
        self._tray = QSystemTrayIcon(app_icon(), self)
        menu = QMenu()
        show_act = QAction("Show", self)
        show_act.triggered.connect(self._restore)
        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self._quit)
        menu.addAction(show_act)
        menu.addSeparator()
        menu.addAction(quit_act)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _connect_engine(self) -> None:
        self._engine.add_listener(self._on_engine_event)

    def _on_engine_event(self, event) -> None:
        # Always routed to dashboard; called from the engine's thread
        from PySide6.QtCore import QMetaObject, Q_ARG
        QMetaObject.invokeMethod(self._dash, "on_engine_event",
                                 Qt.ConnectionType.QueuedConnection,
                                 Q_ARG("PyObject", event))

    # ---------------------------------------------------------------- pages
    def _switch_page(self, idx: int) -> None:
        self._stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._nav_btns):
            btn.setChecked(i == idx)

    # ---------------------------------------------------------------- load
    def load_profile(self, name: str) -> None:
        try:
            profile = self._manager.load_profile(name)
        except Exception as exc:
            from gui.widgets import show_error
            show_error(self, f"Could not load profile '{name}': {exc}")
            return
        self._current_profile_name = profile.name
        self._profile_label.setText(profile.name)
        self._macros_page.load_macros(profile.macros)
        self._engine.set_macros(profile.macros)
        self._profiles_page.refresh(profile.name)
        self._warnings = self._manager.drain_warnings()

    def load_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._settings_page.load_settings(settings)
        self._settings_page.set_engine(self._engine)
        self._engine.configure(
            emergency_key=settings.emergency_stop_key,
            pause_key=settings.pause_key,
            default_move_duration=settings.default_move_duration,
            default_click_delay=settings.default_click_delay,
        )

    # ---------------------------------------------------------------- slots
    def _start_engine(self) -> None:
        try:
            self._engine.start()
        except Exception as exc:
            from gui.widgets import show_error
            show_error(self, str(exc))

    def _switch_profile(self, name: str) -> None:
        self._save_current_profile()
        self.load_profile(name)

    def _save_current_profile(self) -> None:
        if not self._current_profile_name:
            return
        try:
            profile = self._manager.load_profile(self._current_profile_name)
        except Exception:
            return
        profile.macros = list(self._macros_page._macros)
        profile.screen_layout = self._coords.layout_signature()
        try:
            self._manager.save_profile(profile)
        except Exception as exc:
            from gui.widgets import show_error
            show_error(self, f"Could not save profile: {exc}")

    def _on_macros_changed(self) -> None:
        self._engine.set_macros(self._macros_page._macros)
        self._save_current_profile()

    def _on_settings_changed(self, settings: Settings) -> None:
        self.load_settings(settings)
        try:
            self._manager.save_settings(settings)
        except Exception as exc:
            from gui.widgets import show_error
            show_error(self, f"Could not save settings: {exc}")
        # Reapply theme
        QApplication.instance().setStyleSheet(
            __import__("gui.styles", fromlist=["stylesheet"]).stylesheet(settings.theme))

    def _tick(self) -> None:
        total = len(self._macros_page._macros)
        active = sum(1 for m in self._macros_page._macros if m.enabled)
        stats = {**self._engine.status(), "total": total, "active": active}
        self._dash.update_status(self._engine.state, stats, self._warnings)
        self._warnings.clear()
        # Update tray icon color
        if self._tray:
            color = {EngineState.RUNNING: "#3fb68b", EngineState.PAUSED: "#e0a43a"}.get(
                self._engine.state)
            self._tray.setIcon(app_icon(color))
            self._tray.setToolTip(f"{APP_NAME}  ·  {self._engine.state.value.capitalize()}")

    # ---------------------------------------------------------------- window
    def closeEvent(self, event: QCloseEvent) -> None:
        if self._settings.minimize_to_tray and self._tray and self._tray.isVisible():
            self.hide()
            event.ignore()
        else:
            self._quit()

    def _restore(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._restore()

    def _quit(self) -> None:
        self._save_current_profile()
        self._engine.shutdown()
        if self._tray:
            self._tray.hide()
        QApplication.instance().quit()
