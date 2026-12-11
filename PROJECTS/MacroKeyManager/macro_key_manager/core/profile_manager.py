"""JSON persistence for profiles and settings.

Safety properties
  * Writes are atomic (temp file + os.replace) and keep a ``.bak`` of the
    previous good version.
  * A corrupted file is quarantined (renamed ``*.corrupt-<time>``), the
    backup is tried next, and finally an empty profile / default settings are
    used. The application always starts.
  * Individually invalid macros are skipped with a warning instead of
    discarding the whole profile.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

from .logging_setup import get_logger
from .models import (
    Macro, Profile, Settings, ValidationError, clean_profile_name, parse_profile,
)

log = get_logger("profiles")
MAX_IMPORT_BYTES = 2_000_000
DEFAULT_PROFILE_NAME = "Default"


class ProfileError(Exception):
    """Raised with a user-presentable message."""


def _slug(name: str) -> str:
    # "profile_" prefix keeps names like CON/NUL from becoming reserved Windows filenames
    return "profile_" + (re.sub(r"[^\w\-]+", "_", name, flags=re.UNICODE).strip("_")[:40] or "x")


def _atomic_write(path: Path, text: str, keep_backup: bool) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    if keep_backup and path.exists():
        shutil.copy2(path, path.with_name(path.name + ".bak"))
    os.replace(tmp, path)


class ProfileManager:
    def __init__(self, base_dir):
        self.base = Path(base_dir)
        self.profiles_dir = self.base / "profiles"
        self.settings_path = self.base / "settings.json"
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self._warnings: list[str] = []
        self._index: dict[str, tuple[Path, str]] = {}  # lower name -> (path, display name)
        self.refresh()

    # ----------------------------------------------------------------- helpers
    def drain_warnings(self) -> list[str]:
        out, self._warnings = self._warnings, []
        return out

    def _warn(self, message: str) -> None:
        log.warning(message)
        self._warnings.append(message)

    def _quarantine(self, path: Path) -> None:
        target = path.with_name(f"{path.name}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}")
        try:
            os.replace(path, target)
            self._warn(f"'{path.name}' was damaged and has been set aside as '{target.name}'.")
        except OSError:
            self._warn(f"'{path.name}' is damaged and could not be moved aside.")

    def _load_json(self, path: Path):
        return json.loads(path.read_text(encoding="utf-8"))

    # ---------------------------------------------------------------- profiles
    def _read_profile(self, path: Path) -> Optional[Profile]:
        backup = path.with_name(path.name + ".bak")
        try:
            profile, warns = parse_profile(self._load_json(path))
            for w in warns:
                self._warn(w)
            return profile
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:  # JSONDecodeError / UnicodeDecodeError / ValidationError
            log.error("Cannot read %s: %s", path, exc)
        self._quarantine(path)
        try:
            profile, warns = parse_profile(self._load_json(backup))
        except (OSError, ValueError):
            return None
        for w in warns:
            self._warn(w)
        shutil.copy2(backup, path)
        self._warn(f"Profile '{profile.name}' was restored from its backup.")
        return profile

    def refresh(self) -> None:
        index: dict[str, tuple[Path, str]] = {}
        for path in sorted(self.profiles_dir.glob("*.json")):
            profile = self._read_profile(path)
            if profile is None:
                continue
            key = profile.name.lower()
            if key in index:  # two files claim one name: keep the first, never overwrite either
                self._warn(f"Duplicate profile name '{profile.name}' in {path.name} ignored.")
                continue
            index[key] = (path, profile.name)
        self._index = index

    def list_profiles(self) -> list[str]:
        return sorted((n for _, n in self._index.values()), key=str.lower)

    def has_profile(self, name: str) -> bool:
        return name.lower() in self._index

    def load_profile(self, name: str) -> Profile:
        entry = self._index.get(name.lower())
        profile = self._read_profile(entry[0]) if entry else None
        if profile is None:
            raise ProfileError(f"Profile '{name}' could not be loaded.")
        return profile

    def load_initial(self, preferred: str = DEFAULT_PROFILE_NAME) -> Profile:
        names = self.list_profiles()
        ordered = ([preferred] if self.has_profile(preferred) else []) + [n for n in names if n.lower() != preferred.lower()]
        for name in ordered:
            try:
                return self.load_profile(name)
            except ProfileError:
                continue
        return self.create_profile(self._unique_name(DEFAULT_PROFILE_NAME))

    def _unique_name(self, base: str) -> str:
        if not self.has_profile(base):
            return base
        n = 2
        while self.has_profile(f"{base} ({n})"):
            n += 1
        return f"{base} ({n})"

    def _new_path(self, name: str) -> Path:
        path = self.profiles_dir / f"{_slug(name)}.json"
        n = 2
        while path.exists():
            path = self.profiles_dir / f"{_slug(name)}-{n}.json"
            n += 1
        return path

    def save_profile(self, profile: Profile) -> None:
        entry = self._index.get(profile.name.lower())
        path = entry[0] if entry else self._new_path(profile.name)
        try:
            _atomic_write(path, json.dumps(profile.to_dict(), indent=2, ensure_ascii=False), True)
        except OSError as exc:
            raise ProfileError(f"Could not save profile '{profile.name}': {exc}") from exc
        self._index[profile.name.lower()] = (path, profile.name)

    def create_profile(self, name: str, macros: Optional[list[Macro]] = None) -> Profile:
        try:
            name = clean_profile_name(name)
        except ValidationError as exc:
            raise ProfileError(str(exc)) from None
        if self.has_profile(name):
            raise ProfileError(f"A profile named '{name}' already exists.")
        profile = Profile(name, list(macros or []))
        self.save_profile(profile)
        return profile

    def rename_profile(self, old: str, new: str) -> None:
        try:
            new = clean_profile_name(new)
        except ValidationError as exc:
            raise ProfileError(str(exc)) from None
        if new.lower() != old.lower() and self.has_profile(new):
            raise ProfileError(f"A profile named '{new}' already exists.")
        profile = self.load_profile(old)
        path = self._index[old.lower()][0]
        profile.name = new
        self._index.pop(old.lower())
        self._index[new.lower()] = (path, new)
        self.save_profile(profile)

    def delete_profile(self, name: str) -> None:
        if len(self._index) <= 1:
            raise ProfileError("At least one profile must exist.")
        entry = self._index.get(name.lower())
        if not entry:
            raise ProfileError(f"Profile '{name}' does not exist.")
        for p in (entry[0], entry[0].with_name(entry[0].name + ".bak")):
            try:
                p.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                raise ProfileError(f"Could not delete '{name}': {exc}") from exc
        del self._index[name.lower()]

    def duplicate_profile(self, name: str, new_name: Optional[str] = None) -> Profile:
        source = self.load_profile(name)
        new_name = self._unique_name(new_name or f"{source.name} copy")
        copy = Profile(new_name, [Macro(**{**m.to_dict(), "id": uuid.uuid4().hex[:12]}) for m in source.macros],
                       source.screen_layout)
        self.save_profile(copy)
        return copy

    # ---------------------------------------------------------- import / export
    def export_profile(self, name: str, dest) -> None:
        profile = self.load_profile(name)
        try:
            Path(dest).write_text(json.dumps(profile.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            raise ProfileError(f"Could not write the export file: {exc}") from exc

    def import_profile(self, src) -> tuple[Profile, list[str]]:
        src = Path(src)
        try:
            if src.stat().st_size > MAX_IMPORT_BYTES:
                raise ProfileError("That file is too large to be a macro profile.")
            data = json.loads(src.read_text(encoding="utf-8"))
        except ProfileError:
            raise
        except (OSError, ValueError) as exc:
            raise ProfileError(f"Could not read '{src.name}': {exc}") from exc
        try:
            profile, warnings = parse_profile(data)
        except ValidationError as exc:
            raise ProfileError(str(exc)) from None
        if self.has_profile(profile.name):
            profile.name = self._unique_name(f"{profile.name} (imported)")
        for m in profile.macros:  # fresh ids: never collide with an existing profile's
            m.id = uuid.uuid4().hex[:12]
        self.save_profile(profile)
        return profile, warnings

    # ---------------------------------------------------------------- settings
    def load_settings(self) -> Settings:
        path = self.settings_path
        backup = path.with_name(path.name + ".bak")
        try:
            settings, warns = Settings.from_dict(self._load_json(path))
            for w in warns:
                self._warn(w)
            return settings
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError) as exc:
            log.error("Cannot read settings: %s", exc)
        self._quarantine(path)
        try:
            settings, warns = Settings.from_dict(self._load_json(backup))
            self._warn("Settings were restored from their backup.")
            return settings
        except (OSError, ValueError):
            self._warn("Settings could not be recovered; defaults are in use.")
            return Settings()

    def save_settings(self, settings: Settings) -> None:
        try:
            _atomic_write(self.settings_path, json.dumps(settings.to_dict(), indent=2), True)
        except OSError as exc:
            raise ProfileError(f"Could not save settings: {exc}") from exc
