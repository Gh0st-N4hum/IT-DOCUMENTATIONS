"""Shared fakes. No test ever touches the real mouse, keyboard or desktop."""
import os
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core.coordinate_manager import CoordinateManager, Monitor  # noqa: E402


class FakeBackend:
    """Records every call; the 'cursor' follows move_to unless told to drift."""

    def __init__(self, start=(10, 10)):
        self.pos = start
        self.calls = []
        self.drift = None  # (dx, dy) added to every move, to simulate a blocked cursor
        self.fallback_works = True

    def move_to(self, x, y):
        self.calls.append(("move", x, y))
        self.pos = (x + self.drift[0], y + self.drift[1]) if self.drift else (x, y)

    def move_to_fallback(self, x, y):
        self.calls.append(("fallback", x, y))
        self.pos = (x, y) if self.fallback_works else self.pos

    def position(self):
        return self.pos

    def click(self, button, clicks, interval):
        self.calls.append(("click", button, clicks, self.pos))

    @property
    def clicks(self):
        return [c for c in self.calls if c[0] == "click"]


class FakeTime:
    def __init__(self):
        self.t = 0.0

    def clock(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeKeyboard:
    """Stands in for core.keyboard_listener.KeyboardListener."""

    def __init__(self):
        self.callback = None
        self.running = False
        self.fail_start = False
        self.starts = 0

    @property
    def is_running(self):
        return self.running

    def start(self, cb):
        if self.fail_start:
            raise RuntimeError("hook refused")
        self.callback, self.running = cb, True
        self.starts += 1

    def stop(self):
        self.running = False

    def press(self, combo):
        self.callback(combo)


class FakePynputListener:
    """Fake pynput listener to feed raw key events into KeyboardListener."""

    def __init__(self, on_press, on_release):
        self.on_press, self.on_release = on_press, on_release
        self.alive = False

    def start(self):
        self.alive = True

    def stop(self):
        self.alive = False

    def is_alive(self):
        return self.alive


def key(name=None, vk=None, char=None):
    """Build a pynput-like key object (Key enum member if name given, else KeyCode)."""
    if name is not None:
        return SimpleNamespace(name=name, value=SimpleNamespace(vk=vk))
    return SimpleNamespace(vk=vk, char=char)


@pytest.fixture
def two_monitors():
    """Primary 1920x1080 plus a secondary to its LEFT (negative X) and one ABOVE."""
    mons = [
        Monitor(0, 0, 0, 1920, 1080, True),
        Monitor(1, -1280, 100, 1280, 1024, False),
        Monitor(2, 0, -900, 1600, 900, False),
    ]
    return CoordinateManager(lambda: mons, lambda: (0, 0))


@pytest.fixture
def one_monitor():
    return CoordinateManager(lambda: [Monitor(0, 0, 0, 1920, 1080, True)], lambda: (0, 0))
