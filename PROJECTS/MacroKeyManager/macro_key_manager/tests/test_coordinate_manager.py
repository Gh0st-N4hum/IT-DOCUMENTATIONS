from core.coordinate_manager import CoordinateManager, Monitor


def test_negative_coordinates_on_left_and_top_monitors(two_monitors):
    assert two_monitors.is_on_screen(-500, 300)      # left monitor
    assert two_monitors.is_on_screen(800, -400)      # monitor above primary
    assert two_monitors.is_on_screen(1919, 1079)     # primary bottom-right pixel
    assert not two_monitors.is_on_screen(1920, 1079)
    assert not two_monitors.is_on_screen(-1281, 300)
    assert not two_monitors.is_on_screen(-500, 50)   # left monitor starts at y=100


def test_monitor_at_and_describe(two_monitors):
    assert two_monitors.monitor_at(-1, 500).index == 1
    assert "Display 1 (primary)" in two_monitors.describe(10, 10)
    assert "Outside" in two_monitors.describe(5000, 5000)


def test_virtual_rect(two_monitors):
    assert two_monitors.virtual_rect() == (-1280, -900, 3200, 2024)


def test_clamp_pulls_point_onto_nearest_monitor(two_monitors):
    assert two_monitors.clamp(3000, 500) == (1919, 500)
    assert two_monitors.clamp(-2000, 600) == (-1280, 600)
    assert two_monitors.clamp(100, 100) == (100, 100)


def test_layout_signature_and_equality(two_monitors, one_monitor):
    sig = two_monitors.layout_signature()
    assert CoordinateManager.layouts_equal(sig, two_monitors.layout_signature())
    assert not CoordinateManager.layouts_equal(sig, one_monitor.layout_signature())
    assert CoordinateManager.layouts_equal(None, sig)


def test_resolution_change_rescale():
    old = {"virtual": [0, 0, 1920, 1080], "monitors": [[0, 0, 1920, 1080]]}
    new = {"virtual": [0, 0, 2560, 1440], "monitors": [[0, 0, 2560, 1440]]}
    assert CoordinateManager.rescale(960, 540, old, new) == (1280, 720)
    assert CoordinateManager.rescale(0, 0, old, new) == (0, 0)


def test_rescale_with_negative_origin():
    old = {"virtual": [-1000, 0, 2000, 1000], "monitors": []}
    new = {"virtual": [-500, 0, 1000, 500], "monitors": []}
    assert CoordinateManager.rescale(0, 500, old, new) == (0, 250)


def test_cursor_position_uses_provider():
    cm = CoordinateManager(lambda: [Monitor(0, 0, 0, 100, 100, True)], lambda: (42, 7))
    assert cm.cursor_position() == (42, 7)
