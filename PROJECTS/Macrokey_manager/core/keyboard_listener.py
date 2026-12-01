"""Global keyboard listener built on pynput.

Responsibilities: turn raw press/release events into *combo* triggers, once per
physical key press. Key-state tracking (not timers) suppresses auto-repeat, so
holding F1 fires exactly once but tapping it twice quickly fires twice.
"""
from __future__ import annotations

import threading
import time
from typing import Callable, Optional

from .keys import MODIFIERS, build_combo, key_name
from .logging_setup import get_logger

log = get_logger("keyboard")


class ListenerError(RuntimeError):
    """The global keyboard hook could not be installed."""


def _default_factory(on_press, on_release):
    try:
        from pynput import keyboard
    except Exception as exc:  # ImportError, or no display on non-Windows systems
        raise ListenerError(f"pynput is not available: {exc}") from exc
    return keyboard.Listener(on_press=on_press, on_release=on_release)


class KeyboardListener:
    # Windows' slowest auto-repeat delay is 1 s. A "repeat" arriving later than
    # this after the previous event means a release was missed -> treat as new.
    STALE_REPEAT_SECONDS = 1.5

    def __init__(
        self,
        listener_factory: Callable = _default_factory,
        modifier_probe: Optional[Callable[[], set]] = None,
        on_modifier_change: Optional[Callable[[frozenset], None]] = None,
        clock: Callable[[], float] = time.monotonic,
        use_vk: Optional[bool] = None,
    ):
        self._factory = listener_factory
        self._probe = modifier_probe
        self._on_mods = on_modifier_change
        self._clock = clock
        self._use_vk = use_vk
        self._lock = threading.Lock()
        self._listener = None
        self._callback: Optional[Callable[[str], None]] = None
        self._mods: dict[str, set] = {m: set() for m in MODIFIERS}
        self._down: dict[str, float] = {}

    # ------------------------------------------------------------ lifecycle
    @property
    def is_running(self) -> bool:
        listener = self._listener
        if listener is None:
            return False
        alive = getattr(listener, "is_alive", None)
        return bool(alive()) if alive else True

    def start(self, on_combo: Callable[[str], None]) -> None:
        with self._lock:
            self._callback = on_combo
            if self.is_running:
                return
            self._mods = {m: set() for m in MODIFIERS}
            self._down.clear()
            try:
                listener = self._factory(self._on_press, self._on_release)
                listener.start()
            except ListenerError:
                raise
            except Exception as exc:
                raise ListenerError(f"Could not start the keyboard listener: {exc}") from exc
            self._listener = listener
        log.info("Keyboard listener started")

    def stop(self) -> None:
        with self._lock:
            listener, self._listener = self._listener, None
        if listener is None:
            return
        try:
            listener.stop()
        except Exception:
            log.exception("Error while stopping the keyboard listener")
        if listener is not threading.current_thread():  # never join ourselves
            join = getattr(listener, "join", None)
            if join:
                try:
                    join(timeout=1.0)
                except RuntimeError:
                    pass
        log.info("Keyboard listener stopped")

    # ------------------------------------------------------------- tracking
    @staticmethod
    def _raw_id(key) -> str:
        return getattr(key, "name", None) or repr(key)

    def _notify_mods(self) -> None:
        if self._on_mods:
            try:
                self._on_mods(frozenset(m for m in MODIFIERS if self._mods[m]))
            except Exception:
                log.exception("modifier callback failed")

    def _current_modifiers(self) -> set:
        tracked = {m for m in MODIFIERS if self._mods[m]}
        if self._probe is None:
            return tracked
        try:
            real = set(self._probe())
        except Exception:
            return tracked
        for m in MODIFIERS:  # heal modifiers whose release we never saw
            if m not in real:
                self._mods[m].clear()
        return real

    def _on_press(self, key) -> None:
        try:
            name = key_name(key, self._use_vk)
            if name is None:
                return
            if name in MODIFIERS:
                newly = not self._mods[name]
                self._mods[name].add(self._raw_id(key))
                if newly:
                    self._notify_mods()
                return
            now = self._clock()
            last = self._down.get(name)
            self._down[name] = now
            if last is not None and now - last < self.STALE_REPEAT_SECONDS:
                return  # auto-repeat while the key is held
            callback = self._callback
            if callback:
                callback(build_combo(self._current_modifiers(), name))
        except Exception:  # an exception escaping here would kill pynput's thread
            log.exception("Error handling key press")

    def _on_release(self, key) -> None:
        try:
            name = key_name(key, self._use_vk)
            if name is None:
                return
            if name in MODIFIERS:
                self._mods[name].discard(self._raw_id(key))
                if not self._mods[name]:
                    self._notify_mods()
            else:
                self._down.pop(name, None)
        except Exception:
            log.exception("Error handling key release")
