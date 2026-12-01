"""Launch-on-Windows-startup via the per-user Run registry key."""
from __future__ import annotations

import sys
from pathlib import Path

from . import APP_DIR_NAME

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def is_supported() -> bool:
    return sys.platform == "win32"


def build_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    interpreter = pythonw if pythonw.exists() else Path(sys.executable)
    main_py = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{interpreter}" "{main_py}" --background'


def is_enabled() -> bool:
    if not is_supported():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, APP_DIR_NAME)
            return value == build_command()
    except OSError:
        return False


def set_enabled(enabled: bool) -> None:
    if not is_supported():
        raise OSError("Launch on startup is only available on Windows.")
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_DIR_NAME, 0, winreg.REG_SZ, build_command())
        else:
            try:
                winreg.DeleteValue(key, APP_DIR_NAME)
            except FileNotFoundError:
                pass
