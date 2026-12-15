---
id: dot-sk6f
status: open
deps: []
links: []
created: 2026-12-09T04:29:11Z
type: bug
priority: 3
assignee: Rushy Panchal
tags: [kali, claude, opencode]
---
# kali: agent notification hooks call noti, which Kali does not ship

components/claude/settings.json's Notification hook and components/opencode/plugin/notification.js both run noti, which the Brewfile installs on macOS. Kali has no noti package, so there the hook errors and the plugin's shell call fails instead of notifying. Options: install noti's Linux release binary in install-packages.sh's Kali branch, or fall back to notify-send. Discovered while adding the Kali path to init.sh.

