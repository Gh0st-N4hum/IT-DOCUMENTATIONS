# Macro Key Manager

A Windows desktop application for binding keyboard shortcuts to mouse clicks at predefined screen coordinates.

## Quick start

```bash
pip install -r requirements.txt
python main.py
```

## Requirements

- **Python 3.11+** (3.12 tested)
- **Windows 10 or 11** (macOS / Linux: GUI runs but global keyboard hooks and DPI features need Windows)

## Installation

```bash
git clone <repo>
cd macro_key_manager
pip install -r requirements.txt
python main.py
```

> **Tip — portable mode:** place a file named `portable.flag` next to `main.py` and all configuration will be stored in `./data/` instead of `%APPDATA%\MacroKeyManager`.

## Usage

### Dashboard
Start and stop the automation engine. The activity log shows every macro that fires.

### Macros
Create, edit, duplicate and delete macros. Each macro needs:
1. **A name** — descriptive label shown in the log.
2. **A key** — click any key on the visual keyboard mapper, then toggle modifiers (Ctrl / Alt / Shift / Win).
3. **A screen position** — click **⊕ Pick on screen**, hover over your target and click (or press **F8**).
4. **A mouse action** — Left click (default), Double click, Right click, or Move only.

### Coordinate Picker
Press **⊕ Pick on screen** in the macro editor. A crosshair overlay covers all your monitors. The readout box shows real-time coordinates. Click to capture; press **Esc** to cancel.

### Profiles
Maintain separate macro sets (e.g. *Office Work*, *Browser Automation*). Switch instantly without recreating macros.

### Settings

| Setting | Default | Description |
|---|---|---|
| Emergency stop | Ctrl+Alt+F12 | Halts all automation immediately |
| Pause / resume | Ctrl+Alt+F11 | Toggles pause without stopping the listener |
| Picker confirm | F8 | Captures coordinates during screen picking |
| Move duration | 0.10 s | Mouse travel time per macro |
| Click delay | 0.05 s | Pause between arriving and clicking |

## Keyboard notes

- Hotkeys fire on **key down** and are **debounced** — holding a key fires exactly once.
- Modifier keys (Ctrl, Alt, Shift, Win) must be released before the main key counts as released.
- The global listener works while the application is **minimised or in the background**.

## Multiple monitors and DPI

Coordinates are stored as absolute physical-pixel screen positions. DPI awareness is set to **per-monitor-v2** (Windows 10 1703+), so coordinates remain accurate even when monitors have different scaling percentages or when the cursor crosses a DPI boundary.

Secondary monitors to the left of or above the primary have **negative X or Y** coordinates — the coordinate picker and editor both accept and display them correctly.

## Safety

| Feature | Behaviour |
|---|---|
| Emergency stop (`Ctrl+Alt+F12`) | Immediately halts the engine and drains the queue |
| Pause (`Ctrl+Alt+F11`) | Suspends new triggers; already-queued macro is cancelled |
| Coordinate picker active | Macros are blocked; no accidental clicks |
| Shortcut capture active | Macros are blocked |
| Macro editor open | No block needed (the editor dialog is modal) |
| Mouse at wrong position | Macro cancelled if the cursor cannot be moved to the target |
| App without admin rights | Most macros work; UAC-elevated foreground windows cannot receive synthetic clicks — this is a Windows security limit |

## Running tests

```bash
pytest
```

All 82 tests use mocked mouse/keyboard backends — no clicks or keyboard hooks are created.

## Building a standalone executable (PyInstaller)

```bash
pip install pyinstaller
pyinstaller --name "MacroKeyManager" ^
            --windowed ^
            --icon assets/icons/app.ico ^
            --add-data "data;data" ^
            --hidden-import pynput.keyboard._win32 ^
            --hidden-import pynput.mouse._win32 ^
            main.py
```

The resulting `dist\MacroKeyManager\MacroKeyManager.exe` is self-contained. Place `portable.flag` next to it to store settings alongside the binary instead of in `%APPDATA%`.

## Project structure

```
macro_key_manager/
├── main.py                   Entry point
├── requirements.txt
├── README.md
├── conftest.py               Shared test fixtures
├── pytest.ini
├── core/
│   ├── __init__.py           App name, version
│   ├── dpi.py                Per-monitor-v2 DPI awareness
│   ├── keys.py               Key normalisation, VK codes, combo parsing
│   ├── models.py             Macro, Profile, Settings data classes + validation
│   ├── coordinate_manager.py Monitor geometry, virtual-screen mapping
│   ├── mouse_controller.py   Tweened cursor movement + click dispatch
│   ├── keyboard_listener.py  pynput wrapper, debounce, modifier tracking
│   ├── macro_engine.py       State machine, worker thread, watchdog
│   ├── profile_manager.py    JSON persistence (atomic writes, backup, quarantine)
│   ├── paths.py              Config directory resolution
│   ├── logging_setup.py      Rotating file log
│   ├── startup.py            Windows startup registry key
│   └── winkeys.py            GetAsyncKeyState modifier probe
├── gui/
│   ├── styles.py             QSS stylesheet (dark + light palettes)
│   ├── icons.py              Vector icons painted in code
│   ├── widgets.py            Reusable small widgets
│   ├── coordinate_picker.py  Fullscreen crosshair overlay
│   ├── keyboard_mapper.py    Visual keyboard layout widget
│   ├── macro_editor.py       New / edit macro dialog
│   ├── dashboard.py          Status overview + activity log
│   ├── macros_page.py        Macro table with inline controls
│   ├── profiles_page.py      Profile switcher
│   ├── settings_page.py      Settings form
│   ├── about_page.py         About page
│   └── main_window.py        Sidebar + stacked pages + system tray
├── data/
│   └── profiles/             JSON profile files (created on first run)
└── tests/
    ├── test_keys.py
    ├── test_keyboard_listener.py
    ├── test_coordinate_manager.py
    ├── test_mouse_controller.py
    ├── test_macro_engine.py
    └── test_profile_manager.py
```
