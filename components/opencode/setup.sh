#!/bin/bash
#
# OpenCode: its config, agents, plugins and commands, and on Linux the CLI
# itself. macOS gets the CLI from the Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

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
ln -s -f "$COMPONENTS_DIR/opencode/opencode.jsonc" ~/.config/opencode/opencode.jsonc
# OpenCode reads opencode.json alongside opencode.jsonc, so Kali's own settings,
# such as the Ghidra MCP server, go in a file that only Kali links.
if [ "$PLATFORM" = kali ]; then
	ln -s -f "$COMPONENTS_DIR/opencode/opencode.kali.json" ~/.config/opencode/opencode.json
fi
ln -s -f "$COMPONENTS_DIR/claude/CLAUDE.md" ~/.config/opencode/AGENTS.md
link_files_into "$COMPONENTS_DIR/opencode/agent" ~/.config/opencode/agent
link_files_into "$COMPONENTS_DIR/claude/guidelines" ~/.config/opencode/guidelines
link_files_into "$COMPONENTS_DIR/opencode/plugin" ~/.config/opencode/plugin
link_files_into "$COMPONENTS_DIR/opencode/command" ~/.config/opencode/command
