from conftest import FakePynputListener, key
from core.keyboard_listener import KeyboardListener, ListenerError

import pytest


def make(probe=None, clock=None):
    made = []

    def factory(p, r):
        made.append(FakePynputListener(p, r))
        return made[-1]

    t = [0.0]
    kl = KeyboardListener(factory, modifier_probe=probe, clock=clock or (lambda: t[0]), use_vk=False)
    got = []
    kl.start(got.append)
    return kl, made[0], got, t


def tap(fake, **k):
    fake.on_press(key(**k))
    fake.on_release(key(**k))


def test_single_press_fires_once():
    kl, fake, got, _ = make()
    tap(fake, name="f1")
    assert got == ["f1"]


def test_holding_key_does_not_repeat():
    kl, fake, got, t = make()
    fake.on_press(key(name="f1"))
    for _ in range(30):  # auto-repeat events, 30 ms apart
        t[0] += 0.03
        fake.on_press(key(name="f1"))
    fake.on_release(key(name="f1"))
    assert got == ["f1"]


def test_slow_initial_repeat_delay_is_still_a_repeat():
    kl, fake, got, t = make()
    fake.on_press(key(name="f1"))
    t[0] += 1.0  # slowest Windows repeat delay
    fake.on_press(key(name="f1"))
    assert got == ["f1"]


def test_two_quick_taps_fire_twice():
    kl, fake, got, t = make()
    tap(fake, name="f1")
    t[0] += 0.05
    tap(fake, name="f1")
    assert got == ["f1", "f1"]


def test_missed_release_recovers_after_stale_gap():
    kl, fake, got, t = make()
    fake.on_press(key(name="f1"))  # release never arrives (e.g. UAC prompt)
    t[0] += 5
    fake.on_press(key(name="f1"))
    assert got == ["f1", "f1"]


def test_modifier_combos_and_exactness():
    kl, fake, got, _ = make()
    fake.on_press(key(name="ctrl_l"))
    tap(fake, name="f1")
    fake.on_release(key(name="ctrl_l"))
    tap(fake, name="f1")
    fake.on_press(key(name="alt_l"))
    fake.on_press(key(name="shift_r"))
    tap(fake, name="f2")
    assert got == ["ctrl+f1", "f1", "alt+shift+f2"]


def test_left_and_right_modifier_tracked_separately():
    kl, fake, got, _ = make()
    fake.on_press(key(name="ctrl_l"))
    fake.on_press(key(name="ctrl_r"))
    fake.on_release(key(name="ctrl_l"))
    tap(fake, name="f1")  # right ctrl still down
    assert got == ["ctrl+f1"]


def test_modifier_probe_heals_stuck_modifier():
    state = {"mods": set()}
    kl, fake, got, _ = make(probe=lambda: set(state["mods"]))
    fake.on_press(key(name="ctrl_l"))  # we saw the press, never the release
    tap(fake, name="f1")
    assert got == ["f1"]  # reality says Ctrl is up


def test_exceptions_in_callback_do_not_escape():
    kl, fake, _, _ = make()
    kl._callback = lambda c: 1 / 0
    tap(fake, name="f1")  # must not raise


def test_modifier_change_notifications():
    seen = []
    made = []
    kl = KeyboardListener(lambda p, r: made.append(FakePynputListener(p, r)) or made[-1],
                          on_modifier_change=seen.append, use_vk=False)
    kl.start(lambda c: None)
    made[0].on_press(key(name="ctrl_l"))
    made[0].on_release(key(name="ctrl_l"))
    assert seen == [frozenset({"ctrl"}), frozenset()]


def test_start_failure_and_stop():
    def boom(p, r):
        raise ImportError("no hook")

    with pytest.raises(ListenerError):
        KeyboardListener(boom).start(lambda c: None)
    kl, fake, _, _ = make()
    assert kl.is_running
    kl.stop()
    assert not kl.is_running and not fake.alive
