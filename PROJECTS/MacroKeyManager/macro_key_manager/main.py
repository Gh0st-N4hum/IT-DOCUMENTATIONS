"""Entry point.

Usage:
  python main.py              # normal launch
  python main.py --debug      # verbose logging
  python main.py --background # start minimised (startup-shortcut mode)
  python main.py --data-dir PATH  # override config directory
"""
from __future__ import annotations

import argparse
import sys


def main() -> int:
    # DPI awareness MUST be set before Qt allocates any resource.
    from core.dpi import enable_dpi_awareness
    dpi_result = enable_dpi_awareness()

    parser = argparse.ArgumentParser(prog="macro_key_manager")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--background", action="store_true",
                        help="Start minimised (used by the Windows startup shortcut)")
    parser.add_argument("--data-dir", metavar="PATH", dest="data_dir", default=None)
    args = parser.parse_args()

    from core.paths import data_dir
    data = data_dir(args.data_dir)
    logs = data / "logs"

    from core.logging_setup import get_logger, setup_logging
    setup_logging(logs, debug=args.debug)
    log = get_logger("main")
    log.info("Starting Macro Key Manager  (DPI: %s)", dpi_result)

    # --- PySide6 application ---
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("Macro Key Manager")
    app.setOrganizationName("MacroKeyManager")
    app.setQuitOnLastWindowClosed(False)  # tray keeps app alive

    # --- managers ---
    from core.profile_manager import ProfileManager
    manager = ProfileManager(data)
    warnings = manager.drain_warnings()
    settings = manager.load_settings()
    warnings += manager.drain_warnings()

    # --- coordinate manager ---
    from core.coordinate_manager import CoordinateManager
    coords = CoordinateManager()

    # --- engine ---
    from core.winkeys import make_modifier_probe
    from core.keyboard_listener import KeyboardListener
    from core.mouse_controller import MouseController
    from core.macro_engine import MacroEngine

    probe = make_modifier_probe()
    listener = KeyboardListener(modifier_probe=probe)
    mouse = MouseController(coords=coords)
    engine = MacroEngine(
        mouse, listener,
        emergency_key=settings.emergency_stop_key,
        pause_key=settings.pause_key,
        default_move_duration=settings.default_move_duration,
        default_click_delay=settings.default_click_delay,
    )

    # --- style ---
    from gui.styles import stylesheet
    app.setStyleSheet(stylesheet(settings.theme))

    # --- window ---
    from gui.main_window import MainWindow
    win = MainWindow(engine, manager, coords, settings)

    preferred = settings.default_profile
    profile = manager.load_initial(preferred)
    warnings += manager.drain_warnings()

    win.load_settings(settings)
    win.load_profile(profile.name)

    if warnings:
        win._warnings = warnings

    if args.background:
        win.hide()
    else:
        win.show()
        win._switch_page(0)

    if settings.start_automation_on_launch:
        try:
            engine.start()
        except Exception as exc:
            log.error("Could not auto-start engine: %s", exc)

    code = app.exec()
    log.info("Application exiting with code %s", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
