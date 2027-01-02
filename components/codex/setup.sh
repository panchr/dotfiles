#!/bin/bash
#
# Codex, OpenAI's coding agent, on Ubuntu. The Mac's CLI comes from the
# Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform ubuntu

# The CLI updates itself in place, so it is only installed once, into
# ~/.local/bin, which zshenv puts on PATH. Unless the installer finds that
# directory on PATH already, it appends it to ~/.zshrc, which is the
# repository's copy once the zsh component links it, so it is run with the
# directory on PATH. CODEX_NON_INTERACTIVE keeps it from offering to start Codex
# once it has installed it.
if [ ! -x ~/.local/bin/codex ]; then
	curl -fsSL https://chatgpt.com/codex/install.sh |
		PATH="$HOME/.local/bin:$PATH" CODEX_NON_INTERACTIVE=1 sh
fi
