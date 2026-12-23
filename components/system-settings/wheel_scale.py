#!/usr/bin/python3
"""Scale every mouse wheel's scrolling by a factor, which GNOME has no setting for.

Each mouse is grabbed and stood in for by a virtual twin with its name and ids,
so that GNOME's mouse settings and Toshy's device list apply to the twin as
they did to the mouse. Every event passes through as it came except the
wheel's, which are scaled in high-resolution units, 120 to a notch, carrying
the fractions over so that no movement is lost. ubuntu.py runs this as a
systemd user service for settings.toml's mouse.scroll_speed.

Usage: wheel_scale.py FACTOR
"""

import argparse
import asyncio
import errno
import sys

import evdev
from evdev import ecodes

# The phys of this script's twins, which tells them from the mice they stand
# in for, and python-evdev's default one, which other remappers' virtual
# devices carry, Toshy's among them.
PHYS = "dotfiles-wheel-scale"
OTHER_VIRTUAL_PHYS = "py-evdev-uinput"
NOTCH = 120
# Each wheel's notch-counting axis, by its high-resolution one.
WHEELS = {ecodes.REL_WHEEL_HI_RES: ecodes.REL_WHEEL, ecodes.REL_HWHEEL_HI_RES: ecodes.REL_HWHEEL}
HIGH_RESOLUTION = {low: high for high, low in WHEELS.items()}
# How often to look for mice plugged in since.
RESCAN_SECONDS = 2


class Wheel:
    """One wheel axis, scaled."""

    def __init__(self, factor: float) -> None:
        self.factor = factor
        # Of a high-resolution unit, which earlier scaling left over.
        self.fraction = 0.0
        # High-resolution units sent since the last whole notch.
        self.toward_notch = 0

    def scale(self, movement: int) -> tuple[int, int]:
        """The movement scaled, in high-resolution units, and the notches it
        completes, which the notch-counting axis reports."""
        exact = movement * self.factor + self.fraction
        scaled = int(exact)
        self.fraction = exact - scaled
        self.toward_notch += scaled
        notches = int(self.toward_notch / NOTCH)
        self.toward_notch -= notches * NOTCH
        return scaled, notches


class Scaler:
    """Turns one mouse's events into its twin's."""

    def __init__(self, factor: float, axes: set[int]) -> None:
        self.wheels = {high: Wheel(factor) for high in WHEELS}
        # A wheel that reports no high-resolution movement moves by its
        # notches alone; one that does reports both, and its notches follow
        # from the scaled movement instead.
        self.notches_only = {low for high, low in WHEELS.items() if low in axes and high not in axes}

    def translate(self, kind: int, code: int, value: int) -> list[tuple[int, int, int]]:
        if kind == ecodes.EV_SYN and code == ecodes.SYN_DROPPED:
            # The twin's reader asks the twin to catch up, which it cannot.
            return []
        if kind != ecodes.EV_REL:
            return [(kind, code, value)]
        if code in WHEELS:
            return self.scaled(code, value)
        if code in HIGH_RESOLUTION:
            return self.scaled(HIGH_RESOLUTION[code], value * NOTCH) if code in self.notches_only else []
        return [(kind, code, value)]

    def scaled(self, high: int, movement: int) -> list[tuple[int, int, int]]:
        scaled, notches = self.wheels[high].scale(movement)
        events = [(ecodes.EV_REL, high, scaled)] if scaled else []
        return events + ([(ecodes.EV_REL, WHEELS[high], notches)] if notches else [])


def is_mouse(device: evdev.InputDevice) -> bool:
    """Whether device is a physical mouse with a wheel. Virtual devices, this
    script's twins among them, carry no phys or a made-up one."""
    capabilities = device.capabilities()
    axes = set(capabilities.get(ecodes.EV_REL, []))
    return (
        {ecodes.REL_X, ecodes.REL_Y, ecodes.REL_WHEEL} <= axes
        and ecodes.BTN_LEFT in capabilities.get(ecodes.EV_KEY, [])
        and device.phys not in ("", PHYS, OTHER_VIRTUAL_PHYS)
    )


def twin_for(device: evdev.InputDevice) -> evdev.UInput:
    capabilities = device.capabilities()
    # GNOME sets keyboard lights on keyboards, which a combined mouse and
    # keyboard such as the G502 counts as, and nothing here would read them.
    for kind in (ecodes.EV_SYN, ecodes.EV_FF, ecodes.EV_LED):
        capabilities.pop(kind, None)
    axes = set(capabilities[ecodes.EV_REL])
    capabilities[ecodes.EV_REL] = sorted(axes | {HIGH_RESOLUTION[low] for low in axes & HIGH_RESOLUTION.keys()})
    info = device.info
    return evdev.UInput(
        capabilities,
        name=device.name,
        vendor=info.vendor,
        product=info.product,
        version=info.version,
        bustype=info.bustype,
        phys=PHYS,
        input_props=device.input_props(),
    )


async def relay(device: evdev.InputDevice, factor: float) -> None:
    """Stands a twin in for device until it goes away. Closing the device, as
    happens too if this process ends, releases it to the desktop."""
    try:
        device.grab()
        twin = twin_for(device)
    except BaseException:
        device.close()
        raise
    log(f"scaling the wheel of {device.name!r} ({device.path}) by {factor}")
    scaler = Scaler(factor, set(device.capabilities().get(ecodes.EV_REL, [])))
    try:
        async for event in device.async_read_loop():
            for kind, code, value in scaler.translate(event.type, event.code, event.value):
                twin.write(kind, code, value)
    finally:
        twin.close()
        device.close()


async def scale_mice(factor: float) -> None:
    relays: dict[str, asyncio.Task] = {}
    # Devices that are no mice, or that another program holds, until they go.
    passed_over: set[str] = set()
    while True:
        paths = set(evdev.list_devices())
        passed_over &= paths
        for path, task in list(relays.items()):
            if not task.done():
                continue
            del relays[path]
            error = task.exception()
            if isinstance(error, OSError) and error.errno == errno.EBUSY:
                log(f"{path} is held by another program, so its wheel is not scaled")
                passed_over.add(path)
            elif error is not None and path in paths:
                log(f"stopped scaling {path}: {error!r}")
        for path in sorted(paths - passed_over - relays.keys()):
            try:
                device = evdev.InputDevice(path)
            except OSError:
                # Gone already, or not this user's to read.
                continue
            if not is_mouse(device):
                device.close()
                passed_over.add(path)
                continue
            relays[path] = asyncio.create_task(relay(device, factor))
        await asyncio.sleep(RESCAN_SECONDS)


def log(message: str) -> None:
    print(f"wheel_scale.py: {message}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("factor", type=float, help="how far the wheel scrolls, against the desktop's own distance")
    factor = parser.parse_args().factor
    if not factor > 0:
        sys.exit("wheel_scale.py: the factor must be above 0")
    asyncio.run(scale_mice(factor))
    return 0


if __name__ == "__main__":
    sys.exit(main())
