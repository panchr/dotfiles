---
id: dot-sxp5
status: in_progress
deps: []
links: [dot-97qi]
created: 2026-12-22T03:02:04Z
type: feature
priority: 2
assignee: Rushy Panchal
tags: [ubuntu, system-settings]
---
# system-settings: make a Mac keyboard work as on a Mac on Ubuntu, through Toshy

Make the Keychron's Command and Option keys act as on a Mac in every Ubuntu app: Cmd+C/V and the like in GUI apps and Ghostty, Option+Left/Right moving by word, and the settings.toml shortcuts. Toshy, a key remapper, does the translating: components/system-settings/setup.sh installs it at a pinned release, and ubuntu.py writes its kbtype_override slice (keyboard.mac_layout) and user_apps slice (rules for the shortcuts, and the new previous_word, next_word and delete_previous_word). GNOME binds each shortcut to its combination with Super, cmd's or added, which Toshy sends, so Ctrl+arrows and F11 stay with apps. Discovered from dot-97qi.


## Notes

**2026-12-22T03:11:54Z**

Code is in and checked: generated slices compile in a copy of Toshy_v26.12.2's default config, every rule parses with xwaykeyz, a second run changes nothing, and key sequences simulated through xwaykeyz's test harness with Toshy's Apple-keyboard modmaps give the intended output (Ctrl+Space reaching apps, Cmd+Shift+Tab cycling backward, Option+Left as Ctrl+Left, Cmd+C as Ghostty's copy). Not yet run on this desktop: Toshy's installer needs sudo and answers, so the user runs components/system-settings/setup.sh, from any terminal, SSH included: it installs Toshy's window extension (Xremap's) from extensions.gnome.org itself rather than through GNOME's dialog, which auto mode kept me from trying here. Then a logout and login. Known gaps: Ghostty's own super+i binding gets Ctrl+I under Toshy, and Toshy's Cmd+F3 sends Super+D, which show-desktop no longer binds.

**2026-12-22T03:52:24Z**

Installed on this desktop through setup.sh: Toshy_v26.12.2 runs and grabs the Keychron, ubuntu.py wrote both slices, and ubuntu.py check passes. Its only prompt left was the code acknowledging that the Xremap extension is not loaded yet, which Toshy has no flag for. Still to confirm after the next login: the extension loads and the keys behave as intended.

**2026-12-22T05:53:03Z**

The Keychron's labelled F3 (Mission Control) and F4 (Launchpad) keys did nothing: Linux names them XF86LaunchA and XF86LaunchB (KEY_SCALE and KEY_ALL_APPLICATIONS, which the Keychron declares), and GNOME bound neither. ubuntu.py's LABELLED_KEYS now adds them to toggle-overview and toggle-application-view, which drops GNOME's Super+A, as macOS gives Launchpad no shortcut. Applied, and check passes. Whether the Keychron's F3 really sends KEY_SCALE is not yet confirmed by a key press.

**2026-12-22T06:28:49Z**

Toshy grabbed the Logitech G502 too: it is one device that is both mouse and keyboard, so every movement and scroll went through Python. The log showed the kernel dropping G502 events that Toshy had not read in time, and Toshy's virtual device has no high-resolution wheel. The new mouse.listed_as_keyboards setting names such mice, and ubuntu.py writes a devices_api(ignore_devices=...) call into the kbtype_override slice, which replaces the empty one in Toshy's keymapper_api slice (checked against xwaykeyz's devices_api). Applied, and Toshy restarted. The user has logged in again since the install (a Wayland session from 22:04 local time) and GNOME now has the Xremap extension enabled, but the screen was locked during the check, so whether the extension goes ACTIVE, Toshy grabs only the Keychron, and the G502 scrolls naturally is still unconfirmed.

**2026-12-23T05:00:33Z**

Checked after a reboot: the Xremap extension is ACTIVE, Toshy holds an exclusive grab on the Keychron and none on the G502 (probed with EVIOCGRAB, which gave EBUSY for the Keychron only), so mouse.listed_as_keyboards works. Toshy's journal is no guide to grabs: xwaykeyz's output is block-buffered there and lands hours late. With the G502 reaching GNOME directly it scrolled naturally, and the user wants its wheel the classic way, so scrolling.natural became trackpad.natural_scrolling and mouse.natural_scrolling. Still to confirm by hand: F3 and F4, and the Mac shortcuts with the extension active.

**2026-12-24T16:47:00Z**

Toshy's config service restarted every five seconds while SSH'd into citadel: its units start with default.target, which the lingering systemd instance reaches at boot and on every SSH login, where Toshy finds no desktop and exits. After a desktop logout it also kept remapping the Keychron for whoever logged in next. setup.sh's bind_toshy_to_desktop now rewrites the release's toshy-config and toshy-session-monitor units before the installer copies them: After=, PartOf= and Requisite=graphical-session.target, and WantedBy=graphical-session.target, since systemd ignores [Install] in drop-ins (checked on systemd 259). Applied to citadel's existing install by hand, with the same function and toshy-systemd-setup: over SSH both stay stopped and a start fails at once. Still to confirm at the next desktop login: Toshy starts with GNOME and stops at logout.
