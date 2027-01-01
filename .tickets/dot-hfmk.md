---
id: dot-hfmk
status: open
deps: []
links: []
created: 2027-01-01T00:36:09Z
type: bug
priority: 2
assignee: Rushy Panchal
tags: [bootstrap]
---
# bootstrap: install gh and shellcheck on Ubuntu

Both come only from the Brewfile, so Ubuntu has neither from the bootstrap. mise has versions of both installed and puts their shims on PATH, but components/mise/mise.toml sets no version, so each fails with 'No version is set for shim'. Pinning them in mise.toml would give macOS and Ubuntu the same versions, as with cloudflare-speed-cli; the Brewfile entries would then go. Found while fetching Ghostty's source for the scroll-speed fix (557daeb).

