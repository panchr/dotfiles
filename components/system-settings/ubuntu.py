#!/usr/bin/python3
"""Apply settings.toml to Ubuntu's GNOME desktop, or report where it has drifted from it.

  ubuntu.py check   list each setting whose live value differs from settings.toml
  ubuntu.py apply   write the settings that differ

Run it as yourself rather than with sudo: GSettings run as root reads and
writes root's settings, not yours. It runs on Ubuntu's own Python, which has
PyGObject for GSettings; mise's Python has none.

A Mac keyboard's keys work as on a Mac through Toshy, a key remapper
setup.sh installs: it sends apps Ctrl+C for Command+C and Ctrl+Left for
Option+Left, as Linux apps expect. ubuntu.py writes its rules for
settings.toml's shortcuts, which Toshy sends to GNOME as combinations holding
Super, the key Linux sees for the Command key.
"""

import argparse
import configparser
import importlib.util
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Callable, Iterator

try:
    import tomllib
except ModuleNotFoundError:
    sys.exit("ubuntu.py needs Python 3.11 or newer for tomllib.")

try:
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
except (ImportError, ValueError):
    sys.exit("ubuntu.py needs PyGObject, from python3-gi: run it with Ubuntu's own Python, /usr/bin/python3.")

PLATFORM = "ubuntu"
# Every platform that a per-platform value in settings.toml may name.
PLATFORMS = {"macos", "ubuntu"}
SETTINGS_FILE = Path(__file__).with_name("settings.toml")
# What the Ubuntu session sets XDG_CURRENT_DESKTOP to.
UBUNTU_DESKTOP = "ubuntu:GNOME"

MISSING = object()


class SettingError(Exception):
    """A value in settings.toml that GNOME cannot take."""


class Unavailable(Exception):
    """A setting ubuntu.py cannot reach here, such as one from an extension
    that is not installed."""


class WriteError(Exception):
    """A setting GNOME refused to change."""


@dataclass(frozen=True)
class Key:
    """One key in a GSettings schema, at path for a relocatable schema."""

    schema: str
    name: str
    path: str | None = None

    def __str__(self) -> str:
        # As gsettings names it.
        where = f"{self.schema}:{self.path}" if self.path else self.schema
        return f"{where} {self.name}"


@dataclass(frozen=True)
class Change:
    """One place where GNOME differs from settings.toml, and how to fix it."""

    target: str
    have: Any
    want: Any
    write: Callable[[], None]
    # When the change takes effect, if not as soon as it is written.
    takes_effect: str | None = None
    # A command to run once after writing, for a program that reads the
    # setting only when it starts.
    restart: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Described:
    """A value too long to show, shown by what it is instead."""

    text: str

    def __str__(self) -> str:
        return self.text


class Live:
    """GNOME's current settings, opening each schema once."""

    def __init__(self) -> None:
        self._settings: dict[tuple[str, str | None], Gio.Settings] = {}

    def settings(self, schema: str, path: str | None = None) -> Gio.Settings:
        if (schema, path) not in self._settings:
            found = Gio.SettingsSchemaSource.get_default().lookup(schema, True)
            if found is None:
                raise Unavailable(f"this desktop has no {schema}")
            self._settings[schema, path] = Gio.Settings.new_full(found, None, path)
        return self._settings[schema, path]

    def read(self, key: Key) -> Any:
        settings = self.settings(key.schema, key.path)
        # GLib aborts the whole process on a key the schema lacks.
        if not settings.props.settings_schema.has_key(key.name):
            raise Unavailable(f"this desktop has no {key}")
        return settings.get_value(key.name).unpack()

    def write(self, key: Key, value: Any) -> None:
        settings = self.settings(key.schema, key.path)
        # In the key's own type, such as the uint32 GNOME keeps delays in.
        variant = GLib.Variant(settings.get_value(key.name).get_type_string(), value)
        if not settings.set_value(key.name, variant):
            raise WriteError(f"GNOME refused {show(value)} for {key}")


# --- Converters from settings.toml's values to GNOME's ---


def flag(value: Any) -> bool:
    if not isinstance(value, bool):
        raise SettingError(f"{value!r} is not true or false")
    return value


def count(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise SettingError(f"{value!r} is not a whole number of zero or more")
    return value


def real(value: Any) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
        raise SettingError(f"{value!r} is not a number of zero or more")
    return float(value)


def rounded(value: Any) -> int:
    return round(real(value))


def minutes_as_seconds(minutes: Any) -> int:
    return count(minutes) * 60


def pointer_speed(value: Any) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not -1 <= value <= 1:
        raise SettingError(f"{value!r} is not a number from -1 to 1, the range of GNOME's pointer speeds")
    return float(value)


def choice(options: dict[str, Any]) -> Callable[[Any], Any]:
    def convert(name: Any) -> Any:
        if not isinstance(name, str) or name not in options:
            raise SettingError(f"{name!r} is not one of {', '.join(map(repr, options))}")
        return options[name]

    return convert


# --- The schemas GNOME keeps settings in ---

INTERFACE = "org.gnome.desktop.interface"
KEYBOARD = "org.gnome.desktop.peripherals.keyboard"
MOUSE = "org.gnome.desktop.peripherals.mouse"
TOUCHPAD = "org.gnome.desktop.peripherals.touchpad"
WM_PREFERENCES = "org.gnome.desktop.wm.preferences"
WM_KEYS = "org.gnome.desktop.wm.keybindings"
SHELL_KEYS = "org.gnome.shell.keybindings"
MUTTER = "org.gnome.mutter"
DOCK = "org.gnome.shell.extensions.dash-to-dock"
DESKTOP_ICONS = "org.gnome.shell.extensions.ding"
TILING_ASSISTANT = "org.gnome.shell.extensions.tiling-assistant"
FILES = "org.gnome.nautilus.preferences"
PRIVACY = "org.gnome.desktop.privacy"
SCREENSAVER = "org.gnome.desktop.screensaver"
SESSION = "org.gnome.desktop.session"
MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
POWER = "org.gnome.settings-daemon.plugins.power"
MEDIA_HANDLING = "org.gnome.desktop.media-handling"


# --- Kinds of setting ---


def key_changes(wants: dict[Key, Any], live: Live) -> Iterator[Change]:
    for key, want in wants.items():
        have = live.read(key)
        if not same(have, want):
            yield Change(str(key), have, want, partial(live.write, key, want))


class Gsettings:
    """A setting kept in GSettings keys. convert takes settings.toml's value and
    gives each key's, as {key: value}, leaving out a key that value does not
    concern."""

    def __init__(self, convert: Callable[[Any], dict[Key, Any]]) -> None:
        self.convert = convert

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        return key_changes(self.convert(value), live)


class Gsetting(Gsettings):
    """A setting kept in GSettings keys that each take the same value."""

    def __init__(self, *keys: Key, convert: Callable[[Any], Any] = flag) -> None:
        super().__init__(lambda value: dict.fromkeys(keys, convert(value)))


class NotOnUbuntu:
    """A key for other platforms that GNOME has no equivalent for."""

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        return iter(())


class MacOSOnly:
    """A key settings.toml gives a value for macOS alone, so Ubuntu keeps its
    own. ubuntu.py has no mapping for it, so it refuses an Ubuntu value rather
    than drop one silently."""

    def __init__(self, takes_table: bool = False) -> None:
        self.takes_table = takes_table

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        raise SettingError("ubuntu.py has no mapping for this, so give it a value for macos alone")


class DarkMode:
    """GNOME's dark style. GTK 3 apps ignore the style, so with a Yaru theme
    this also switches the theme to its dark twin, as Ubuntu's own Dark Style
    toggle does."""

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        dark = flag(value)
        wants = {Key(INTERFACE, "color-scheme"): "prefer-dark" if dark else "default"}
        for key in (Key(INTERFACE, "gtk-theme"), Key(INTERFACE, "icon-theme")):
            theme = live.read(key)
            if theme.startswith("Yaru"):
                light = theme.removesuffix("-dark")
                wants[key] = f"{light}-dark" if dark else light
        return key_changes(wants, live)


class RemovableMedia:
    """Whether connecting media of one content type, such as a camera's
    photos, opens them in their default app, as the Removable Media list in
    Settings keeps it. Off asks GNOME to do nothing, which autorun-never
    already ensures for every type. On turns autorun-never off, which every
    other type then follows too, as Settings' own switch for it does."""

    START_APP = Key(MEDIA_HANDLING, "autorun-x-content-start-app")
    IGNORE = Key(MEDIA_HANDLING, "autorun-x-content-ignore")
    OPEN_FOLDER = Key(MEDIA_HANDLING, "autorun-x-content-open-folder")
    NEVER = Key(MEDIA_HANDLING, "autorun-never")

    def __init__(self, content_type: str) -> None:
        self.content_type = content_type

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        opens = flag(value)
        if not opens and live.read(self.NEVER):
            return iter(())
        memberships = {self.START_APP: opens, self.IGNORE: not opens, self.OPEN_FOLDER: False}
        wants: dict[Key, Any] = {key: self.listed(live.read(key), member) for key, member in memberships.items()}
        if opens:
            wants[self.NEVER] = False
        return key_changes(wants, live)

    def listed(self, content_types: list[str], member: bool) -> list[str]:
        if not member:
            return [content_type for content_type in content_types if content_type != self.content_type]
        return content_types if self.content_type in content_types else [*content_types, self.content_type]


class ScrollSpeed:
    """How far a mouse wheel scrolls, against GNOME's own distance, which
    GNOME has no setting for. wheel_scale.py, beside this script, scales each
    mouse's wheel on its way to GNOME, as a systemd user service whose unit
    holds the factor; at 1 there is no service."""

    UNIT = "dotfiles-wheel-scale.service"
    SCRIPT = Path(__file__).resolve().with_name("wheel_scale.py")

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
            raise SettingError(f"{value!r} is not a factor above 0, such as 0.75")
        path = Path(GLib.get_user_config_dir(), "systemd", "user", self.UNIT)
        have = path.read_text() if path.exists() else None
        want = None if math.isclose(value, 1) else self.unit(value)
        if have == want:
            return
        if want is not None and importlib.util.find_spec("evdev") is None:
            raise Unavailable("python3-evdev is not installed; bootstrap/install-packages.sh installs it")
        yield Change(
            str(path),
            Described("no service") if have is None else Described(f"{have.count(chr(10))} other lines"),
            Described("no service") if want is None else Described(f"a service scaling by {value}"),
            partial(self.write, path, want),
        )

    def unit(self, factor: float) -> str:
        return (
            "# Written by components/system-settings/ubuntu.py from settings.toml in\n"
            "# the dotfiles, which rewrites it on every run: change settings.toml instead.\n"
            "[Unit]\n"
            "Description=Mouse wheels scaled for settings.toml's mouse.scroll_speed\n\n"
            "[Service]\n"
            f"ExecStart=/usr/bin/python3 {self.SCRIPT} {factor}\n"
            "Restart=on-failure\n"
            "RestartSec=2\n\n"
            "[Install]\n"
            "WantedBy=default.target\n"
        )

    def write(self, path: Path, unit: str | None) -> None:
        if unit is None:
            self.systemctl("disable", "--now", self.UNIT)
            path.unlink()
            self.systemctl("daemon-reload")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(unit)
        self.systemctl("daemon-reload")
        self.systemctl("enable", self.UNIT)
        self.systemctl("restart", self.UNIT)

    @staticmethod
    def systemctl(*arguments: str) -> None:
        result = subprocess.run(["systemctl", "--user", *arguments], capture_output=True, text=True)
        if result.returncode != 0:
            raise WriteError(f"systemctl --user {' '.join(arguments)} failed: {result.stderr.strip()}")


class GtkSetting:
    """A GTK setting that GNOME keeps no GSettings key for, which GTK 3 and 4
    apps read from their own settings.ini instead. Writing the file keeps its
    other settings but not its comments."""

    SECTION = "Settings"
    VERSIONS = ("gtk-3.0", "gtk-4.0")

    def __init__(self, name: str, convert: Callable[[Any], bool], default: bool) -> None:
        self.name = name
        self.convert = convert
        # What GTK uses while settings.ini leaves the setting out.
        self.default = default

    def changes(self, value: Any, live: Live) -> Iterator[Change]:
        want = self.convert(value)
        for version in self.VERSIONS:
            path = Path(GLib.get_user_config_dir(), version, "settings.ini")
            have = self.read(path)
            if same(self.default if have is MISSING else have, want):
                continue
            write = partial(self.write, path, want)
            yield Change(f"{path} {self.name}", have, want, write, takes_effect="when each app next starts")

    def read(self, path: Path) -> Any:
        config = self.parse(path)
        if not config.has_option(self.SECTION, self.name):
            return MISSING
        text = config.get(self.SECTION, self.name)
        # Shown as it is when unrecognized, so it surfaces as a difference.
        return {"true": True, "1": True, "false": False, "0": False}.get(text.strip().lower(), text)

    def write(self, path: Path, value: bool) -> None:
        config = self.parse(path)
        if not config.has_section(self.SECTION):
            config.add_section(self.SECTION)
        config.set(self.SECTION, self.name, str(value).lower())
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as file:
            config.write(file, space_around_delimiters=False)

    @staticmethod
    def parse(path: Path) -> configparser.ConfigParser:
        # Not strict, since GTK takes a repeated setting too.
        config = configparser.ConfigParser(interpolation=None, strict=False)
        # GTK's setting names are case-sensitive.
        config.optionxform = str
        try:
            config.read(path)
        except configparser.Error as error:
            raise Unavailable(f"{path} cannot be read: {error}") from error
        return config


# How GNOME writes each modifier, in the order settings.toml writes them.
MODIFIERS = {"ctrl": "<Control>", "option": "<Alt>", "shift": "<Shift>", "cmd": "<Super>"}
# Every name GNOME accepts for those modifiers, lowercased.
MODIFIER_NAMES = {
    "control": "ctrl", "ctrl": "ctrl", "ctl": "ctrl", "primary": "ctrl", "alt": "option", "mod1": "option",
    "shift": "shift", "shft": "shift", "super": "cmd", "mod4": "cmd",
}  # fmt: skip
# GNOME's names (X keysyms) for the keys a shortcut can name.
KEYSYMS = {
    **{character: character for character in "abcdefghijklmnopqrstuvwxyz0123456789"},
    "=": "equal", "-": "minus", "]": "bracketright", "[": "bracketleft", "'": "apostrophe", ";": "semicolon",
    "\\": "backslash", ",": "comma", "/": "slash", ".": "period",
    # The key above Tab, whatever it types, as macOS's key codes name keys by
    # where they sit.
    "`": "Above_Tab",
    "return": "Return", "tab": "Tab", "space": "space", "delete": "BackSpace", "escape": "Escape",
    **{f"f{number}": f"F{number}" for number in range(1, 13)},
    "left": "Left", "right": "Right", "up": "Up", "down": "Down",
}  # fmt: skip
KEY_NAMES = {keysym.lower(): name for name, keysym in KEYSYMS.items()} | {"grave": "`"}
# Toshy's names (Linux key codes) for the keys a shortcut can name.
TOSHY_KEYS = {
    **{character: character.upper() for character in "abcdefghijklmnopqrstuvwxyz0123456789"},
    "=": "EQUAL", "-": "MINUS", "]": "RIGHT_BRACE", "[": "LEFT_BRACE", "'": "APOSTROPHE", ";": "SEMICOLON",
    "\\": "BACKSLASH", ",": "COMMA", "/": "SLASH", ".": "DOT", "`": "GRAVE",
    "return": "ENTER", "tab": "TAB", "space": "SPACE", "delete": "BACKSPACE", "escape": "ESC",
    **{f"f{number}": f"F{number}" for number in range(1, 13)},
    "left": "LEFT", "right": "RIGHT", "up": "UP", "down": "DOWN",
}  # fmt: skip
# How Toshy's rules name the modifiers of a Mac keyboard, as it sees them after
# its own remapping. In GUI apps it turns Command into Right Ctrl, so that
# Command+C reaches them as Ctrl+C, and Control into Super; terminals keep
# Control as itself.
TOSHY_GUI = {"ctrl": "Super", "option": "Alt", "shift": "Shift", "cmd": "RC"}
TOSHY_TERMINAL = {"ctrl": "LC", "option": "Alt", "shift": "Shift", "cmd": "RC"}
# And the modifiers of what a rule sends, Super first: a held rule keeps the
# first modifier it sends held, which is the one GNOME's switchers wait on.
TOSHY_SENT = {"cmd": "Super", "ctrl": "C", "option": "Alt", "shift": "Shift"}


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
        unknown = [modifier for modifier in modifiers if modifier not in MODIFIERS]
        if unknown:
            raise SettingError(f"{text!r} uses {', '.join(unknown)}; the modifiers are {', '.join(MODIFIERS)}")
        if key not in KEYSYMS:
            raise SettingError(f"{text!r} ends in {key!r}, which is not a key ubuntu.py knows")
        return cls(frozenset(modifiers), key)

    @classmethod
    def from_accelerator(cls, accelerator: str) -> "Combo | None":
        """The combination a GNOME accelerator such as "<Shift><Super>Tab"
        names, or None for one using a key or modifier settings.toml has no
        name for."""
        modifiers = {MODIFIER_NAMES.get(name.lower()) for name in re.findall(r"<([^>]*)>", accelerator)}
        key = KEY_NAMES.get(re.sub(r"<[^>]*>", "", accelerator).lower())
        if key is None or None in modifiers:
            return None
        return cls(frozenset(modifiers), key)

    def accelerator(self) -> str:
        return "".join(MODIFIERS[name] for name in MODIFIERS if name in self.modifiers) + KEYSYMS[self.key]

    def with_shift(self) -> "Combo":
        return Combo(self.modifiers | {"shift"}, self.key)

    def bound(self) -> "Combo":
        """The combination GNOME binds for this one, which Toshy sends when
        this one is pressed. It always holds Super, which Linux apps leave to
        the desktop: cmd's, or Super added to a combination without cmd, which
        leaves Ctrl+Left and F11 to apps. In GUI apps Toshy sends Super for the
        Control key too, so Control with one of these keys reaches GNOME as
        well, as it does GNOME's own Super shortcuts."""
        return Combo(self.modifiers | {"cmd"}, self.key)

    def toshy(self, names: dict[str, str]) -> str:
        """The combination as a Toshy rule writes it, with names giving each
        modifier's name, in their order."""
        return "-".join([*(names[name] for name in names if name in self.modifiers), TOSHY_KEYS[self.key]])

    def __str__(self) -> str:
        return "+".join([*(name for name in MODIFIERS if name in self.modifiers), self.key])


@dataclass(frozen=True)
class Shortcut:
    """A GNOME keybinding, a GSettings key holding a list of accelerators.
    ubuntu.py sets that list to exactly settings.toml's combination, as macOS
    gives a shortcut one combination: through Toshy, as Combo.bound has it,
    with a rule to send it for the keys pressed. Shortcuts that share a keybinding, where
    GNOME has one action for what macOS splits, each add theirs to the list,
    and one that settings.toml gives no Ubuntu value adds nothing to it. false
    leaves the list empty, which turns the shortcut off."""

    key: Key
    # The keybinding that runs the same action backward. It takes each
    # combination with Shift added, as macOS's switchers do.
    backward: str | None = None
    # Combinations Toshy itself sends to this action, which reach apps as
    # themselves while settings.toml turns the action off.
    passes_when_off: tuple[str, ...] = ()


# Every schema holding keybindings, any of which may hold a combination
# settings.toml gives another action.
KEYBINDING_SCHEMAS = (
    WM_KEYS,
    SHELL_KEYS,
    "org.gnome.mutter.keybindings",
    "org.gnome.mutter.wayland.keybindings",
    MEDIA_KEYS,
    DOCK,
    TILING_ASSISTANT,
)

# The keys a Mac keyboard labels Mission Control (F3) and Launchpad (F4), which
# macOS runs whatever its shortcuts say. Linux names them XF86LaunchA and
# XF86LaunchB, and GNOME binds neither, so each joins the keybinding for the
# nearest GNOME action. One that settings.toml gives no combination, as macOS
# gives Launchpad none, holds only the key.
LABELLED_KEYS = {
    Key(SHELL_KEYS, "toggle-overview"): ("the Mission Control key", "XF86LaunchA"),
    Key(SHELL_KEYS, "toggle-application-view"): ("the Launchpad key", "XF86LaunchB"),
}


def keybinding_changes(
    shortcuts: dict[Shortcut, list[tuple[str, Any]]], live: Live, through_toshy: bool
) -> list[tuple[str, Change]]:
    """Sets each keybinding that settings.toml's shortcuts or LABELLED_KEYS map
    onto, and takes settings.toml's combinations from any other keybinding
    holding them, as macOS gives a combination one action. Through Toshy, GNOME
    binds each one's bound combination; without it, the combination itself,
    with Super for cmd."""
    bindings: dict[Key, list[tuple[str, Combo | str | bool]]] = {}
    for shortcut, entries in shortcuts.items():
        combos = [
            (name, False if value is False else gnome_combo(Combo.parse(value), through_toshy))
            for name, value in entries
        ]
        bindings.setdefault(shortcut.key, []).extend(combos)
        if shortcut.backward:
            backward = Key(shortcut.key.schema, shortcut.backward)
            bindings.setdefault(backward, []).extend((name, combo and combo.with_shift()) for name, combo in combos)
    for key, (name, accelerator) in LABELLED_KEYS.items():
        bindings.setdefault(key, []).append((name, accelerator))

    owners: dict[Combo, tuple[str, Key]] = {}
    for key, combos in bindings.items():
        for name, combo in combos:
            if not isinstance(combo, Combo):
                continue
            owner, owner_key = owners.setdefault(combo, (name, key))
            if owner_key != key:
                raise SettingError(f"{name} and {owner} both use {combo}")

    changes = list(released(owners, bindings, live))
    for key, combos in bindings.items():
        have = live.read(key)
        want = list(dict.fromkeys(combo for _, combo in combos if combo))
        if Counter(parsed(have)) == Counter(want):
            continue
        accelerators = [combo if isinstance(combo, str) else combo.accelerator() for combo in want]
        names = ", ".join(dict.fromkeys(name for name, _ in combos))
        changes.append((names, Change(str(key), have, accelerators, partial(live.write, key, accelerators))))
    return changes


def gnome_combo(combo: Combo, through_toshy: bool) -> Combo:
    return combo.bound() if through_toshy else combo


def add_shortcut_rules(shortcuts: dict[Shortcut, list[tuple[str, Any]]], toshy: "Toshy") -> None:
    """Has Toshy send each shortcut's bound combination when its own is
    pressed, holding it while the keys are, for a switcher to cycle."""
    for shortcut, entries in shortcuts.items():
        held = shortcut.backward is not None
        for name, value in entries:
            if value is False:
                for text in shortcut.passes_when_off:
                    passed = Combo.parse(text)
                    sends = passed.toshy(TOSHY_SENT)
                    toshy.add(name, toshy.gui, Rule(passed.toshy(TOSHY_GUI), sends))
                    toshy.add(name, toshy.terminal, Rule(passed.toshy(TOSHY_TERMINAL), sends))
                continue
            combo = Combo.parse(value)
            for pressed in [combo, combo.with_shift()] if held else [combo]:
                sends = pressed.bound().toshy(TOSHY_SENT)
                toshy.add(name, toshy.gui, Rule(pressed.toshy(TOSHY_GUI), sends, held))
                toshy.add(name, toshy.terminal, Rule(pressed.toshy(TOSHY_TERMINAL), sends, held))


def released(
    owners: dict[Combo, tuple[str, Key]], bindings: dict[Key, Any], live: Live
) -> Iterator[tuple[str, Change]]:
    """Takes each combination that owners maps to a shortcut from any other
    keybinding that holds it."""
    for schema in KEYBINDING_SCHEMAS:
        try:
            settings = live.settings(schema)
        except Unavailable:
            continue
        for name in settings.props.settings_schema.list_keys():
            key = Key(schema, name)
            if key in bindings or settings.get_value(name).get_type_string() != "as":
                continue
            have = live.read(key)
            taken = [combo for combo in map(Combo.from_accelerator, have) if combo in owners]
            if taken:
                kept = [accelerator for accelerator in have if Combo.from_accelerator(accelerator) not in owners]
                yield owners[taken[0]][0], Change(str(key), have, kept, partial(live.write, key, kept))

    # Custom shortcuts made in Settings, which hold one accelerator each.
    for path in live.read(Key(MEDIA_KEYS, "custom-keybindings")):
        key = Key(f"{MEDIA_KEYS}.custom-keybinding", "binding", path)
        accelerator = live.read(key)
        combo = Combo.from_accelerator(accelerator)
        if combo in owners:
            yield owners[combo][0], Change(str(key), accelerator, "", partial(live.write, key, ""))


def parsed(accelerators: list[str]) -> list[Combo | str]:
    """Accelerators as combinations, where settings.toml can name them, so
    that two spellings of one compare equal."""
    return [Combo.from_accelerator(accelerator) or accelerator for accelerator in accelerators]


# --- Toshy ---


@dataclass(frozen=True)
class Rule:
    """One Toshy rule: the combination pressed and the one Toshy sends
    instead, both as Toshy writes them."""

    pressed: str
    sends: str
    # Keeps what it sends held while the keys pressed are, as a switcher needs
    # to cycle.
    held: bool = False

    def line(self) -> str:
        sends = f'[bind, C("{self.sends}")]' if self.held else f'C("{self.sends}")'
        return f'    C("{self.pressed}"): {sends},'


class Toshy:
    """Toshy's config, of which ubuntu.py writes two slices, the sections that
    Toshy's installer keeps across upgrades; the rest stays Toshy's. Its rules
    there come before Toshy's own, so they win where both remap a combination."""

    RESTART = ("toshy-services-restart",)
    HEADER = (
        "# Written by components/system-settings/ubuntu.py from settings.toml in\n"
        "# the dotfiles, which rewrites it on every run: change settings.toml instead.\n"
    )

    def __init__(self) -> None:
        self.path = Path(GLib.get_user_config_dir(), "toshy", "toshy_config.py")
        # Rules by the combination pressed, with the settings.toml key each is
        # for. Text editing has its own keymap in GUI apps, which leaves VS
        # Code to Toshy's own rules for it.
        self.gui: dict[str, tuple[str, Rule]] = {}
        self.text: dict[str, tuple[str, Rule]] = {}
        self.terminal: dict[str, tuple[str, Rule]] = {}
        self.mac_layout: list[str] = []
        self.not_keyboards: list[str] = []

    @property
    def installed(self) -> bool:
        return self.path.exists()

    def add(self, name: str, rules: dict[str, tuple[str, Rule]], rule: Rule) -> None:
        # GUI apps see both of their keymaps, so a combination may be in one.
        siblings = [self.terminal] if rules is self.terminal else [self.gui, self.text]
        for known_rules in siblings:
            if rule.pressed in known_rules:
                owner, known = known_rules[rule.pressed]
                if known_rules is not rules or known != rule:
                    raise SettingError(f"{name} and {owner} both use {rule.pressed}")
                return
        rules[rule.pressed] = (name, rule)

    def changes(self) -> Iterator[tuple[str, Change]]:
        if not self.installed:
            raise Unavailable(
                f"Toshy is not installed, as {self.path} is missing, so the shortcuts are bound as written; "
                "setup.sh installs it"
            )
        text = self.path.read_text()
        slices = {
            "keyboard.mac_layout, mouse.listed_as_keyboards": ("kbtype_override", self.devices()),
            "shortcuts": ("user_apps", self.keymaps()),
        }
        for name, (slice_name, want) in slices.items():
            have = self.slice(text, slice_name)
            if have != want:
                change = Change(
                    f"{self.path} {slice_name}",
                    Described(f"{have.count(chr(10))} other lines"),
                    Described(f"{want.count(chr(10))} lines from settings.toml"),
                    partial(self.write, slice_name, want),
                    restart=self.RESTART,
                )
                yield name, change

    def devices(self) -> str:
        keyboards = "".join(f"    {name!r}: 'Apple',\n" for name in self.mac_layout)
        body = f"\n{self.HEADER}\nkeyboards_UserCustom_dct = {{\n{keyboards}}}\n\n"
        if not self.not_keyboards:
            return body
        # This replaces the devices_api call in Toshy's keymapper_api slice,
        # which comes earlier and, as Toshy installs it, lists nothing.
        ignored = "".join(f"        {name!r},\n" for name in self.not_keyboards)
        return f"{body}devices_api(\n    ignore_devices = [\n{ignored}    ],\n)\n\n"

    def keymaps(self) -> str:
        gui = self.keymap("settings.toml in GUI apps", self.gui, "not ctx_app_is_terminal")
        text = self.keymap(
            "settings.toml text editing in GUI apps",
            self.text,
            "not ctx_app_is_terminal and\n    not hmp_is_vscode(ctx)",
        )
        terminal = self.keymap("settings.toml in terminals", self.terminal, "ctx_app_is_terminal")
        return f"\n{self.HEADER}\n{gui}\n{text}\n{terminal}\n"

    @staticmethod
    def keymap(title: str, rules: dict[str, tuple[str, Rule]], where: str) -> str:
        lines = "".join(rule.line() + "\n" for _, rule in rules.values())
        return (
            f'keymap("{title}", {{\n{lines}}}, when = lambda ctx:\n'
            f"    cnfg.screen_has_focus and\n    {where} and\n    not ctx_app_is_remote\n)\n"
        )

    def slice(self, text: str, name: str) -> str:
        match = self.marks(name).search(text)
        if match is None:
            raise Unavailable(f"{self.path} has no {name} slice")
        return match.group("body")

    def write(self, name: str, body: str) -> None:
        text = self.path.read_text()
        start, end = self.marks(name).search(text).span("body")
        # Whole or not at all: Toshy cannot start from a half-written config.
        partial_path = self.path.with_name(f".{self.path.name}.new")
        partial_path.write_text(text[:start] + body + text[end:])
        partial_path.replace(self.path)

    @staticmethod
    def marks(name: str) -> re.Pattern:
        return re.compile(
            rf"^###  SLICE_MARK_START: {name}  ###[^\n]*\n(?P<body>.*?)^###  SLICE_MARK_END: {name}  ###",
            re.MULTILINE | re.DOTALL,
        )


class MacLayout:
    """The keyboards Toshy should take for Mac ones, so that their Command and
    Option keys act as on a Mac. It cannot tell a Mac layout from a PC one,
    and takes most keyboards, the Keychron among them, for PC ones."""

    def add(self, name: str, value: Any, toshy: Toshy) -> None:
        toshy.mac_layout = device_names(value)


class ListedAsKeyboards:
    """Mice that Linux also lists as keyboards, for their extra buttons, which
    Toshy leaves to GNOME. Taken for keyboards, every movement and scroll
    would pass through Toshy, which can fall behind a fast mouse and has no
    high-resolution scrolling to pass on."""

    def add(self, name: str, value: Any, toshy: Toshy) -> None:
        toshy.not_keyboards = device_names(value)


def device_names(value: Any) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(device, str) for device in value):
        raise SettingError("expected a list of device names")
    return value


class TextShortcut:
    """A text-editing shortcut that macOS builds in, which Toshy turns into
    the combination Linux apps use for the same edit. gui and terminal are what
    it sends in each, as Toshy writes them. With selects, the shortcut with
    Shift added selects too, as Shift does with Linux's own."""

    def __init__(self, gui: str, terminal: str, selects: bool = False) -> None:
        self.gui = gui
        self.terminal = terminal
        self.selects = selects

    def add(self, name: str, value: Any, toshy: Toshy) -> None:
        if value is False:
            raise SettingError("Toshy builds this shortcut in, so it cannot be turned off")
        combo = Combo.parse(value)
        toshy.add(name, toshy.text, Rule(combo.toshy(TOSHY_GUI), self.gui))
        if self.selects:
            toshy.add(name, toshy.text, Rule(combo.with_shift().toshy(TOSHY_GUI), f"Shift-{self.gui}"))
        toshy.add(name, toshy.terminal, Rule(combo.toshy(TOSHY_TERMINAL), self.terminal))


# --- settings.toml's keys, and where GNOME keeps each ---

def trash_after_30_days(value: Any) -> dict[Key, Any]:
    remove = Key(PRIVACY, "remove-old-trash-files")
    if not flag(value):
        return {remove: False}
    return {remove: True, Key(PRIVACY, "old-files-age"): 30}


def screen_lock(seconds: Any) -> dict[Key, Any]:
    """Locks the screen that many seconds after it blanks, and on suspend, or
    never for false."""
    enabled, on_suspend = Key(SCREENSAVER, "lock-enabled"), Key(SCREENSAVER, "ubuntu-lock-on-suspend")
    if seconds is False:
        return {enabled: False, on_suspend: False}
    return {enabled: True, Key(SCREENSAVER, "lock-delay"): count(seconds), on_suspend: True}


def dock_hiding(autohide: Any) -> dict[Key, Any]:
    """A fixed dock is always shown and keeps windows clear of it, as macOS's
    does. Hiding it also turns intellihide off, which would show the dock
    whenever no window covers it, where macOS's waits for the pointer."""
    fixed = Key(DOCK, "dock-fixed")
    if not flag(autohide):
        return {fixed: True}
    return {fixed: False, Key(DOCK, "autohide"): True, Key(DOCK, "intellihide"): False}


def suspend_after(source: str, minutes: Any) -> dict[Key, Any]:
    timeout = Key(POWER, f"sleep-inactive-{source}-timeout")
    seconds = minutes_as_seconds(minutes)
    if seconds == 0:
        return {timeout: 0}
    # Turning automatic suspend off in Settings sets this to nothing instead,
    # which a timeout alone would not undo.
    return {timeout: seconds, Key(POWER, f"sleep-inactive-{source}-type"): "suspend"}


SETTINGS = {
    "appearance.dark_mode": DarkMode(),
    "keyboard.repeat_delay_ms": Gsetting(Key(KEYBOARD, "delay"), convert=count),
    "keyboard.repeat_interval_ms": Gsetting(Key(KEYBOARD, "repeat-interval"), convert=count),
    # Most PC keyboards keep their Fn lock in firmware.
    "keyboard.standard_function_keys": NotOnUbuntu(),
    "keyboard.press_and_hold_accents": NotOnUbuntu(),
    "keyboard.remap": MacOSOnly(takes_table=True),
    "keyboard.mac_layout": MacLayout(),
    "shortcuts.app_menus": MacOSOnly(takes_table=True),
    "shortcuts.switch_apps": Shortcut(Key(WM_KEYS, "switch-applications"), backward="switch-applications-backward"),
    "shortcuts.next_window": Shortcut(Key(WM_KEYS, "switch-group"), backward="switch-group-backward"),
    # Toshy turns Cmd+W and Cmd+Q into the apps' own Ctrl+W and the window
    # manager's Alt+F4.
    "shortcuts.close_window": NotOnUbuntu(),
    "shortcuts.minimize_window": Shortcut(Key(WM_KEYS, "minimize")),
    # GNOME cannot hide an app, so this minimizes its window, as Toshy has it.
    "shortcuts.hide_app": Shortcut(Key(WM_KEYS, "minimize")),
    "shortcuts.quit_app": NotOnUbuntu(),
    # Terminals take Ctrl+arrows as word moves: Ghostty sends them as the keys
    # the zshrc and Emacs bind to those. Option+Delete stays itself there, which
    # both take as deleting a word, where Toshy's own Ctrl+W would have Emacs
    # cut its region.
    "shortcuts.previous_word": TextShortcut(gui="C-LEFT", terminal="C-LEFT", selects=True),
    "shortcuts.next_word": TextShortcut(gui="C-RIGHT", terminal="C-RIGHT", selects=True),
    "shortcuts.delete_previous_word": TextShortcut(gui="C-BACKSPACE", terminal="Alt-BACKSPACE"),
    # The overview's search finds apps, files and settings, as Spotlight does.
    "shortcuts.search": Shortcut(Key(SHELL_KEYS, "toggle-overview")),
    # GNOME copies every screenshot to the clipboard as well as saving it, and
    # its screenshot tool, with its options, opens on selecting an area.
    "shortcuts.screenshot": Shortcut(Key(SHELL_KEYS, "screenshot")),
    "shortcuts.screenshot_to_clipboard": Shortcut(Key(SHELL_KEYS, "screenshot")),
    "shortcuts.screenshot_area": Shortcut(Key(SHELL_KEYS, "show-screenshot-ui")),
    "shortcuts.screenshot_area_to_clipboard": Shortcut(Key(SHELL_KEYS, "show-screenshot-ui")),
    "shortcuts.screenshot_options": Shortcut(Key(SHELL_KEYS, "show-screenshot-ui")),
    "shortcuts.mission_control": Shortcut(Key(SHELL_KEYS, "toggle-overview")),
    "shortcuts.app_windows": NotOnUbuntu(),
    "shortcuts.previous_space": Shortcut(Key(WM_KEYS, "switch-to-workspace-left")),
    "shortcuts.next_space": Shortcut(Key(WM_KEYS, "switch-to-workspace-right")),
    "shortcuts.show_desktop": Shortcut(Key(WM_KEYS, "show-desktop")),
    # Toshy sends Ctrl+Space, and Shift+Ctrl+Space, to GNOME's input-source
    # switching, as macOS has them; turned off, they reach apps instead.
    "shortcuts.previous_input_source": Shortcut(
        Key(WM_KEYS, "switch-input-source-backward"), passes_when_off=("shift+ctrl+space",)
    ),
    "shortcuts.next_input_source": Shortcut(Key(WM_KEYS, "switch-input-source"), passes_when_off=("ctrl+space",)),
    # GTK has no autocorrection.
    "text.auto_capitalize": NotOnUbuntu(),
    "text.auto_period": NotOnUbuntu(),
    "text.spelling_correction": NotOnUbuntu(),
    "text.smart_punctuation": NotOnUbuntu(),
    "mouse.speed": Gsetting(Key(MOUSE, "speed"), convert=pointer_speed),
    "mouse.natural_scrolling": Gsetting(Key(MOUSE, "natural-scroll")),
    "mouse.scroll_speed": ScrollSpeed(),
    "mouse.listed_as_keyboards": ListedAsKeyboards(),
    "trackpad.speed": Gsetting(Key(TOUCHPAD, "speed"), convert=pointer_speed),
    "trackpad.natural_scrolling": Gsetting(Key(TOUCHPAD, "natural-scroll")),
    "trackpad.tap_to_click": Gsetting(Key(TOUCHPAD, "tap-to-click")),
    "trackpad.click_pressure": NotOnUbuntu(),
    # GNOME's overlay scroll bars show only while scrolling or under the
    # pointer, which is also the nearest it has to macOS's automatic.
    "scrolling.bars": Gsetting(
        Key(INTERFACE, "overlay-scrolling"),
        convert=choice({"automatic": True, "when_scrolling": True, "always": False}),
    ),
    "scrolling.bar_click": GtkSetting(
        "gtk-primary-button-warps-slider", convert=choice({"page": False, "jump": True}), default=True
    ),
    "windows.title_bar_double_click": Gsetting(
        Key(WM_PREFERENCES, "action-double-click-titlebar"),
        convert=choice({"zoom": "toggle-maximize", "minimize": "minimize", "nothing": "none"}),
    ),
    "windows.prefer_tabs": NotOnUbuntu(),
    # mutter's own tiling. Ubuntu's Tiling Assistant extension tiles dragged
    # windows in its place, as Rectangle does on macOS, and turns this off
    # itself while it runs.
    "windows.edge_tiling": Gsetting(Key(MUTTER, "edge-tiling")),
    "windows.tiled_margins": NotOnUbuntu(),
    "windows.ask_to_keep_changes": NotOnUbuntu(),
    "windows.restore_on_relaunch": NotOnUbuntu(),
    "dock.position": Gsetting(
        Key(DOCK, "dock-position"), convert=choice({"left": "LEFT", "bottom": "BOTTOM", "right": "RIGHT"})
    ),
    "dock.icon_size": Gsetting(Key(DOCK, "dash-max-icon-size"), convert=rounded),
    "dock.autohide": Gsettings(dock_hiding),
    "dock.magnification": NotOnUbuntu(),
    "dock.minimize_effect": NotOnUbuntu(),
    # GNOME always minimizes a window into its app's icon, always marks
    # running apps, and never shows recent ones.
    "dock.minimize_into_app": NotOnUbuntu(),
    "dock.launch_animation": NotOnUbuntu(),
    "dock.running_indicators": NotOnUbuntu(),
    "dock.show_recents": NotOnUbuntu(),
    "spaces.reorder_by_use": NotOnUbuntu(),
    "spaces.group_windows_by_app": NotOnUbuntu(),
    # Files always shows extensions and the path, has no status bar, searches
    # the current folder and opens new windows at home.
    "files.show_extensions": NotOnUbuntu(),
    "files.path_bar": NotOnUbuntu(),
    "files.status_bar": NotOnUbuntu(),
    # Files has only icon and list views, so macOS's other two take the
    # nearer.
    "files.view": Gsetting(
        Key(FILES, "default-folder-viewer"),
        convert=choice({"icons": "icon-view", "list": "list-view", "columns": "list-view", "gallery": "icon-view"}),
    ),
    "files.search_scope": NotOnUbuntu(),
    "files.new_window": NotOnUbuntu(),
    "files.empty_trash_after_30_days": Gsettings(trash_after_30_days),
    "files.drives_on_desktop": Gsetting(Key(DESKTOP_ICONS, "show-volumes"), Key(DESKTOP_ICONS, "show-network-volumes")),
    "files.ds_store_on_external_volumes": NotOnUbuntu(),
    # GNOME's top bar shows these as they are needed.
    "menu_bar.input_menu": NotOnUbuntu(),
    "menu_bar.bluetooth": NotOnUbuntu(),
    "menu_bar.sound": NotOnUbuntu(),
    "menu_bar.user_switcher": NotOnUbuntu(),
    "menu_bar.battery_percentage": Gsetting(Key(INTERFACE, "show-battery-percentage")),
    "clock.show_seconds": Gsetting(Key(INTERFACE, "clock-show-seconds")),
    "clock.show_date": Gsetting(Key(INTERFACE, "clock-show-date")),
    "clock.show_weekday": Gsetting(Key(INTERFACE, "clock-show-weekday")),
    "sound.alert": MacOSOnly(),
    "lock_screen.require_password_after_seconds": Gsettings(screen_lock),
    "devices.open_photos_on_connect": RemovableMedia("x-content/image-dcf"),
    "power.power_nap": NotOnUbuntu(),
    "power.battery.sleep_minutes": Gsettings(partial(suspend_after, "battery")),
    "power.charger.sleep_minutes": Gsettings(partial(suspend_after, "ac")),
    # GNOME blanks the screen after one delay on either power source, which
    # takes the charger's.
    "power.battery.display_sleep_minutes": NotOnUbuntu(),
    "power.charger.display_sleep_minutes": Gsetting(Key(SESSION, "idle-delay"), convert=minutes_as_seconds),
}


# --- Reading settings.toml ---


def load(path: Path) -> list[tuple[str, Any]]:
    """settings.toml's settings for Ubuntu, as (key, value) in file order."""
    with path.open("rb") as file:
        table = tomllib.load(file)
    pairs = list(flatten(table))

    unknown = [key for key, _ in pairs if key not in SETTINGS]
    if unknown:
        sys.exit(f"ubuntu.py: {path.name} has keys with no Ubuntu mapping: {', '.join(unknown)}")
    for key, value in pairs:
        # A table for a setting that takes none can only be per-platform values,
        # so any other name in it is a misspelled platform.
        if isinstance(value, dict) and not getattr(SETTINGS[key], "takes_table", False):
            platforms = sorted(value.keys() - PLATFORMS)
            if platforms:
                sys.exit(f"ubuntu.py: {key} in {path.name} names unknown platforms: {', '.join(platforms)}")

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
    # Shortcuts are gathered first: several can share one keybinding, and each
    # takes its combination from wherever else GNOME binds it.
    shortcuts: dict[Shortcut, list[tuple[str, Any]]] = {}
    # Toshy's slices are written whole, from every setting that has rules there.
    toshy = Toshy()
    for key, value in settings:
        entry = SETTINGS[key]
        if isinstance(entry, Shortcut):
            shortcuts.setdefault(entry, []).append((key, value))
            continue
        try:
            if isinstance(entry, (MacLayout, ListedAsKeyboards, TextShortcut)):
                entry.add(key, value, toshy)
                continue
            # Gathered whole before any is kept, so a setting skipped partway
            # through is not half applied.
            found = list(entry.changes(value, live))
        except SettingError as error:
            sys.exit(f"ubuntu.py: {key} in settings.toml: {error}")
        except Unavailable as error:
            print(f"ubuntu.py: skipping {key}: {error}", file=sys.stderr)
            continue
        changes.extend((key, change) for change in found)
    try:
        add_shortcut_rules(shortcuts, toshy)
        changes.extend(keybinding_changes(shortcuts, live, through_toshy=toshy.installed))
    except SettingError as error:
        sys.exit(f"ubuntu.py: shortcuts in settings.toml: {error}")
    except Unavailable as error:
        print(f"ubuntu.py: skipping shortcuts: {error}", file=sys.stderr)
    try:
        changes.extend(list(toshy.changes()))
    except Unavailable as error:
        print(f"ubuntu.py: skipping Toshy's rules: {error}", file=sys.stderr)
    return changes


def check(changes: list[tuple[str, Change]]) -> int:
    for key, change in changes:
        print(f"{key}: {change.target} is {show(change.have)}, settings.toml wants {show(change.want)}")
    return 1 if changes else 0


def apply(changes: list[tuple[str, Change]]) -> int:
    if not changes:
        print("ubuntu.py: GNOME already matches settings.toml")
        return 0

    # dconf saves settings through the session bus. Without one, as under
    # sudo -u or cron, GSettings drops every write with no more than a warning.
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error as error:
        sys.exit(f"ubuntu.py: dconf cannot save settings without a session bus: {error.message}")

    # One failed write should not stop the rest, or keep those before it from
    # reaching dconf.
    written, failed = [], []
    for key, change in changes:
        print(f"{key}: {change.target} {show(change.have)} -> {show(change.want)}")
        try:
            change.write()
            written.append(change)
        except (WriteError, Unavailable, OSError, TypeError, OverflowError) as error:
            print(f"ubuntu.py: {error}", file=sys.stderr)
            failed.append(key)
    # GSettings hands writes to dconf in the background, so they could be lost
    # if this exited first.
    Gio.Settings.sync()

    for command in dict.fromkeys(change.restart for change in written if change.restart):
        restart(command)
    for key, change in changes:
        if change in written and change.takes_effect:
            print(f"ubuntu.py: {key} takes effect {change.takes_effect}")
    if failed:
        print(f"ubuntu.py: could not apply {', '.join(dict.fromkeys(failed))}", file=sys.stderr)
        return 1
    return 0


# --- Helpers ---


def restart(command: tuple[str, ...]) -> None:
    # Toshy puts its commands in ~/.local/bin, which a shell may not have on
    # its PATH yet.
    program = shutil.which(command[0]) or shutil.which(command[0], path=str(Path.home() / ".local/bin"))
    if program is None:
        print(f"ubuntu.py: cannot find {command[0]}, so restart it yourself", file=sys.stderr)
        return
    print("+", " ".join(command), file=sys.stderr)
    subprocess.run([program, *command[1:]], check=False)


def same(have: Any, want: Any) -> bool:
    if isinstance(want, float) and isinstance(have, (int, float)):
        return math.isclose(have, want)
    return have == want


def show(value: Any) -> str:
    if value is MISSING:
        return "unset"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(show(item) for item in value) + "]"
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply settings.toml to GNOME, or report where GNOME differs from it.")
    parser.add_argument("command", choices=["check", "apply"])
    args = parser.parse_args()
    if os.geteuid() == 0:
        sys.exit("ubuntu.py: run this as yourself, not root: root's settings are its own, not yours.")
    # GSettings applies Ubuntu's own defaults, such as the Dock on the left,
    # only for the desktop this names. A shell outside the session, such as
    # over SSH, lacks it and would compare against GNOME's defaults instead.
    if not os.environ.get("XDG_CURRENT_DESKTOP"):
        os.environ["XDG_CURRENT_DESKTOP"] = UBUNTU_DESKTOP

    changes = find_changes(load(SETTINGS_FILE), Live())
    if args.command == "check":
        return check(changes)
    return apply(changes)


if __name__ == "__main__":
    sys.exit(main())
