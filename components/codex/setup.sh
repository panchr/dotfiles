#!/bin/bash
#
# Codex, OpenAI's coding agent, on Ubuntu. The Mac's CLI comes from the
# Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform ubuntu

# The CLI updates itself in place, so it is only installed once, into
# ~/.local/bin, which zshenv puts on PATH. The installer appends that directory
# to ~/.zshrc, the repository's copy once the zsh component links it, unless it
# is on PATH already and no npm or bun install of Codex is, so it runs with a
# PATH of that directory and the system's own, where it finds everything it
# needs. CODEX_NON_INTERACTIVE keeps it from offering to start Codex.
if [ ! -x ~/.local/bin/codex ]; then
	curl -fsSL https://chatgpt.com/codex/install.sh |
		PATH="$HOME/.local/bin:/usr/bin:/bin" CODEX_NON_INTERACTIVE=1 sh
fi
