"""The macro engine: state machine, trigger dispatch and the worker thread.

Threading model
  * pynput thread  -> ``handle_combo`` (does almost nothing: a dict lookup and a
                      queue put, so the Windows low-level hook never times out)
  * worker thread  -> performs mouse actions one at a time, in order
  * watchdog       -> restarts the keyboard listener if its thread died
  * GUI thread     -> start/stop/pause/block and ``set_macros``; talks to the
                      engine only through thread-safe methods and event callbacks

Any pause, stop, emergency stop or "blocked" period bumps ``_generation``,
which instantly invalidates queued and in-flight macros.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Callable, Iterable, Optional

from .keys import format_combo
from .logging_setup import get_logger
from .models import ACTION_LABELS, Macro

log = get_logger("engine")


class EngineError(RuntimeError):
    pass


class EngineState(str, Enum):
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"


@dataclass(frozen=True)
class EngineEvent:
    kind: str  # "state" | "macro" | "info" | "error"
    message: str
    level: str = "info"  # debug | info | warning | error
    ts: float = field(default_factory=time.time)


class MacroEngine:
    QUEUE_SIZE = 8

    def __init__(
        self,
        mouse,
        keyboard,
        *,
        emergency_key: str = "ctrl+alt+f12",
        pause_key: str = "ctrl+alt+f11",
        default_move_duration: float = 0.1,
        default_click_delay: float = 0.05,
        watchdog_interval: float = 2.0,
        max_restarts: int = 5,
    ):
        self.mouse = mouse
        self.keyboard = keyboard
        self._emergency_key = emergency_key
        self._pause_key = pause_key
        self._default_move = default_move_duration
        self._default_delay = default_click_delay
        self._watchdog_interval = watchdog_interval
        self._max_restarts = max_restarts

        self._lock = threading.RLock()
        self._state = EngineState.STOPPED
        self._blocks: set[str] = set()
        self._lookup: dict[str, Macro] = {}
        self._generation = 0
        self._queue: queue.Queue = queue.Queue(maxsize=self.QUEUE_SIZE)
        self._listeners: list[Callable[[EngineEvent], None]] = []
        self._shutdown = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._watchdog: Optional[threading.Thread] = None
        self._restarts = 0

        self.executed = 0
        self.last_error = ""
        self.last_stop_reason = ""

    # ---------------------------------------------------------- configuration
    def configure(
        self,
        *,
        emergency_key: Optional[str] = None,
        pause_key: Optional[str] = None,
        default_move_duration: Optional[float] = None,
        default_click_delay: Optional[float] = None,
    ) -> None:
        if emergency_key is not None:
            self._emergency_key = emergency_key
        if pause_key is not None:
            self._pause_key = pause_key
        if default_move_duration is not None:
            self._default_move = default_move_duration
        if default_click_delay is not None:
            self._default_delay = default_click_delay

    def set_macros(self, macros: Iterable[Macro]) -> None:
        """Replace the active macro set. Copies are taken, so GUI edits can't race."""
        lookup: dict[str, Macro] = {}
        for m in macros:
            if m.enabled and m.key not in lookup:
                lookup[m.key] = replace(m)
        self._lookup = lookup  # atomic reference swap

    def add_listener(self, callback: Callable[[EngineEvent], None]) -> None:
        self._listeners.append(callback)

    def _emit(self, kind: str, message: str, level: str = "info") -> None:
        event = EngineEvent(kind, message, level)
        for cb in list(self._listeners):
            try:
                cb(event)
            except Exception:
                log.exception("engine listener failed")

    # ------------------------------------------------------------------ state
    @property
    def state(self) -> EngineState:
        return self._state

    @property
    def blocked(self) -> list[str]:
        return sorted(self._blocks)

    def status(self) -> dict:
        return {
            "state": self._state.value, "blocked": self.blocked,
            "listener_running": self.keyboard.is_running, "executed": self.executed,
            "last_error": self.last_error, "last_stop_reason": self.last_stop_reason,
        }

    def _drain(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                return
            self._queue.task_done()

    def _invalidate(self) -> None:
        self._generation += 1
        self._drain()

    def _ensure_threads(self) -> None:
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._run_worker, name="mkm-worker", daemon=True)
            self._worker.start()
        if self._watchdog is None or not self._watchdog.is_alive():
            self._watchdog = threading.Thread(target=self._run_watchdog, name="mkm-watchdog", daemon=True)
            self._watchdog.start()

    # ---------------------------------------------------------------- control
    def start(self) -> None:
        with self._lock:
            if self._state is not EngineState.STOPPED:
                return
            self._ensure_threads()
            self._invalidate()
            try:
                self.keyboard.start(self.handle_combo)
            except Exception as exc:
                self.last_error = f"Could not start keyboard listener: {exc}"
                log.error(self.last_error)
                raise EngineError(self.last_error) from exc
            self._state = EngineState.RUNNING
            self.last_stop_reason = ""
            self._restarts = 0
        self._emit("state", "Automation started")

    def stop(self, reason: str = "Automation stopped", level: str = "info") -> None:
        with self._lock:
            if self._state is EngineState.STOPPED:
                return
            self._state = EngineState.STOPPED
            self.last_stop_reason = reason
            self._invalidate()
        try:  # outside the lock: joining the listener thread while it waits on us would deadlock
            self.keyboard.stop()
        except Exception:
            log.exception("keyboard stop failed")
        self._emit("state", reason, level)

    def emergency_stop(self, source: str = "hotkey") -> None:
        self.stop(f"EMERGENCY STOP ({source})", "warning")

    def pause(self) -> bool:
        with self._lock:
            if self._state is not EngineState.RUNNING:
                return False
            self._state = EngineState.PAUSED
            self._invalidate()
        self._emit("state", "Paused", "warning")
        return True

    def resume(self) -> bool:
        with self._lock:
            if self._state is not EngineState.PAUSED:
                return False
            self._state = EngineState.RUNNING
        self._emit("state", "Resumed")
        return True

    def toggle_pause(self) -> None:
        state = self._state
        if state is EngineState.RUNNING:
            self.pause()
        elif state is EngineState.PAUSED:
            self.resume()

    def block(self, reason: str) -> None:
        """Suspend macro execution (coordinate picker, shortcut capture, editors)."""
        with self._lock:
            first = not self._blocks
            self._blocks.add(reason)
            self._invalidate()
        if first:
            self._emit("state", f"Suspended while {reason}", "debug")

    def unblock(self, reason: str) -> None:
        with self._lock:
            self._blocks.discard(reason)
            empty = not self._blocks
        if empty:
            self._emit("state", "Suspension ended", "debug")

    # ---------------------------------------------------------------- triggers
    def handle_combo(self, combo: str) -> None:
        """Called on the keyboard-hook thread for every new key press."""
        try:
            if combo == self._emergency_key:
                self.emergency_stop("hotkey")
                return
            if combo == self._pause_key:
                if not self._blocks:
                    self.toggle_pause()
                return
            if self._state is not EngineState.RUNNING or self._blocks:
                return
            macro = self._lookup.get(combo)
            if macro is None:
                return
            try:
                self._queue.put_nowait((self._generation, macro))
            except queue.Full:
                self._emit("error", "Too many pending macros; trigger ignored", "warning")
        except Exception:
            log.exception("Error handling combo %s", combo)

    # ------------------------------------------------------------------ worker
    def _run_worker(self) -> None:
        while not self._shutdown.is_set():
            try:
                generation, macro = self._queue.get(timeout=0.25)
            except queue.Empty:
                continue
            try:
                self._execute(generation, macro)
            except Exception:  # a macro must never take the worker down
                log.exception("Unhandled error running macro")
            finally:
                self._queue.task_done()

    def _execute(self, generation: int, macro: Macro) -> None:
        def should_abort() -> bool:
            return (
                generation != self._generation
                or self._state is not EngineState.RUNNING
                or bool(self._blocks)
            )

        if should_abort():
            return
        current = self._lookup.get(macro.key)
        if current is None or current.id != macro.id:  # disabled/edited after queuing
            return

        from core.models import MacroType
        mtype = getattr(macro, "macro_type", MacroType.MOUSE.value)

        try:
            if mtype == MacroType.TYPE_TEXT.value:
                done = self._execute_type_text(macro, should_abort)
            elif mtype == MacroType.HOTKEY.value:
                done = self._execute_hotkey(macro, should_abort)
            else:
                done = self._execute_mouse(macro, should_abort)
        except Exception as exc:
            self.last_error = f"{macro.name}: {exc}"
            log.warning("Macro failed: %s", self.last_error)
            self._emit("error", self.last_error, "error")
            return

        if done:
            self.executed += 1
            self._emit("macro", self._describe(macro))
        else:
            self._emit("info", f"{macro.name}: interrupted before completing", "warning")

    def _execute_mouse(self, macro: Macro, should_abort) -> bool:
        move = macro.move_duration if macro.move_duration is not None else self._default_move
        delay = macro.click_delay if macro.click_delay is not None else self._default_delay
        return self.mouse.perform(
            macro.x, macro.y, macro.action, move, delay, should_abort=should_abort
        )

    def _execute_type_text(self, macro: Macro, should_abort) -> bool:
        from core.keyboard_output import type_text
        return type_text(macro.text_payload, interval=macro.type_interval,
                         should_abort=should_abort)

    def _execute_hotkey(self, macro: Macro, should_abort) -> bool:
        from core.keyboard_output import send_hotkey
        return send_hotkey(macro.hotkey_payload, should_abort=should_abort)

    def _describe(self, macro: Macro) -> str:
        from core.models import MacroType
        mtype = getattr(macro, "macro_type", MacroType.MOUSE.value)
        combo = format_combo(macro.key)
        if mtype == MacroType.TYPE_TEXT.value:
            preview = macro.text_payload[:30].replace("\n", "↵")
            if len(macro.text_payload) > 30:
                preview += "…"
            return f"{macro.name}  ·  {combo} → type: {preview!r}"
        if mtype == MacroType.HOTKEY.value:
            return f"{macro.name}  ·  {combo} → hotkey: {format_combo(macro.hotkey_payload)}"
        return (f"{macro.name}  ·  {combo} → {ACTION_LABELS[macro.action]} "
                f"at ({macro.x}, {macro.y})")

    # ---------------------------------------------------------------- watchdog
    def _run_watchdog(self) -> None:
        while not self._shutdown.wait(self._watchdog_interval):
            try:
                self._check_listener()
            except Exception:
                log.exception("watchdog error")

    def _check_listener(self) -> None:
        with self._lock:
            if self._state is EngineState.STOPPED or self.keyboard.is_running:
                return
            try:
                self.keyboard.start(self.handle_combo)
                self._restarts = 0
                restarted = True
            except Exception as exc:
                self._restarts += 1
                restarted = False
                failure = str(exc)
        if restarted:
            self._emit("info", "Keyboard listener restarted after an interruption", "warning")
        elif self._restarts >= self._max_restarts:
            self.stop("Stopped: the keyboard listener could not be restarted", "error")
        else:
            self._emit("error", f"Keyboard listener restart failed: {failure}", "warning")

    # ---------------------------------------------------------------- shutdown
    def wait_idle(self, timeout: float = 2.0) -> bool:
        """Block until queued macros finished (used by tests)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._queue.unfinished_tasks == 0:
                return True
            time.sleep(0.002)
        return False

    def shutdown(self) -> None:
        self.stop("Application closing")
        self._shutdown.set()
        for t in (self._worker, self._watchdog):
            if t is not None and t.is_alive() and t is not threading.current_thread():
                t.join(timeout=1.5)
