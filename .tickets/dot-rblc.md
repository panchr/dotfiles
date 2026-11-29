---
id: dot-rblc
status: open
deps: []
links: []
created: 2026-11-29T05:24:59Z
type: bug
priority: 3
assignee: Rushy Panchal
tags: [tmux]
---
# tmux: resurrect's save binding clobbers prefix C-s split

tmux.conf binds ^S to split-window, but tpm loads tmux-resurrect afterwards and rebinds prefix C-s to its save script (confirmed via `tmux list-keys -T prefix C-s` on the live server), so prefix C-s never splits. Either move resurrect's save key with @resurrect-save or drop the ^S split binding (prefix s still splits). Discovered while turning off continuum auto-restore.

