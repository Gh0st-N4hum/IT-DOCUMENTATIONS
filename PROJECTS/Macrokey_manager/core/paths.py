"""Where the application keeps its files."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_DIR_NAME


def app_root() -> Path:
    """Folder that holds main.py (or the frozen executable)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir(override: str | os.PathLike | None = None) -> Path:
    """Resolve (and create) the data folder.

    Order: explicit override, MKM_DATA_DIR, portable mode (a file named
    ``portable.flag`` next to the app -> ``<app>/data``), then the per-user
    application-data folder, which survives application updates.
    """
    if override:
        path = Path(override)
    elif os.environ.get("MKM_DATA_DIR"):
        path = Path(os.environ["MKM_DATA_DIR"])
    elif (app_root() / "portable.flag").exists():
        path = app_root() / "data"
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        path = Path(base) / APP_DIR_NAME
    else:
        path = Path.home() / ".macro_key_manager"
    path.mkdir(parents=True, exist_ok=True)
    return path
