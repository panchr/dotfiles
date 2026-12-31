---
id: dot-cfwo
status: closed
deps: []
links: [dot-97qi]
created: 2026-12-22T02:28:32Z
type: chore
priority: 3
assignee: Rushy Panchal
tags: [ubuntu, bootstrap]
---
# bootstrap: decide whether Kali runs the mise component

Only macOS lists the mise component in init.sh, as it has since the components were split (e9fd3aa), so on Ubuntu and Kali ~/.config/mise/config.toml is never linked and the tools components/mise/mise.toml pins, tk among them, are not installed: `tk` is missing on the Ubuntu desktop. install-packages.sh does install mise itself there. Either add mise to those lists or record why they leave it out. Discovered from dot-97qi.

## Notes

**2026-12-31T21:15:01Z**

Ubuntu now runs the mise component: init.sh lists it, and components/mise/setup.sh adds ~/.local/bin to PATH, since a fresh machine's shell cannot find the mise that install-packages.sh has just put there. No reason was recorded for leaving it out: before e9fd3aa the mise setup sat in an init.sh that assumed macOS, and that commit gave Ubuntu its own component list without it. Applied on the Ubuntu desktop. Kali is still undecided: install-packages.sh does not install mise there, so listing the component needs that too.

**2026-12-31T21:16:38Z**

Decided: Kali does without mise, as nothing there needs the tools it pins. macOS and Ubuntu both run the component by default.
