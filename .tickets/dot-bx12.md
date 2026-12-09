---
id: dot-bx12
status: closed
deps: []
links: [dotfiles-wla]
created: 2026-12-09T04:29:00Z
type: chore
priority: 3
assignee: Rushy Panchal
tags: [bootstrap]
---
# bootstrap: drop init-full.sh, which forwards flags init.sh no longer reads

init-full.sh calls `init.sh --agents --misc`, but be81da4 removed those flags, so it is now just an alias for init.sh. Discovered while adding the Kali path to init.sh.


## Notes

**2026-12-09T05:59:05Z**

Removed init-full.sh in the bootstrap component refactor; init.sh now runs each platform's component list.
