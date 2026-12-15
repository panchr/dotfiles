#!/bin/bash
#
# Claude Code: its settings, CLAUDE.md, commands, agents and guidelines, and on
# Linux the CLI itself. macOS gets the CLI from the Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

# The CLI updates itself in place, so it is only installed once.
if [ "$PLATFORM" != macos ] && [ ! -x ~/.local/bin/claude ]; then
	curl -fsSL https://claude.ai/install.sh | bash
fi

mkdir -p ~/.claude
ln -s -f "$COMPONENTS_DIR/claude/settings.json" ~/.claude/settings.json
ln -s -f "$COMPONENTS_DIR/claude/CLAUDE.md" ~/.claude/CLAUDE.md
ln -s -f "$COMPONENTS_DIR/claude/statusline.sh" ~/.claude/statusline.sh
link_files_into "$COMPONENTS_DIR/claude/commands" ~/.claude/commands
link_files_into "$COMPONENTS_DIR/claude/agents" ~/.claude/agents
link_files_into "$COMPONENTS_DIR/claude/guidelines" ~/.claude/guidelines

# Prevent Claude from prompting on basic settings.
if [ -f ~/.claude.json ]; then
	jq '.theme = "dark" | .hasCompletedOnboarding = true' ~/.claude.json >~/.claude.json.tmp && mv -f ~/.claude.json.tmp ~/.claude.json
else
	echo '{"theme": "dark", "hasCompletedOnboarding": true}' >~/.claude.json
fi
