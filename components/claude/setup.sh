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

# Ubuntu's AppArmor keeps unprivileged programs out of user namespaces. Its own
# bwrap-userns-restrict profile lets bubblewrap make one but takes every
# capability from what bubblewrap runs, so the sandbox's seccomp helper cannot
# set up its nested namespace and every sandboxed command fails. Both profiles
# are named bwrap and Ubuntu's file sorts after this one, so it is disabled, or
# it would take over again at the next boot.
userns_restriction=/proc/sys/kernel/apparmor_restrict_unprivileged_userns
if [ -r "$userns_restriction" ] && [ "$(<"$userns_restriction")" = 1 ] &&
	{ ! cmp -s "$COMPONENTS_DIR/claude/apparmor-bwrap" /etc/apparmor.d/bwrap ||
		[ ! -L /etc/apparmor.d/disable/bwrap-userns-restrict ]; }; then
	sudo install -m 0644 "$COMPONENTS_DIR/claude/apparmor-bwrap" /etc/apparmor.d/bwrap
	sudo ln -s -f /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/disable/bwrap-userns-restrict
	sudo apparmor_parser -r /etc/apparmor.d/bwrap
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
