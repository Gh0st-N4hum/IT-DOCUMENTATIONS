import pytest

from conftest import FakeBackend, FakeTime
from core.mouse_controller import MouseController, MouseError


def make(backend=None, coords=None):
    ft = FakeTime()
    backend = backend or FakeBackend()
    return MouseController(backend, coords, sleep=ft.sleep, clock=ft.clock), backend, ft


def test_left_click_moves_then_clicks_at_target():
    mc, b, _ = make()
    assert mc.perform(500, 300, "left_click", 0.1, 0.05) is True
    assert b.calls[-1] == ("click", "left", 1, (500, 300))
    assert b.pos == (500, 300)


def test_action_mapping():
    for action, expected in [("double_click", ("left", 2)), ("right_click", ("right", 1))]:
        mc, b, _ = make()
        mc.perform(5, 5, action, 0, 0)
        assert b.clicks[0][1:3] == expected


def test_move_only_never_clicks():
    mc, b, _ = make()
    assert mc.perform(50, 60, "move_only", 0.1, 0.1)
    assert b.clicks == [] and b.pos == (50, 60)


def test_unknown_action_rejected():
    mc, b, _ = make()
    with pytest.raises(MouseError):
        mc.perform(1, 1, "middle_click")
    assert b.calls == []


def test_tween_takes_requested_time_and_moves_gradually():
    mc, b, ft = make()
    mc.perform(400, 400, "move_only", 0.5, 0)
    moves = [c for c in b.calls if c[0] == "move"]
    assert len(moves) > 10
    assert 0.5 <= ft.t < 0.6


def test_abort_during_move_prevents_click():
    mc, b, ft = make()
    assert mc.perform(400, 400, "left_click", 0.5, 0, should_abort=lambda: ft.t > 0.1) is False
    assert b.clicks == []


def test_abort_during_click_delay_prevents_click():
    mc, b, ft = make()
    assert mc.perform(40, 40, "left_click", 0, 0.5, should_abort=lambda: ft.t > 0.1) is False
    assert b.clicks == []


def test_off_screen_target_refused(one_monitor):
    mc, b, _ = make(coords=one_monitor)
    with pytest.raises(MouseError, match="outside"):
        mc.perform(5000, 5000)
    assert b.calls == []


def test_negative_secondary_monitor_target_allowed(two_monitors):
    mc, b, _ = make(coords=two_monitors)
    mc.perform(-640, 500, "left_click", 0, 0)
    assert b.clicks[0][3] == (-640, 500)


def test_fallback_mover_used_when_cursor_does_not_land():
    b = FakeBackend()
    b.drift = (40, 0)  # normal moves land 40px off
    mc, _, _ = make(b)
    mc.perform(100, 100, "left_click", 0, 0)
    assert ("fallback", 100, 100) in b.calls
    assert b.clicks[0][3] == (100, 100)


def test_no_click_if_cursor_cannot_reach_target():
    b = FakeBackend()
    b.drift = (40, 0)
    b.fallback_works = False
    mc, _, _ = make(b)
    with pytest.raises(MouseError, match="could not be moved"):
        mc.perform(100, 100, "left_click", 0, 0)
    assert b.clicks == []
