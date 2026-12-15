---
id: dot-nqak
status: open
deps: []
links: [dot-ivmv]
created: 2026-12-15T02:20:49Z
type: chore
priority: 4
assignee: Claude
tags: [bootstrap, emacs]
---
# bootstrap: init-vanilla-emacs.sh links an emacs.d the repository does not have

init-vanilla-emacs.sh falls back to linking $CONFIG_DIR/emacs.d to ~/.emacs.d, but no emacs.d exists in the repository, and no component or doc calls the script. Remove it, or give it a real target. Discovered from dot-ivmv.

