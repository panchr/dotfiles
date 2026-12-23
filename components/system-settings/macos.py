#!/usr/bin/env python3
"""Apply settings.toml to macOS, or report where macOS has drifted from it.

  macos.py check   list each setting whose live value differs from settings.toml
  macos.py apply   write the settings that differ, then restart what reads them

Run it as yourself rather than with sudo: `defaults` run as root reads and
writes root's preferences, not yours. The power and lock screen settings ask
for your password themselves.
"""

import argparse
import math
import os
import plistlib
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Callable, Iterator

try:
    import tomllib
except ModuleNotFoundError:
    sys.exit("macos.py needs Python 3.11 or newer for tomllib; setup.sh runs it with mise's Python.")

PLATFORM = "macos"
# Every platform that a per-platform value in settings.toml may name.
PLATFORMS = {"macos", "ubuntu"}
SETTINGS_FILE = Path(__file__).with_name("settings.toml")
ACTIVATE_SETTINGS = Path("/System/Library/PrivateFrameworks/SystemAdministration.framework/Resources/activateSettings")
SYSTEM_SOUNDS = Path("/System/Library/Sounds")

MISSING = object()


class SettingError(Exception):
    """A value in settings.toml that macOS cannot take."""


@dataclass(frozen=True)
class Pref:
    """One key in a `defaults` domain."""

    domain: str
    key: str
    current_host: bool = False
    # What macOS means while the key is unset, for keys it deletes rather than
    # setting. Wanting that value deletes the key the same way.
    absent: Any = MISSING

    def __str__(self) -> str:
        host = "-currentHost " if self.current_host else ""
        return f"{host}{self.domain} {self.key}"


@dataclass(frozen=True)
class Change:
    """One place where macOS differs from settings.toml, and how to fix it."""

    target: str
    have: Any
    want: Any
    write: Callable[[], None]
    # A process that reads the setting only when it starts.
    restart: str | None = None
    # When the change takes effect, if not as soon as it is written.
    takes_effect: str | None = None


class Live:
    """macOS's current settings, reading each source once."""

    def __init__(self) -> None:
        self._domains: dict[tuple[str, bool], dict] = {}
        self._power: dict[str, dict[str, str]] | None = None
        self._screen_lock: str | int | None = None

    def read(self, pref: Pref) -> Any:
        source = (pref.domain, pref.current_host)
        if source not in self._domains:
            output = read_command(["defaults", *host_flag(pref.current_host), "export", pref.domain, "-"])
            self._domains[source] = plistlib.loads(output)
        return self._domains[source].get(pref.key, pref.absent)

    def power(self) -> dict[str, dict[str, str]]:
        """pmset's settings for each power source, e.g. {"AC Power": {"sleep": "0"}}."""
        if self._power is None:
            self._power = parse_pmset(read_command(["pmset", "-g", "custom"]).decode())
        return self._power

    def screen_lock(self) -> str | int:
        """Either "immediate", "off", or the seconds before the screen locks."""
        if self._screen_lock is None:
            # sysadminctl reports through its log, which goes to stderr.
            result = subprocess.run(["sysadminctl", "-screenLock", "status"], capture_output=True, text=True, check=True)
            self._screen_lock = parse_screen_lock(result.stderr)
        return self._screen_lock


def parse_pmset(text: str) -> dict[str, dict[str, str]]:
    sources: dict[str, dict[str, str]] = {}
    current = None
    for line in text.splitlines():
        if line and not line[0].isspace():
            current = sources.setdefault(line.rstrip(":"), {})
        elif current is not None and line.strip():
            name, _, value = line.strip().rpartition(" ")
            current[name.strip()] = value
    return sources


def parse_screen_lock(text: str) -> str | int:
    if "immediate" in text:
        return "immediate"
    seconds = re.search(r"(\d+) seconds", text)
    if seconds:
        return int(seconds.group(1))
    if " off" in text:
        return "off"
    # Unrecognized output: shown as it is, so it surfaces as a difference.
    return text.strip()


# --- Converters from settings.toml's values to macOS's ---


def flag(value: Any) -> bool:
    if not isinstance(value, bool):
        raise SettingError(f"{value!r} is not true or false")
    return value


def inverted(value: Any) -> bool:
    return not flag(value)


def flag_as_int(value: Any) -> int:
    return int(flag(value))


def either(on: Any, off: Any) -> Callable[[Any], Any]:
    """A converter from true and false to the two values macOS uses instead."""
    return lambda value: on if flag(value) else off


def count(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise SettingError(f"{value!r} is not a whole number of zero or more")
    return value


def real(value: Any) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
        raise SettingError(f"{value!r} is not a number of zero or more")
    return float(value)


def key_repeat_ticks(ms: Any) -> int:
    """macOS counts key repeat timing in ticks of 15 ms."""
    if count(ms) == 0 or ms % 15:
        raise SettingError(f"{ms!r} is not a positive multiple of 15, the step macOS counts key repeat in")
    return ms // 15


def system_sound(name: Any) -> str:
    path = SYSTEM_SOUNDS / f"{name}.aiff"
    if not isinstance(name, str) or not path.is_file():
        raise SettingError(f"{name!r} is not one of the sounds in {SYSTEM_SOUNDS}")
    return str(path)


def choice(options: dict[str, Any]) -> Callable[[Any], Any]:
    def convert(name: Any) -> Any:
        if not isinstance(name, str) or name not in options:
            raise SettingError(f"{name!r} is not one of {', '.join(map(repr, options))}")
        return options[name]

    return convert


# --- Kinds of setting ---


class Defaults:
    """A setting kept in `defaults` keys, each written the same value."""

    def __init__(self, *prefs: Pref, convert: Callable[[Any], Any] = flag, restart: str | None = None) -> None:
        self.prefs = prefs
        self.convert = convert
        # Most settings are read by the process that owns their domain; this
        # names another one, for settings kept in a shared domain.
        self.restart = restart

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        want = self.convert(value)
        for pref in self.prefs:
            have = live.read(pref)
            if same(have, want):
                continue
            if same(want, pref.absent):
                write = partial(delete_default, pref)
            else:
                write = partial(write_default, pref, want)
            yield Change(str(pref), have, want, write, self.restart or RESTART.get(pref.domain))


class NotOnMacOS:
    """A key for other platforms that macOS has no equivalent for."""

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        return iter(())


# HID usages of the keys keyboard.remap can name, on the USB HID keyboard page
# (0x07), as macOS writes them. Usage 0 is no key at all.
HID_USAGES = {
    "none": 0x700000000,
    "escape": 0x700000029,
    "caps_lock": 0x700000039,
    "left_control": 0x7000000E0,
    "left_shift": 0x7000000E1,
    "left_option": 0x7000000E2,
    "left_command": 0x7000000E3,
    "right_control": 0x7000000E4,
    "right_shift": 0x7000000E5,
    "right_option": 0x7000000E6,
    "right_command": 0x7000000E7,
}
HID_NAMES = {usage: name for name, usage in HID_USAGES.items()}


def key_name(usage: int) -> str:
    return HID_NAMES.get(usage, hex(usage))


class BuiltInKeyboardRemap:
    """Modifier keys of the built-in keyboard; macOS keeps them per keyboard model."""

    takes_table = True

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        if not isinstance(value, dict):
            raise SettingError("expected a table of key = key")
        for name in [*value, *value.values()]:
            if name not in HID_USAGES:
                raise SettingError(f"{name!r} is not one of {', '.join(HID_USAGES)}")

        pref = self.built_in_keyboard()
        if pref is None:
            print("macos.py: this Mac has no built-in keyboard to remap", file=sys.stderr)
            return
        have = live.read(pref)
        if have is not MISSING:
            have = {key_name(m["HIDKeyboardModifierMappingSrc"]): key_name(m["HIDKeyboardModifierMappingDst"]) for m in have}
        if have == value:
            return

        mappings = [
            {"HIDKeyboardModifierMappingSrc": HID_USAGES[source], "HIDKeyboardModifierMappingDst": HID_USAGES[target]}
            for source, target in value.items()
        ]
        command = ["defaults", "-currentHost", "write", pref.domain, pref.key, "-array", *map(xml_fragment, mappings)]
        yield Change(str(pref), have, value, partial(run, command), takes_effect="at the next login")

    @staticmethod
    def built_in_keyboard() -> Pref | None:
        """The built-in keyboard's mapping key, named for its vendor and product IDs."""
        for line in read_command(["hidutil", "list"]).decode().splitlines():
            if "Apple Internal Keyboard" in line:
                vendor, product = (int(field, 16) for field in line.split()[:2])
                return Pref("NSGlobalDomain", f"com.apple.keyboard.modifiermapping.{vendor}-{product}-0", current_host=True)
        return None


SYMBOLIC_HOTKEYS = Pref("com.apple.symbolichotkeys", "AppleSymbolicHotKeys")

# Modifier flags in com.apple.symbolichotkeys entries, in the order macOS
# shows modifiers.
MODIFIER_FLAGS = {"ctrl": 0x40000, "option": 0x80000, "shift": 0x20000, "cmd": 0x100000}
# macOS sets this flag (fn) in every combination that uses an arrow or
# function key, so it is implied by those keys rather than written.
FUNCTION_KEY_FLAG = 0x800000
# Virtual key codes on an ANSI keyboard, for the keys a shortcut can name.
KEY_CODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12,
    "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23,
    "=": 24, "9": 25, "7": 26, "-": 27, "8": 28, "0": 29, "]": 30, "o": 31, "u": 32, "[": 33, "i": 34,
    "p": 35, "l": 37, "j": 38, "'": 39, "k": 40, ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46,
    ".": 47, "`": 50, "return": 36, "tab": 48, "space": 49, "delete": 51, "escape": 53,
}  # fmt: skip
FUNCTION_KEY_CODES = {
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101,
    "f10": 109, "f11": 103, "f12": 111, "left": 123, "right": 124, "down": 125, "up": 126,
}  # fmt: skip
KEY_NAMES = {code: name for name, code in {**KEY_CODES, **FUNCTION_KEY_CODES}.items()}
# Stands for "no character" or "no key" in an entry's parameters.
NO_KEY = 65535


@dataclass(frozen=True)
class Combo:
    """A key combination, as settings.toml writes it: modifiers, then the key."""

    modifiers: frozenset[str]
    key: str

    @classmethod
    def parse(cls, text: Any) -> "Combo":
        if not isinstance(text, str):
            raise SettingError(f"{text!r} is neither a key combination such as \"shift+cmd+3\" nor false")
        *modifiers, key = text.split("+")
        unknown = [modifier for modifier in modifiers if modifier not in MODIFIER_FLAGS]
        if unknown:
            raise SettingError(f"{text!r} uses {', '.join(unknown)}; the modifiers are {', '.join(MODIFIER_FLAGS)}")
        if key not in KEY_CODES and key not in FUNCTION_KEY_CODES:
            raise SettingError(f"{text!r} ends in {key!r}, which is not a key macos.py knows")
        return cls(frozenset(modifiers), key)

    @classmethod
    def from_parameters(cls, parameters: list[int]) -> "Combo":
        """The combination in an entry's parameters: its character, key code and modifier flags."""
        _, code, flags = parameters
        modifiers = frozenset(name for name, bit in MODIFIER_FLAGS.items() if flags & bit)
        return cls(modifiers, KEY_NAMES.get(code, f"key code {code}"))

    def parameters(self) -> list[int]:
        flags = sum(MODIFIER_FLAGS[modifier] for modifier in self.modifiers)
        if self.key in FUNCTION_KEY_CODES:
            return [NO_KEY, FUNCTION_KEY_CODES[self.key], flags | FUNCTION_KEY_FLAG]
        character = " " if self.key == "space" else self.key
        return [ord(character) if len(character) == 1 else NO_KEY, KEY_CODES[self.key], flags]

    def __str__(self) -> str:
        return "+".join([*(name for name in MODIFIER_FLAGS if name in self.modifiers), self.key])


class Shortcut:
    """A keyboard shortcut from System Settings' list, kept in
    com.apple.symbolichotkeys under its ID. false turns it off."""

    def __init__(self, hotkey: int, default: str) -> None:
        self.hotkey = hotkey
        # What macOS uses while the domain has no entry for the shortcut.
        self.default = Combo.parse(default)

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        want = False if value is False else Combo.parse(value)
        hotkeys = live.read(SYMBOLIC_HOTKEYS)
        entry = None if hotkeys is MISSING else hotkeys.get(str(self.hotkey))
        have = self.current(entry)
        if have == want:
            return

        if want is False:
            # Keeps the combination, so turning the shortcut back on in System
            # Settings restores it.
            fallback = {"value": {"parameters": self.default.parameters(), "type": "standard"}}
            new_entry = {**(entry or fallback), "enabled": False}
        else:
            new_entry = {"enabled": True, "value": {"parameters": want.parameters(), "type": "standard"}}
        command = [
            "defaults", "write", SYMBOLIC_HOTKEYS.domain, SYMBOLIC_HOTKEYS.key,
            "-dict-add", str(self.hotkey), xml_fragment(new_entry),
        ]  # fmt: skip
        yield Change(f"{SYMBOLIC_HOTKEYS.domain} {self.hotkey}", have, want, partial(run, command))

    def current(self, entry: dict | None) -> Combo | bool:
        if entry is None:
            return self.default
        parameters = entry.get("value", {}).get("parameters")
        if not entry.get("enabled", True) or not parameters or parameters[1] == NO_KEY:
            return False
        return Combo.from_parameters(parameters)


# How NSUserKeyEquivalents writes each modifier ahead of the key.
MENU_MODIFIERS = {"cmd": "@", "ctrl": "^", "option": "~", "shift": "$"}


class AppMenuShortcuts:
    """Shortcuts for apps' menu items, by app ID and then menu item title, as
    System Settings' App Shortcuts list keeps them. Each app's list is replaced
    whole, so one it gained elsewhere shows up as a difference."""

    takes_table = True

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        if not isinstance(value, dict) or not all(isinstance(items, dict) for items in value.values()):
            raise SettingError("expected a table of app IDs, each a table of menu item = combination")
        for app, items in value.items():
            want = {title: Combo.parse(combo) for title, combo in items.items()}
            for title, combo in want.items():
                if len(combo.key) != 1:
                    raise SettingError(f"{title!r} in {app}: macos.py writes menu shortcuts for character keys only")
            pref = Pref(app, "NSUserKeyEquivalents")
            have = live.read(pref)
            if have is not MISSING:
                have = {title: self.parse_equivalent(equivalent) for title, equivalent in have.items()}
            if have == want:
                continue
            arguments = [part for title, combo in want.items() for part in (title, self.equivalent(combo))]
            command = ["defaults", "write", pref.domain, pref.key, "-dict", *arguments]
            yield Change(str(pref), have, want, partial(run, command), takes_effect="when the app next starts")

    @staticmethod
    def equivalent(combo: Combo) -> str:
        return "".join(MENU_MODIFIERS[name] for name in MENU_MODIFIERS if name in combo.modifiers) + combo.key

    @staticmethod
    def parse_equivalent(equivalent: str) -> Combo | str:
        modifiers = {name for name, symbol in MENU_MODIFIERS.items() if symbol in equivalent[:-1]}
        key = equivalent[-1:].lower()
        # Function and arrow keys are private-use characters macos.py does not
        # name; shown raw, they surface as a difference.
        return Combo(frozenset(modifiers), key) if key in KEY_CODES else equivalent


class FixedShortcut:
    """A shortcut built into macOS or its apps rather than listed in System
    Settings. macos.py only checks that settings.toml agrees with macOS, so
    that other platforms copy the real combination."""

    def __init__(self, combo: str) -> None:
        self.combo = Combo.parse(combo)

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        if value is False or Combo.parse(value) != self.combo:
            raise SettingError(f"macOS fixes this shortcut at {self.combo}")
        return iter(())


class Pmset:
    """A power setting for one or more power sources, written with sudo pmset."""

    SOURCES = {"-b": "Battery Power", "-c": "AC Power"}

    def __init__(self, key: str, *sources: str, convert: Callable[[Any], int] = count) -> None:
        self.key = key
        self.sources = sources
        self.convert = convert

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        want = self.convert(value)
        for source in self.sources:
            # A Mac without a battery has no Battery Power settings at all.
            settings = live.power().get(self.SOURCES[source])
            if settings is None:
                continue
            have = int(settings[self.key]) if self.key in settings else MISSING
            if have != want:
                command = ["sudo", "pmset", source, self.key, str(want)]
                yield Change(f"pmset {source} {self.key}", have, want, partial(run, command))


class ScreenLock:
    """How soon the password is required, through sysadminctl: the
    com.apple.screensaver askForPassword keys no longer control it."""

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        if value is False:
            want: str | int = "off"
        else:
            seconds = count(value)
            want = "immediate" if seconds == 0 else seconds
        have = live.screen_lock()
        if have != want:
            command = ["sysadminctl", "-screenLock", str(want), "-password", "-"]
            yield Change("sysadminctl -screenLock", have, want, partial(run, command))


# --- settings.toml's keys, and where macOS keeps each ---

GLOBAL = "NSGlobalDomain"
CONTROL_CENTER = "com.apple.controlcenter"
CLOCK = "com.apple.menuextra.clock"
DOCK = "com.apple.dock"
FINDER = "com.apple.finder"
TRACKPAD = "com.apple.AppleMultitouchTrackpad"
BLUETOOTH_TRACKPAD = "com.apple.driver.AppleBluetoothMultitouch.trackpad"
WINDOW_MANAGER = "com.apple.WindowManager"

# Processes that read a domain only when they start.
RESTART = {
    DOCK: "Dock",
    FINDER: "Finder",
    CONTROL_CENTER: "ControlCenter",
    CLOCK: "ControlCenter",
}

SETTINGS = {
    "appearance.dark_mode": Defaults(
        Pref(GLOBAL, "AppleInterfaceStyle", absent="Light"), convert=either("Dark", "Light")
    ),
    "keyboard.repeat_delay_ms": Defaults(Pref(GLOBAL, "InitialKeyRepeat"), convert=key_repeat_ticks),
    "keyboard.repeat_interval_ms": Defaults(Pref(GLOBAL, "KeyRepeat"), convert=key_repeat_ticks),
    "keyboard.standard_function_keys": Defaults(Pref(GLOBAL, "com.apple.keyboard.fnState")),
    "keyboard.press_and_hold_accents": Defaults(Pref(GLOBAL, "ApplePressAndHoldEnabled", absent=True)),
    "keyboard.remap": BuiltInKeyboardRemap(),
    "keyboard.mac_layout": NotOnMacOS(),
    "shortcuts.app_menus": AppMenuShortcuts(),
    "shortcuts.switch_apps": FixedShortcut("cmd+tab"),
    "shortcuts.next_window": Shortcut(27, "cmd+`"),
    "shortcuts.close_window": FixedShortcut("cmd+w"),
    "shortcuts.minimize_window": FixedShortcut("cmd+m"),
    "shortcuts.hide_app": FixedShortcut("cmd+h"),
    "shortcuts.quit_app": FixedShortcut("cmd+q"),
    "shortcuts.previous_word": FixedShortcut("option+left"),
    "shortcuts.next_word": FixedShortcut("option+right"),
    "shortcuts.delete_previous_word": FixedShortcut("option+delete"),
    "shortcuts.search": Shortcut(64, "cmd+space"),
    "shortcuts.screenshot": Shortcut(28, "shift+cmd+3"),
    "shortcuts.screenshot_to_clipboard": Shortcut(29, "ctrl+shift+cmd+3"),
    "shortcuts.screenshot_area": Shortcut(30, "shift+cmd+4"),
    "shortcuts.screenshot_area_to_clipboard": Shortcut(31, "ctrl+shift+cmd+4"),
    "shortcuts.screenshot_options": Shortcut(184, "shift+cmd+5"),
    "shortcuts.mission_control": Shortcut(32, "ctrl+up"),
    "shortcuts.app_windows": Shortcut(33, "ctrl+down"),
    "shortcuts.previous_space": Shortcut(79, "ctrl+left"),
    "shortcuts.next_space": Shortcut(81, "ctrl+right"),
    "shortcuts.show_desktop": Shortcut(36, "f11"),
    "shortcuts.previous_input_source": Shortcut(60, "ctrl+space"),
    "shortcuts.next_input_source": Shortcut(61, "ctrl+option+space"),
    "text.auto_capitalize": Defaults(Pref(GLOBAL, "NSAutomaticCapitalizationEnabled")),
    "text.auto_period": Defaults(Pref(GLOBAL, "NSAutomaticPeriodSubstitutionEnabled")),
    "text.spelling_correction": Defaults(
        Pref(GLOBAL, "NSAutomaticSpellingCorrectionEnabled"), Pref(GLOBAL, "WebAutomaticSpellingCorrectionEnabled")
    ),
    "text.smart_punctuation": Defaults(
        Pref(GLOBAL, "NSAutomaticQuoteSubstitutionEnabled"), Pref(GLOBAL, "NSAutomaticDashSubstitutionEnabled")
    ),
    "mouse.speed": Defaults(Pref(GLOBAL, "com.apple.mouse.scaling"), convert=real),
    "mouse.scroll_speed": Defaults(Pref(GLOBAL, "com.apple.scrollwheel.scaling"), convert=real),
    # macOS scrolls a mouse in whichever direction it scrolls the trackpad.
    "mouse.natural_scrolling": NotOnMacOS(),
    "mouse.listed_as_keyboards": NotOnMacOS(),
    "trackpad.speed": Defaults(Pref(GLOBAL, "com.apple.trackpad.scaling"), convert=real),
    "trackpad.natural_scrolling": Defaults(Pref(GLOBAL, "com.apple.swipescrolldirection")),
    "trackpad.tap_to_click": Defaults(Pref(TRACKPAD, "Clicking"), Pref(BLUETOOTH_TRACKPAD, "Clicking")),
    "trackpad.click_pressure": Defaults(
        Pref(TRACKPAD, "FirstClickThreshold"),
        Pref(TRACKPAD, "SecondClickThreshold"),
        convert=choice({"light": 0, "medium": 1, "firm": 2}),
    ),
    "scrolling.bars": Defaults(
        Pref(GLOBAL, "AppleShowScrollBars"),
        convert=choice({"automatic": "Automatic", "when_scrolling": "WhenScrolling", "always": "Always"}),
    ),
    "scrolling.bar_click": Defaults(
        Pref(GLOBAL, "AppleScrollerPagingBehavior"), convert=choice({"page": False, "jump": True})
    ),
    "windows.title_bar_double_click": Defaults(
        Pref(GLOBAL, "AppleActionOnDoubleClick"),
        convert=choice({"zoom": "Maximize", "minimize": "Minimize", "nothing": "None"}),
    ),
    "windows.prefer_tabs": Defaults(
        Pref(GLOBAL, "AppleWindowTabbingMode"),
        convert=choice({"always": "always", "full_screen": "fullscreen", "never": "manual"}),
    ),
    "windows.edge_tiling": Defaults(
        Pref(WINDOW_MANAGER, "EnableTilingByEdgeDrag"),
        Pref(WINDOW_MANAGER, "EnableTopTilingByEdgeDrag"),
        Pref(WINDOW_MANAGER, "EnableTilingOptionAccelerator"),
    ),
    "windows.tiled_margins": Defaults(Pref(WINDOW_MANAGER, "EnableTiledWindowMargins")),
    "windows.ask_to_keep_changes": Defaults(Pref(GLOBAL, "NSCloseAlwaysConfirmsChanges")),
    "windows.restore_on_relaunch": Defaults(Pref(GLOBAL, "NSQuitAlwaysKeepsWindows")),
    "dock.position": Defaults(
        Pref(DOCK, "orientation"), convert=choice({"left": "left", "bottom": "bottom", "right": "right"})
    ),
    "dock.icon_size": Defaults(Pref(DOCK, "tilesize"), convert=real),
    "dock.autohide": Defaults(Pref(DOCK, "autohide")),
    "dock.magnification": Defaults(Pref(DOCK, "magnification")),
    "dock.minimize_effect": Defaults(Pref(DOCK, "mineffect"), convert=choice({"genie": "genie", "scale": "scale"})),
    "dock.minimize_into_app": Defaults(Pref(DOCK, "minimize-to-application")),
    "dock.launch_animation": Defaults(Pref(DOCK, "launchanim")),
    "dock.running_indicators": Defaults(Pref(DOCK, "show-process-indicators")),
    "dock.show_recents": Defaults(Pref(DOCK, "show-recents")),
    "spaces.reorder_by_use": Defaults(Pref(DOCK, "mru-spaces")),
    "spaces.group_windows_by_app": Defaults(Pref(DOCK, "expose-group-apps")),
    "files.show_extensions": Defaults(Pref(GLOBAL, "AppleShowAllExtensions"), restart="Finder"),
    "files.path_bar": Defaults(Pref(FINDER, "ShowPathbar")),
    "files.status_bar": Defaults(Pref(FINDER, "ShowStatusBar")),
    "files.view": Defaults(
        Pref(FINDER, "FXPreferredViewStyle"),
        convert=choice({"icons": "icnv", "list": "Nlsv", "columns": "clmv", "gallery": "glyv"}),
    ),
    "files.search_scope": Defaults(
        Pref(FINDER, "FXDefaultSearchScope"),
        convert=choice({"this_mac": "SCev", "current_folder": "SCcf", "previous": "SCsp"}),
    ),
    "files.new_window": Defaults(
        Pref(FINDER, "NewWindowTarget"),
        convert=choice({"home": "PfHm", "desktop": "PfDe", "documents": "PfDo", "recents": "PfAF"}),
    ),
    "files.empty_trash_after_30_days": Defaults(Pref(FINDER, "FXRemoveOldTrashItems")),
    "files.drives_on_desktop": Defaults(
        Pref(FINDER, "ShowExternalHardDrivesOnDesktop"),
        Pref(FINDER, "ShowHardDrivesOnDesktop"),
        Pref(FINDER, "ShowRemovableMediaOnDesktop"),
        Pref(FINDER, "ShowMountedServersOnDesktop"),
    ),
    "files.ds_store_on_external_volumes": Defaults(
        Pref("com.apple.desktopservices", "DSDontWriteNetworkStores"),
        Pref("com.apple.desktopservices", "DSDontWriteUSBStores"),
        convert=inverted,
    ),
    "menu_bar.bluetooth": Defaults(Pref(CONTROL_CENTER, "NSStatusItem VisibleCC Bluetooth", absent=False)),
    "menu_bar.sound": Defaults(Pref(CONTROL_CENTER, "NSStatusItem VisibleCC Sound", absent=False)),
    "menu_bar.user_switcher": Defaults(Pref(CONTROL_CENTER, "NSStatusItem VisibleCC UserSwitcher", absent=False)),
    "menu_bar.input_menu": Defaults(Pref("com.apple.TextInputMenu", "visible")),
    "menu_bar.battery_percentage": Defaults(
        Pref(CONTROL_CENTER, "BatteryShowPercentage", current_host=True), convert=flag_as_int
    ),
    "clock.show_seconds": Defaults(Pref(CLOCK, "ShowSeconds")),
    # macOS's third choice, 0, shows the date only when the menu bar has room.
    "clock.show_date": Defaults(Pref(CLOCK, "ShowDate"), convert=either(1, 2)),
    "clock.show_weekday": Defaults(Pref(CLOCK, "ShowDayOfWeek")),
    "sound.alert": Defaults(Pref(GLOBAL, "com.apple.sound.beep.sound"), convert=system_sound),
    "lock_screen.require_password_after_seconds": ScreenLock(),
    "devices.open_photos_on_connect": Defaults(
        Pref("com.apple.ImageCapture", "disableHotPlug", current_host=True), convert=inverted
    ),
    "power.power_nap": Pmset("powernap", "-b", "-c", convert=flag_as_int),
    "power.battery.sleep_minutes": Pmset("sleep", "-b"),
    "power.battery.display_sleep_minutes": Pmset("displaysleep", "-b"),
    "power.charger.sleep_minutes": Pmset("sleep", "-c"),
    "power.charger.display_sleep_minutes": Pmset("displaysleep", "-c"),
}


# --- Reading settings.toml ---


def load(path: Path) -> list[tuple[str, Any]]:
    """settings.toml's settings for macOS, as (key, value) in file order."""
    with path.open("rb") as file:
        table = tomllib.load(file)
    pairs = list(flatten(table))

    unknown = [key for key, _ in pairs if key not in SETTINGS]
    if unknown:
        sys.exit(f"macos.py: {path.name} has keys with no macOS mapping: {', '.join(unknown)}")
    for key, value in pairs:
        # A table for a setting that takes none can only be per-platform values,
        # so any other name in it is a misspelled platform.
        if isinstance(value, dict) and not getattr(SETTINGS[key], "takes_table", False):
            platforms = sorted(value.keys() - PLATFORMS)
            if platforms:
                sys.exit(f"macos.py: {key} in {path.name} names unknown platforms: {', '.join(platforms)}")

    return [
        (key, value[PLATFORM] if per_platform(value) else value)
        for key, value in pairs
        if not per_platform(value) or PLATFORM in value
    ]


def flatten(table: dict, prefix: str = "") -> Iterator[tuple[str, Any]]:
    for name, value in table.items():
        key = prefix + name
        if key in SETTINGS or not isinstance(value, dict) or per_platform(value):
            yield key, value
        else:
            yield from flatten(value, key + ".")


def per_platform(value: Any) -> bool:
    """Whether value is a table of values by platform, like { macos = 0.6875 }."""
    return isinstance(value, dict) and bool(value) and value.keys() <= PLATFORMS


# --- Commands ---


def find_changes(settings: list[tuple[str, Any]], live: Live) -> list[tuple[str, Change]]:
    changes = []
    for key, value in settings:
        try:
            changes.extend((key, change) for change in SETTINGS[key].changes(value, live))
        except SettingError as error:
            sys.exit(f"macos.py: {key} in settings.toml: {error}")
    return changes


def check(changes: list[tuple[str, Change]]) -> int:
    for key, change in changes:
        print(f"{key}: {change.target} is {show(change.have)}, settings.toml wants {show(change.want)}")
    return 1 if changes else 0


def apply(changes: list[tuple[str, Change]]) -> int:
    if not changes:
        print("macos.py: macOS already matches settings.toml")
        return 0

    # An open System Settings window writes back what it shows over changes
    # made underneath it.
    run(
        ["osascript", "-e", 'if application "System Settings" is running then tell application "System Settings" to quit'],
        check=False,
    )
    # One failed write, such as a cancelled password prompt, should not stop
    # the rest or leave what was written without its restart.
    written, failed = [], []
    for key, change in changes:
        print(f"{key}: {change.target} {show(change.have)} -> {show(change.want)}")
        try:
            change.write()
            written.append(change)
        except subprocess.CalledProcessError:
            failed.append(key)

    for process in sorted({change.restart for change in written if change.restart}):
        run(["killall", process], check=False)
    # Asks running apps to reload their preferences, which spares a logout for
    # many settings.
    if ACTIVATE_SETTINGS.exists():
        run([str(ACTIVATE_SETTINGS), "-u"], check=False)
    for key, change in changes:
        if change in written and change.takes_effect:
            print(f"macos.py: {key} takes effect {change.takes_effect}")

    if failed:
        print(f"macos.py: could not apply {', '.join(dict.fromkeys(failed))}", file=sys.stderr)
        return 1
    return 0


# --- Helpers ---


def same(have: Any, want: Any) -> bool:
    if isinstance(want, float) and isinstance(have, (int, float)):
        return math.isclose(have, want)
    # Equal across bool and int, since macOS keeps some switches as 0 and 1.
    return have == want


def show(value: Any) -> str:
    if value is MISSING:
        return "unset"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return repr(value)
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key}: {show(item)}" for key, item in value.items()) + "}"
    return str(value)


def host_flag(current_host: bool) -> list[str]:
    return ["-currentHost"] if current_host else []


def write_default(pref: Pref, value: Any) -> None:
    run(["defaults", *host_flag(pref.current_host), "write", pref.domain, pref.key, *typed(value)])


def delete_default(pref: Pref) -> None:
    run(["defaults", *host_flag(pref.current_host), "delete", pref.domain, pref.key])


def typed(value: Any) -> list[str]:
    """value as the type flag and text that `defaults write` takes."""
    if isinstance(value, bool):
        return ["-bool", str(value).lower()]
    if isinstance(value, int):
        return ["-int", str(value)]
    if isinstance(value, float):
        return ["-float", repr(value)]
    if isinstance(value, str):
        return ["-string", value]
    raise TypeError(f"defaults has no type for {value!r}")


def xml_fragment(value: Any) -> str:
    """value as the bare plist XML `defaults write` takes for dictionaries and arrays."""
    document = plistlib.dumps(value, fmt=plistlib.FMT_XML).decode()
    return document.split('<plist version="1.0">', 1)[1].rsplit("</plist>", 1)[0].strip()


def read_command(command: list[str]) -> bytes:
    return subprocess.run(command, capture_output=True, check=True).stdout


def run(command: list[str], check: bool = True) -> None:
    print("+", shlex.join(command), file=sys.stderr)
    subprocess.run(command, check=check)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply settings.toml to macOS, or report where macOS differs from it.")
    parser.add_argument("command", choices=["check", "apply"])
    args = parser.parse_args()
    if os.geteuid() == 0:
        sys.exit("macos.py: run this as yourself, not root: root's preferences are its own, not yours.")

    changes = find_changes(load(SETTINGS_FILE), Live())
    if args.command == "check":
        return check(changes)
    return apply(changes)


if __name__ == "__main__":
    sys.exit(main())
