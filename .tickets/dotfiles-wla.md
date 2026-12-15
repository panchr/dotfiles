---
id: dotfiles-wla
status: closed
deps: []
links: [dot-bx12, dot-ivmv]
created: 2026-02-25T12:27:42Z
type: task
priority: 1
---
# Reorganize bootstrap scripts

Clean up and reorganize the bootstrap scripts in the bootstrap/ directory for better maintainability and clarity.

## Notes

**2026-12-09T05:59:05Z**

Done: bootstrap is now organized into components (bootstrap/components/<name>.sh), each a standalone script for one tool's installs and config. init.sh lists the components per platform (macOS, Kali, Ubuntu), and install-packages.sh keeps one package list per platform.
