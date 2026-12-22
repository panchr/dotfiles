---
id: dot-exu3
status: open
deps: []
links: [dot-97qi]
created: 2026-12-22T02:28:32Z
type: task
priority: 3
assignee: Rushy Panchal
tags: [ubuntu, system-settings]
---
# system-settings: choose Ubuntu mouse and trackpad speeds

settings.toml gives mouse.speed and trackpad.speed macOS values only, so Ubuntu keeps GNOME's default of 0. ubuntu.py maps both onto the speed key of org.gnome.desktop.peripherals.mouse and touchpad, which runs from -1 to 1 and does not convert from macOS's scale, so each needs a value picked by feel in Settings > Mouse & Touchpad, then written as `ubuntu = <value>` beside macos in its table. Discovered from dot-97qi.
