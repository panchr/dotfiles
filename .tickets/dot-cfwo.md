---
id: dot-cfwo
status: open
deps: []
links: [dot-97qi]
created: 2026-12-22T02:28:32Z
type: chore
priority: 3
assignee: Rushy Panchal
tags: [ubuntu, bootstrap]
---
# bootstrap: decide whether Ubuntu and Kali run the mise component

Only macOS lists the mise component in init.sh, as it has since the components were split (e9fd3aa), so on Ubuntu and Kali ~/.config/mise/config.toml is never linked and the tools components/mise/mise.toml pins, tk among them, are not installed: `tk` is missing on the Ubuntu desktop. install-packages.sh does install mise itself there. Either add mise to those lists or record why they leave it out. Discovered from dot-97qi.
