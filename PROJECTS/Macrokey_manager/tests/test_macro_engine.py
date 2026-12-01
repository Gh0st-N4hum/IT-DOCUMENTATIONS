import threading
import time

import pytest

from conftest import FakeBackend, FakeKeyboard, FakePynputListener, FakeTime, key
from core.coordinate_manager import CoordinateManager, Monitor
from core.keyboard_listener import KeyboardListener
from core.macro_engine import EngineError, EngineState, MacroEngine
from core.models import Macro
from core.mouse_controller import MouseController


def build(macros, coords=None, backend=None):
    ft = FakeTime()
    backend = backend or FakeBackend()
    mouse = MouseController(backend, coords, sleep=ft.sleep, clock=ft.clock)
    kb = FakeKeyboard()
    engine = MacroEngine(mouse, kb, default_move_duration=0, default_click_delay=0, watchdog_interval=0.05)
    engine.set_macros(macros)
    events = []
    engine.add_listener(events.append)
    return engine, kb, backend, events


F_KEYS = [
    Macro("One", "f1", 500, 300), Macro("Two", "f2", 850, 600),
    Macro("Three", "f3", 1200, 450), Macro("Four", "f4", 700, 900),
]


@pytest.fixture
def running():
    engine, kb, backend, events = build(F_KEYS)
    engine.start()
    yield engine, kb, backend, events
    engine.shutdown()


def test_pressing_assigned_key_clicks_at_its_coordinates(running):
    engine, kb, backend, _ = running
    kb.press("f1")
    assert engine.wait_idle()
    assert backend.clicks == [("click", "left", 1, (500, 300))]


def test_multiple_macros_work_independently_and_in_order(running):
    engine, kb, backend, _ = running
    for k in ("f3", "f1", "f4", "f2"):
        kb.press(k)
    assert engine.wait_idle()
    assert [c[3] for c in backend.clicks] == [(1200, 450), (500, 300), (700, 900), (850, 600)]


def test_unassigned_key_does_nothing(running):
    engine, kb, backend, _ = running
    kb.press("f9")
    engine.wait_idle()
    assert backend.clicks == []


def test_disabled_macro_does_not_execute():
    macros = [Macro("Off", "f1", 1, 1, enabled=False), Macro("On", "f2", 2, 2)]
    engine, kb, backend, _ = build(macros)
    engine.start()
    kb.press("f1")
    kb.press("f2")
    engine.wait_idle()
    engine.shutdown()
    assert [c[3] for c in backend.clicks] == [(2, 2)]


def test_macro_disabled_after_queueing_is_skipped():
    engine, kb, backend, _ = build(F_KEYS)
    engine.start()
    # Hold the worker busy so the second trigger waits in the queue.
    gate = threading.Event()
    original = engine.mouse.perform

    def slow(*a, **k):
        gate.wait(1)
        return original(*a, **k)

    engine.mouse.perform = slow
    kb.press("f1")
    kb.press("f2")
    engine.set_macros([m for m in F_KEYS if m.key != "f2"])  # f2 disabled while queued
    gate.set()
    engine.wait_idle()
    engine.shutdown()
    assert [c[3] for c in backend.clicks] == [(500, 300)]


def test_stopped_engine_ignores_keys():
    engine, kb, backend, _ = build(F_KEYS)
    engine.start()
    engine.stop()
    engine.handle_combo("f1")
    engine.wait_idle()
    assert backend.clicks == []
    assert not kb.running
    engine.shutdown()


def test_holding_key_end_to_end_clicks_once():
    """Real KeyboardListener + real engine, simulated raw key events."""
    ft = FakeTime()
    backend = FakeBackend()
    mouse = MouseController(backend, None, sleep=ft.sleep, clock=ft.clock)
    made = []
    t = [0.0]
    kl = KeyboardListener(lambda p, r: made.append(FakePynputListener(p, r)) or made[-1],
                          clock=lambda: t[0], use_vk=False)
    engine = MacroEngine(mouse, kl, default_move_duration=0, default_click_delay=0)
    engine.set_macros(F_KEYS)
    engine.start()
    fake = made[0]
    fake.on_press(key(name="f1"))
    for _ in range(40):
        t[0] += 0.03
        fake.on_press(key(name="f1"))
    fake.on_release(key(name="f1"))
    engine.wait_idle()
    assert len(backend.clicks) == 1
    fake.on_press(key(name="f1"))  # a genuinely new press fires again
    engine.wait_idle()
    assert len(backend.clicks) == 2
    engine.shutdown()


def test_emergency_stop_hotkey_stops_immediately_and_clears_queue():
    engine, kb, backend, events = build(F_KEYS)
    engine.start()
    gate = threading.Event()
    original = engine.mouse.perform
    engine.mouse.perform = lambda *a, **k: (gate.wait(1), original(*a, **k))[1]
    kb.press("f1")
    kb.press("f2")
    kb.press("f3")
    kb.press("ctrl+alt+f12")
    assert engine.state is EngineState.STOPPED
    assert not kb.running
    gate.set()
    engine.wait_idle()
    assert backend.clicks == []  # in-flight macro aborted, queued ones dropped
    assert any("EMERGENCY" in e.message for e in events)
    engine.shutdown()


def test_emergency_stop_aborts_move_in_progress():
    engine, kb, backend, _ = build([Macro("Slow", "f1", 900, 900, move_duration=2.0)])
    engine.start()
    real_sleep = engine.mouse._sleep
    ticks = []

    def sleep(s):  # emergency stop lands mid-move
        real_sleep(s)
        ticks.append(1)
        if len(ticks) == 5:
            engine.emergency_stop("test")

    engine.mouse._sleep = sleep
    kb.press("f1")
    engine.wait_idle()
    assert backend.clicks == []
    engine.shutdown()


def test_pause_and_resume_via_hotkey():
    engine, kb, backend, _ = build(F_KEYS)
    engine.start()
    kb.press("ctrl+alt+f11")
    assert engine.state is EngineState.PAUSED
    kb.press("f1")
    engine.wait_idle()
    assert backend.clicks == []
    kb.press("ctrl+alt+f11")
    assert engine.state is EngineState.RUNNING
    kb.press("f1")
    engine.wait_idle()
    assert len(backend.clicks) == 1
    engine.shutdown()


def test_block_suspends_macros_for_picker_and_shortcut_capture():
    engine, kb, backend, _ = build(F_KEYS)
    engine.start()
    engine.block("picking a screen position")
    kb.press("f1")
    engine.wait_idle()
    assert backend.clicks == []
    engine.unblock("picking a screen position")
    kb.press("f1")
    engine.wait_idle()
    assert len(backend.clicks) == 1
    engine.shutdown()


def test_emergency_hotkey_works_even_while_blocked():
    engine, kb, _, _ = build(F_KEYS)
    engine.start()
    engine.block("editing")
    kb.press("ctrl+alt+f12")
    assert engine.state is EngineState.STOPPED
    engine.shutdown()


def test_failing_macro_does_not_crash_engine_and_next_macro_runs():
    _coords = CoordinateManager(lambda: [Monitor(0, 0, 0, 1920, 1080, True)], lambda: (0, 0))
    engine, kb, backend, events = build([Macro("Bad", "f1", 5000, 5000), Macro("Good", "f2", 10, 10)],
                                        coords=_coords)
    engine.start()
    kb.press("f1")
    kb.press("f2")
    engine.wait_idle()
    assert [c[3] for c in backend.clicks] == [(10, 10)]
    assert any(e.kind == "error" and "Bad" in e.message for e in events)
    assert engine.state is EngineState.RUNNING
    engine.shutdown()


def test_unexpected_exception_in_backend_is_contained():
    engine, kb, backend, events = build(F_KEYS)
    engine.start()
    backend.click = lambda *a: (_ for _ in ()).throw(OSError("boom"))
    kb.press("f1")
    engine.wait_idle()
    assert engine.state is EngineState.RUNNING
    assert engine.last_error
    engine.shutdown()


def test_start_failure_raises_engine_error():
    engine, kb, _, _ = build(F_KEYS)
    kb.fail_start = True
    with pytest.raises(EngineError):
        engine.start()
    assert engine.state is EngineState.STOPPED
    engine.shutdown()


def test_watchdog_restarts_dead_listener():
    engine, kb, _, events = build(F_KEYS)
    engine.start()
    kb.running = False  # thread died
    deadline = time.time() + 2
    while kb.starts < 2 and time.time() < deadline:
        time.sleep(0.01)
    assert kb.starts == 2 and kb.running
    engine.shutdown()


def test_watchdog_gives_up_and_stops_after_repeated_failures():
    engine, kb, _, _ = build(F_KEYS)
    engine._max_restarts = 3
    engine.start()
    kb.running, kb.fail_start = False, True
    deadline = time.time() + 3
    while engine.state is not EngineState.STOPPED and time.time() < deadline:
        time.sleep(0.01)
    assert engine.state is EngineState.STOPPED
    engine.shutdown()


def test_per_macro_and_default_durations_are_applied():
    engine, kb, backend, _ = build([Macro("M", "f1", 100, 100, move_duration=0.4, click_delay=0.0)])
    engine._default_move = 0.0
    engine.start()
    kb.press("f1")
    engine.wait_idle()
    assert len([c for c in backend.calls if c[0] == "move"]) > 5  # tweened because of the override
    engine.shutdown()
