import pytest

from conftest import key
from core.keys import (
    build_combo, display_key, format_combo, is_valid_combo, key_name, normalize_combo, split_combo,
)


def test_normalize_orders_modifiers_and_lowercases():
    assert normalize_combo("Shift + Ctrl + F1") == "ctrl+shift+f1"
    assert normalize_combo("ALT+f2") == "alt+f2"
    assert normalize_combo("f1") == "f1"


def test_aliases():
    assert normalize_combo("Control+Escape") == "ctrl+esc"
    assert normalize_combo("windows+pgup") == "win+pageup"


@pytest.mark.parametrize("bad", ["", "   ", "ctrl", "ctrl+alt", "f1+f2", "ctrl++f1", "banana", None, 5])
def test_invalid_combos(bad):
    assert not is_valid_combo(bad)
    with pytest.raises(ValueError):
        normalize_combo(bad)


def test_split_build_roundtrip():
    assert split_combo("ctrl+alt+f1") == (["ctrl", "alt"], "f1")
    assert build_combo({"alt", "ctrl"}, "f1") == "ctrl+alt+f1"


def test_display():
    assert format_combo("ctrl+alt+f12") == "Ctrl + Alt + F12"
    assert display_key("pageup") == "Page Up"
    assert display_key("num5") == "Num 5"
    assert display_key("a") == "A"


def test_key_name_enum_members():
    assert key_name(key(name="f1"), use_vk=False) == "f1"
    assert key_name(key(name="ctrl_l"), use_vk=False) == "ctrl"
    assert key_name(key(name="alt_gr"), use_vk=False) == "alt"
    assert key_name(key(name="cmd_r"), use_vk=False) == "win"
    assert key_name(key(name="page_up"), use_vk=False) == "pageup"


def test_key_name_prefers_vk_over_misleading_char():
    # Ctrl+A arrives from pynput as char '\x01'; Shift+1 as '!'.
    assert key_name(key(vk=0x41, char="\x01"), use_vk=True) == "a"
    assert key_name(key(vk=0x31, char="!"), use_vk=True) == "1"
    assert key_name(key(vk=0x61, char=None), use_vk=True) == "num1"
    assert key_name(key(vk=0x70), use_vk=True) == "f1"
    assert key_name(key(vk=0xBC), use_vk=True) == ","


def test_key_name_char_fallback_and_unknown():
    assert key_name(key(vk=None, char="Q"), use_vk=False) == "q"
    assert key_name(key(name="media_play_pause"), use_vk=False) is None
