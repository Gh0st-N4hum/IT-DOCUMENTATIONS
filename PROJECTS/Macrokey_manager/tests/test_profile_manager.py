import json

import pytest

from core.models import Macro, Profile, Settings, ValidationError, parse_profile
from core.profile_manager import ProfileError, ProfileManager


@pytest.fixture
def pm(tmp_path):
    return ProfileManager(tmp_path)


def sample(n=3):
    return [Macro(f"M{i}", f"f{i}", 100 * i, 50 * i) for i in range(1, n + 1)]


def test_save_and_load_roundtrip_survives_restart(tmp_path):
    pm = ProfileManager(tmp_path)
    prof = pm.create_profile("Office Work", sample())
    prof.macros[0].x = -640  # negative secondary-monitor coordinate
    prof.screen_layout = {"virtual": [-1280, 0, 3200, 1080], "monitors": [[0, 0, 1920, 1080], [-1280, 0, 1280, 1024]]}
    pm.save_profile(prof)

    again = ProfileManager(tmp_path).load_profile("office work")  # fresh instance = app restart
    assert [m.to_dict() for m in again.macros] == [m.to_dict() for m in prof.macros]
    assert again.screen_layout == prof.screen_layout
    assert again.macros[0].x == -640


def test_switching_profiles_loads_correct_macros(pm):
    pm.create_profile("A", [Macro("a1", "f1", 1, 1)])
    pm.create_profile("B", [Macro("b1", "f2", 2, 2), Macro("b2", "f3", 3, 3)])
    assert [m.name for m in pm.load_profile("A").macros] == ["a1"]
    assert [m.name for m in pm.load_profile("B").macros] == ["b1", "b2"]
    assert pm.list_profiles() == ["A", "B"]


def test_duplicate_profile_names_rejected_case_insensitively(pm):
    pm.create_profile("Work")
    with pytest.raises(ProfileError):
        pm.create_profile("work")


def test_rename_delete_duplicate(pm):
    pm.create_profile("One", sample(2))
    pm.create_profile("Two")
    pm.rename_profile("One", "Uno")
    assert pm.list_profiles() == ["Two", "Uno"]
    copy = pm.duplicate_profile("Uno")
    assert copy.name == "Uno copy" and len(copy.macros) == 2
    assert copy.macros[0].id != pm.load_profile("Uno").macros[0].id
    pm.delete_profile("Uno copy")
    assert "Uno copy" not in pm.list_profiles()


def test_cannot_delete_last_profile(pm):
    pm.create_profile("Only")
    with pytest.raises(ProfileError):
        pm.delete_profile("Only")


def test_corrupted_profile_recovers_from_backup(tmp_path):
    pm = ProfileManager(tmp_path)
    pm.create_profile("Main", sample(2))
    prof = pm.load_profile("Main")
    prof.macros.append(Macro("extra", "f9", 9, 9))
    pm.save_profile(prof)  # creates .bak holding the 2-macro version
    path = next((tmp_path / "profiles").glob("*.json"))
    path.write_text("{ this is not json", encoding="utf-8")

    pm2 = ProfileManager(tmp_path)
    assert len(pm2.load_profile("Main").macros) == 2
    assert any("restored" in w for w in pm2.drain_warnings())
    assert list((tmp_path / "profiles").glob("*.corrupt-*"))


def test_corrupted_profile_without_backup_does_not_crash_app(tmp_path):
    pm = ProfileManager(tmp_path)
    pm.create_profile("Main", sample())
    next((tmp_path / "profiles").glob("*.json")).write_bytes(b"\xff\xfe garbage")
    pm2 = ProfileManager(tmp_path)
    profile = pm2.load_initial("Main")
    assert profile.name == "Default" and profile.macros == []
    assert pm2.drain_warnings()


def test_invalid_macros_skipped_and_duplicates_disabled(tmp_path):
    data = {"name": "X", "macros": [
        {"name": "ok", "key": "f1", "x": 1, "y": 2},
        {"name": "bad key", "key": "ctrl", "x": 1, "y": 2},
        {"name": "bad x", "key": "f2", "x": "left", "y": 2},
        {"name": "dup", "key": "F1", "x": 5, "y": 5},
        "nonsense",
    ]}
    profile, warns = parse_profile(data)
    assert [m.name for m in profile.macros] == ["ok", "dup"]
    assert profile.macros[1].enabled is False
    assert len(warns) == 4


def test_fatal_profile_errors():
    for bad in ([], {"macros": []}, {"name": "x", "macros": "no"}, {"name": "  "}):
        with pytest.raises(ValidationError):
            parse_profile(bad)


def test_export_import_roundtrip_with_name_collision(pm, tmp_path):
    pm.create_profile("Shared", sample(2))
    out = tmp_path / "export.json"
    pm.export_profile("Shared", out)
    assert json.loads(out.read_text())["name"] == "Shared"
    imported, _ = pm.import_profile(out)
    assert imported.name == "Shared (imported)"
    assert len(imported.macros) == 2
    assert pm.list_profiles() == ["Shared", "Shared (imported)"]


def test_import_rejects_garbage(pm, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    with pytest.raises(ProfileError):
        pm.import_profile(bad)
    bad.write_text("[1,2,3]")
    with pytest.raises(ProfileError):
        pm.import_profile(bad)


def test_filename_safety(pm):
    pm.create_profile("CON")
    pm.create_profile("a/b:c*?")
    pm.create_profile("a_b_c")
    assert len(pm.list_profiles()) == 3
    assert all(p.name.startswith("profile_") for p in pm.profiles_dir.glob("*.json"))


def test_load_initial_prefers_default_profile_setting(pm):
    pm.create_profile("Alpha")
    pm.create_profile("Beta")
    assert pm.load_initial("beta").name == "Beta"
    assert pm.load_initial("missing").name == "Alpha"


# ------------------------------------------------------------------ settings
def test_settings_roundtrip_and_defaults(tmp_path):
    pm = ProfileManager(tmp_path)
    assert pm.load_settings() == Settings()
    s = Settings(theme="light", default_move_duration=0.35, emergency_stop_key="ctrl+shift+f10")
    pm.save_settings(s)
    assert ProfileManager(tmp_path).load_settings() == s


def test_invalid_settings_values_fall_back_individually(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps(
        {"theme": "neon", "default_move_duration": -3, "minimize_to_tray": False, "pause_key": "ctrl+alt+f12"}))
    pm = ProfileManager(tmp_path)
    s = pm.load_settings()
    assert s.theme == "dark" and s.default_move_duration == 0.10
    assert s.minimize_to_tray is False
    assert s.pause_key != s.emergency_stop_key  # collision repaired
    assert pm.drain_warnings()


def test_corrupt_settings_file_recovers(tmp_path):
    (tmp_path / "settings.json").write_text("}}}")
    pm = ProfileManager(tmp_path)
    assert pm.load_settings() == Settings()
    assert any("defaults" in w for w in pm.drain_warnings())


def test_settings_validate_rejects_colliding_hotkeys():
    with pytest.raises(ValidationError):
        Settings(emergency_stop_key="f9", pause_key="f9").validate()
    with pytest.raises(ValidationError):
        Settings(default_click_delay=99).validate()


def test_macro_validation():
    assert Macro("x", "Ctrl+F1", 10, 20).validated().key == "ctrl+f1"
    for bad in (Macro("", "f1", 1, 1), Macro("x", "f1", 99999, 1), Macro("x", "f1", 1.5, 1),
                Macro("x", "f1", 1, 1, action="teleport"), Macro("x", "f1", 1, 1, move_duration=-1)):
        with pytest.raises(ValidationError):
            bad.validated()
