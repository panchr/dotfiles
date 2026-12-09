#!/bin/bash
#
# OpenCode: its config, agents, plugins and commands, and on Linux the CLI
# itself. macOS gets the CLI from the Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib.sh"

if [ "$PLATFORM" != macos ]; then
	# The CLI updates itself in place, so it is only installed once. Left alone,
	# the installer appends to ~/.zshrc, which is the repository's copy once the
	# zsh component links it, so its binary is linked next to Claude's instead
	# and one PATH entry covers both.
	if [ ! -x ~/.opencode/bin/opencode ]; then
		curl -fsSL https://opencode.ai/install | bash -s -- --no-modify-path
	fi
	mkdir -p ~/.local/bin
	ln -s -f ~/.opencode/bin/opencode ~/.local/bin/opencode
fi

mkdir -p ~/.config/opencode
ln -s -f "$CONFIG_DIR/opencode/opencode.jsonc" ~/.config/opencode/opencode.jsonc
ln -s -f "$CONFIG_DIR/claude/CLAUDE.md" ~/.config/opencode/AGENTS.md
link_files_into "$CONFIG_DIR/opencode/agent" ~/.config/opencode/agent
link_files_into "$CONFIG_DIR/claude/guidelines" ~/.config/opencode/guidelines
link_files_into "$CONFIG_DIR/opencode/plugin" ~/.config/opencode/plugin
link_files_into "$CONFIG_DIR/opencode/command" ~/.config/opencode/command
