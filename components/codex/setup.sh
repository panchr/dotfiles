#!/bin/bash
#
# Codex, OpenAI's coding agent: its config, and on Ubuntu the CLI itself. macOS
# gets the CLI from the Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos ubuntu

# The CLI updates itself in place, so it is only installed once, into
# ~/.local/bin, which zshenv puts on PATH. The installer appends that directory
# to ~/.zshrc, the repository's copy once the zsh component links it, unless it
# is on PATH already and no npm or bun install of Codex is, so it runs with a
# PATH of that directory and the system's own, where it finds everything it
# needs. CODEX_NON_INTERACTIVE keeps it from offering to start Codex.
if [ "$PLATFORM" != macos ] && [ ! -x ~/.local/bin/codex ]; then
	curl -fsSL https://chatgpt.com/codex/install.sh |
		PATH="$HOME/.local/bin:/usr/bin:/bin" CODEX_NON_INTERACTIVE=1 sh
fi

# Codex saves what it is told on this machine, such as the projects it trusts
# and the model /model picks, to ~/.codex/config.toml, so linking that file would
# put them in the repository. It reads the system's config beneath that one, so
# the repository's is linked there, and what this machine saves overrides it.
if [ "$(readlink /etc/codex/config.toml)" != "$COMPONENTS_DIR/codex/config.toml" ]; then
	sudo mkdir -p /etc/codex
	sudo ln -s -f "$COMPONENTS_DIR/codex/config.toml" /etc/codex/config.toml
fi
