---
id: dot-97qi
status: closed
deps: []
links: [dot-exu3, dot-cfwo, dot-sxp5]
created: 2026-12-22T01:57:42Z
type: feature
priority: 2
assignee: Rushy Panchal
tags: [ubuntu, system-settings]
---
# system-settings: apply settings.toml on Ubuntu

Add components/system-settings/ubuntu.py beside macos.py. It should read the same settings.toml and apply it through gsettings (GNOME on Ubuntu Desktop), with the same check and apply commands. Then add system-settings to init.sh's ubuntu list, and give setup.sh a case for Ubuntu. Also add it to init.sh's desktop_components, so a server or headless VM, which has no GNOME session to configure, skips it.

Like macos.py, it must map every key, or mark the key as having no equivalent (the counterpart of macos.py's NotOnMacOS), so that settings.toml stays the one source of truth. Most macOS-only keys need that mark, among them files.ds_store_on_external_volumes, windows.prefer_tabs, windows.tiled_margins, dock.minimize_into_app, spaces.reorder_by_use, devices.open_photos_on_connect, keyboard.press_and_hold_accents, keyboard.standard_function_keys (Fn lock lives in firmware on most PC laptops), text.* and menu_bar.input_menu.

Candidate GNOME equivalents, recalled rather than checked, so verify each on 26.04:

- appearance.dark_mode: org.gnome.desktop.interface color-scheme.
- keyboard.repeat_delay_ms and repeat_interval_ms: org.gnome.desktop.peripherals.keyboard delay and repeat-interval, already in ms.
- shortcuts.*: org.gnome.desktop.wm.keybindings (switch-applications, switch-group, close, minimize, switch-to-workspace-left and -right, show-desktop, switch-input-source and switch-input-source-backward) and org.gnome.shell.keybindings (screenshot, show-screenshot-ui, toggle-overview). settings.toml writes combinations with macOS's modifiers, so ubuntu.py has to choose which key stands in for cmd, such as Super. GNOME already binds Super+Tab to switch apps, which matches cmd+tab, but it also binds Super+Space to switching input sources, which would clash with search = "cmd+space". hide_app has no GNOME equivalent. In settings.toml, close_window and quit_app are app-level shortcuts (cmd+w often closes a tab), which a window-manager binding would not match.
- scrolling.natural: natural-scroll in both org.gnome.desktop.peripherals.touchpad and peripherals.mouse.
- trackpad.tap_to_click: org.gnome.desktop.peripherals.touchpad tap-to-click.
- windows.title_bar_double_click: org.gnome.desktop.wm.preferences action-double-click-titlebar.
- windows.edge_tiling: org.gnome.mutter edge-tiling.
- dock.*: org.gnome.shell.extensions.dash-to-dock (dock-position, dash-max-icon-size, dock-fixed).
- files.view: org.gnome.nautilus.preferences default-folder-viewer.
- files.empty_trash_after_30_days: org.gnome.desktop.privacy remove-old-trash-files and old-files-age.
- menu_bar.battery_percentage and clock.*: org.gnome.desktop.interface show-battery-percentage, clock-show-seconds, clock-show-date and clock-show-weekday.
- lock_screen.require_password_after_seconds: org.gnome.desktop.screensaver lock-enabled and lock-delay.
- power.*.sleep_minutes: org.gnome.settings-daemon.plugins.power sleep-inactive-battery-timeout and sleep-inactive-ac-timeout, in seconds.

keyboard.remap is macOS-only by request (it is written as [keyboard.remap.macos]), so Ubuntu leaves Caps Lock alone. shortcuts.app_menus is macOS-only in the same way. ubuntu.py still has to recognize the key, since the unknown-key check runs before per-platform values are resolved, but it applies nothing for it.

mouse.speed and trackpad.speed need ubuntu entries in their per-platform tables, since GNOME's speed runs from -1 to 1.

Kali's components/natural-scrolling stays separate: it targets Xorg under Xfce, not GNOME.


## Notes

**2026-12-22T02:38:40Z**

Added ubuntu.py, which applies settings.toml through GSettings on Ubuntu's own Python (PyGObject), with check and apply, and wired it into setup.sh and init.sh as a desktop component. Super stands in for cmd. A shortcut's GNOME keybinding is set to exactly its combinations, and each combination is taken from any other keybinding holding it (Super+M from the notification list, Shift+Super+3-5 from the dock, custom shortcuts too). windows.edge_tiling maps to mutter's own tiling only, as Ubuntu's Tiling Assistant plays Rectangle's part; GNOME has one screen-blank delay, so it takes the charger's. Ctrl+arrows and F11 stay bound as on the Mac, by the user's decision, though apps on Ubuntu lose them. Pointer speeds still need Ubuntu values (dot-exu3).
