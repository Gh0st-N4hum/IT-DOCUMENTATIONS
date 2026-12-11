"""Data model and validation for macros, profiles and settings."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field, fields
from enum import Enum
from typing import Any, Optional

from .keys import format_combo, normalize_combo

SCHEMA_VERSION = 1
COORD_MIN, COORD_MAX = -32768, 32767
MAX_DURATION = 10.0
THEMES = ("dark", "light")


class ValidationError(ValueError):
    """Raised with a user-presentable message."""


class MouseAction(str, Enum):
    LEFT_CLICK = "left_click"
    DOUBLE_CLICK = "double_click"
    RIGHT_CLICK = "right_click"
    MOVE_ONLY = "move_only"


ACTION_LABELS = {
    MouseAction.LEFT_CLICK.value: "Left click",
    MouseAction.DOUBLE_CLICK.value: "Double left click",
    MouseAction.RIGHT_CLICK.value: "Right click",
    MouseAction.MOVE_ONLY.value: "Move cursor only",
}


class MacroType(str, Enum):
    MOUSE = "mouse"        # move + click at coordinates
    TYPE_TEXT = "type_text"  # type a string of characters
    HOTKEY = "hotkey"      # send a key combination (e.g. ctrl+c)


MACRO_TYPE_LABELS = {
    MacroType.MOUSE.value: "Mouse click",
    MacroType.TYPE_TEXT.value: "Type text",
    MacroType.HOTKEY.value: "Send hotkey",
}


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _clean_text(value: Any, label: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{label} must be text.")
    text = " ".join(re.sub(r"[\x00-\x1f\x7f]", "", value).split())
    if not text:
        raise ValidationError(f"{label} cannot be empty.")
    if len(text) > max_len:
        raise ValidationError(f"{label} is too long (max {max_len} characters).")
    return text


def clean_profile_name(value: Any) -> str:
    return _clean_text(value, "Profile name", 50)


def _coord(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{label} must be a whole number.")
    if isinstance(value, float) and not value.is_integer():
        raise ValidationError(f"{label} must be a whole number.")
    value = int(value)
    if not COORD_MIN <= value <= COORD_MAX:
        raise ValidationError(f"{label} must be between {COORD_MIN} and {COORD_MAX}.")
    return value


def _duration(value: Any, label: str, optional: bool) -> Optional[float]:
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{label} must be a number of seconds.")
    value = float(value)
    if not 0.0 <= value <= MAX_DURATION:
        raise ValidationError(f"{label} must be between 0 and {MAX_DURATION:g} seconds.")
    return round(value, 3)


@dataclass
class Macro:
    name: str
    key: str
    x: int = 0
    y: int = 0
    action: str = MouseAction.LEFT_CLICK.value
    enabled: bool = True
    move_duration: Optional[float] = None  # None -> use the default from Settings
    click_delay: Optional[float] = None
    id: str = field(default_factory=_new_id)
    # New fields — optional, only relevant for their macro_type
    macro_type: str = MacroType.MOUSE.value
    text_payload: str = ""       # for type_text
    hotkey_payload: str = ""     # for hotkey (e.g. "ctrl+c")
    type_interval: float = 0.0   # seconds between keystrokes (0 = instant)

    @property
    def position(self) -> tuple[int, int]:
        return (self.x, self.y)

    def validated(self) -> "Macro":
        name = _clean_text(self.name, "Macro name", 60)
        try:
            key = normalize_combo(self.key)
        except ValueError as exc:
            raise ValidationError(f"Key: {exc}.") from None
        if not isinstance(self.enabled, bool):
            raise ValidationError("'enabled' must be true or false.")
        mtype = self.macro_type if self.macro_type in MACRO_TYPE_LABELS else MacroType.MOUSE.value
        if mtype == MacroType.MOUSE.value:
            if self.action not in ACTION_LABELS:
                raise ValidationError(f"Unknown mouse action {self.action!r}.")
            x, y = _coord(self.x, "X"), _coord(self.y, "Y")
        else:
            x, y = 0, 0
        if mtype == MacroType.TYPE_TEXT.value and not self.text_payload:
            raise ValidationError("Text payload cannot be empty for a type-text macro.")
        if mtype == MacroType.HOTKEY.value:
            hp = self.hotkey_payload.strip()
            if not hp:
                raise ValidationError("Hotkey payload cannot be empty.")
            try:
                normalize_combo(hp)
            except ValueError as exc:
                raise ValidationError(f"Hotkey: {exc}.") from None
        interval = float(self.type_interval) if self.type_interval else 0.0
        if interval < 0 or interval > 1.0:
            raise ValidationError("Type interval must be between 0 and 1 second.")
        return Macro(
            name=name, key=key, x=x, y=y,
            action=self.action, enabled=self.enabled,
            move_duration=_duration(self.move_duration, "Move duration", True),
            click_delay=_duration(self.click_delay, "Click delay", True),
            id=self.id or _new_id(),
            macro_type=mtype,
            text_payload=str(self.text_payload or ""),
            hotkey_payload=str(self.hotkey_payload or "").strip(),
            type_interval=interval,
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "key": self.key, "x": self.x, "y": self.y,
            "action": self.action, "enabled": self.enabled,
            "move_duration": self.move_duration, "click_delay": self.click_delay,
            "macro_type": self.macro_type, "text_payload": self.text_payload,
            "hotkey_payload": self.hotkey_payload, "type_interval": self.type_interval,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Macro":
        if not isinstance(data, dict):
            raise ValidationError("entry is not an object")
        return cls(
            name=data.get("name", ""), key=data.get("key", ""), x=data.get("x", 0), y=data.get("y", 0),
            action=data.get("action", MouseAction.LEFT_CLICK.value),
            enabled=data.get("enabled", True), move_duration=data.get("move_duration"),
            click_delay=data.get("click_delay"), id=str(data.get("id") or _new_id()),
            macro_type=data.get("macro_type", MacroType.MOUSE.value),
            text_payload=str(data.get("text_payload") or ""),
            hotkey_payload=str(data.get("hotkey_payload") or ""),
            type_interval=float(data.get("type_interval") or 0.0),
        ).validated()


def find_key_conflict(macros, key: str, exclude_id: Optional[str] = None) -> Optional[Macro]:
    for m in macros:
        if m.key == key and m.id != exclude_id:
            return m
    return None


def _clean_layout(value: Any) -> Optional[dict]:
    try:
        virtual = [int(v) for v in value["virtual"]]
        monitors = [[int(v) for v in m] for m in value["monitors"]]
        if len(virtual) == 4 and monitors and all(len(m) == 4 for m in monitors):
            return {"virtual": virtual, "monitors": monitors}
    except (TypeError, KeyError, ValueError):
        pass
    return None


@dataclass
class Profile:
    name: str
    macros: list[Macro] = field(default_factory=list)
    screen_layout: Optional[dict] = None  # display layout the coordinates were captured on

    def to_dict(self) -> dict:
        return {
            "format": "macro-key-manager-profile", "schema_version": SCHEMA_VERSION,
            "name": self.name, "screen_layout": self.screen_layout,
            "macros": [m.to_dict() for m in self.macros],
        }


def parse_profile(data: Any) -> tuple[Profile, list[str]]:
    """Validate profile JSON. Bad macros are skipped (with a warning), not fatal."""
    if not isinstance(data, dict):
        raise ValidationError("The file is not a profile (expected a JSON object).")
    name = clean_profile_name(data.get("name"))
    raw_macros = data.get("macros", [])
    if not isinstance(raw_macros, list):
        raise ValidationError("'macros' must be a list.")
    warnings: list[str] = []
    macros: list[Macro] = []
    key_owner: dict[str, str] = {}
    ids: set[str] = set()
    for i, raw in enumerate(raw_macros, 1):
        try:
            m = Macro.from_dict(raw)
        except ValidationError as exc:
            warnings.append(f"Skipped macro #{i} in profile '{name}': {exc}")
            continue
        if m.id in ids:
            m.id = _new_id()
        ids.add(m.id)
        if m.key in key_owner:
            if m.enabled:
                warnings.append(
                    f"'{m.name}' in '{name}' uses {format_combo(m.key)}, already used by "
                    f"'{key_owner[m.key]}'; it was disabled."
                )
            m.enabled = False
        else:
            key_owner[m.key] = m.name
        macros.append(m)
    return Profile(name, macros, _clean_layout(data.get("screen_layout"))), warnings


# ----------------------------------------------------------------- settings
def _p_bool(v: Any) -> bool:
    if not isinstance(v, bool):
        raise ValidationError("must be true or false")
    return v


def _p_combo(v: Any) -> str:
    try:
        return normalize_combo(v)
    except ValueError as exc:
        raise ValidationError(str(exc)) from None


def _p_seconds(v: Any) -> float:
    return _duration(v, "value", False)  # type: ignore[return-value]


def _p_theme(v: Any) -> str:
    if v not in THEMES:
        raise ValidationError(f"must be one of {THEMES}")
    return v


def _p_profile(v: Any) -> str:
    return clean_profile_name(v)


@dataclass
class Settings:
    start_automation_on_launch: bool = False
    minimize_to_tray: bool = True
    launch_on_startup: bool = False
    emergency_stop_key: str = "ctrl+alt+f12"
    pause_key: str = "ctrl+alt+f11"
    picker_confirm_key: str = "f8"
    default_move_duration: float = 0.0
    default_click_delay: float = 0.05
    theme: str = "dark"
    default_profile: str = "Default"

    def validate(self) -> None:
        for name, parser in _SETTING_PARSERS.items():
            try:
                setattr(self, name, parser(getattr(self, name)))
            except ValidationError as exc:
                raise ValidationError(f"{name.replace('_', ' ').capitalize()}: {exc}.") from None
        if self.emergency_stop_key == self.pause_key:
            raise ValidationError("The emergency stop and pause shortcuts must be different.")

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, data: Any) -> tuple["Settings", list[str]]:
        """Lenient loader: invalid values fall back to defaults with a warning."""
        result, warnings = cls(), []
        if not isinstance(data, dict):
            return result, ["Settings file was not an object; defaults were used."]
        for name, parser in _SETTING_PARSERS.items():
            if name not in data:
                continue
            try:
                setattr(result, name, parser(data[name]))
            except ValidationError as exc:
                warnings.append(f"Setting '{name}' was invalid ({exc}); default restored.")
        if result.emergency_stop_key == result.pause_key:
            result.pause_key = cls().pause_key
            result.emergency_stop_key = cls().emergency_stop_key
            warnings.append("Emergency stop and pause shortcuts collided; defaults restored.")
        return result, warnings


_SETTING_PARSERS = {
    "start_automation_on_launch": _p_bool, "minimize_to_tray": _p_bool,
    "launch_on_startup": _p_bool, "emergency_stop_key": _p_combo, "pause_key": _p_combo,
    "picker_confirm_key": _p_combo, "default_move_duration": _p_seconds,
    "default_click_delay": _p_seconds, "theme": _p_theme, "default_profile": _p_profile,
}
