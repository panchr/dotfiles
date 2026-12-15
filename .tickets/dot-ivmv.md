---
id: dot-ivmv
status: closed
deps: []
links: [dotfiles-wla, dot-nqak]
created: 2026-12-15T02:15:40Z
type: chore
priority: 2
assignee: Claude
tags: [bootstrap]
---
# Move each component's config next to its setup script under components/

A component's setup script lives in bootstrap/components/<name>.sh while its config sits in a root-level folder (ghostty/, zsh/, claude/, ...) or in misc/. Put both in components/<name>/: the script as setup.sh beside the files it links, so one folder holds everything about a tool. Existing machines must recover by re-running bootstrap/init.sh after pulling.


## Notes

**2026-12-15T02:20:49Z**

Done: each component is now components/<name>/ with its setup.sh beside the config it links; misc/ and the root tool folders are gone. On a simulated existing machine, a pull alone left every link dangling and git's include pointing at a missing file; re-running the components re-pointed all links, replaced ghostty's dangling directory link (now ln -n), dropped the stale include, and reused the zsh submodules' git dirs. git leaves the old submodule checkouts in zsh/, which the user removes once.
