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
