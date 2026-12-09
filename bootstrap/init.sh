#!/bin/bash
#
# init.sh sets up configuration, installing packages first with
# install-packages.sh. Kali only gets zsh, Doom, the coding agents and an
# opaque terminal; everything after the Kali branch below assumes macOS.
#
# Note the script may need to be run twice, once zshenv and zshrc are setup.

set -euxo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
CONFIG_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd -P)

readonly INIT_DOOM="${INIT_DOOM:-1}"

is_kali() {
	[ -r /etc/os-release ] && (. /etc/os-release && [ "${ID:-}" = kali ])
}

# link_files_into symlinks every regular file in directory $1 into directory $2.
link_files_into() {
	local src_dir=$1 dest_dir=$2 file
	mkdir -p "$dest_dir"
	for file in "$src_dir"/*; do
		if [ -f "$file" ]; then
			ln -s -f "$file" "$dest_dir/"
		fi
	done
}

# Dotfiles are symlinked so they are kept up-to-date when the repository is
# pulled.
link_zsh_config() {
	git -C "$CONFIG_DIR" submodule init
	git -C "$CONFIG_DIR" submodule update

	# Distributions such as Kali ship their own ~/.zshrc; keep it aside rather
	# than clobbering it.
	if [ -f ~/.zshrc ] && [ ! -L ~/.zshrc ]; then
		mv -f ~/.zshrc ~/.zshrc.bak
	fi
	ln -s -f "$CONFIG_DIR/zsh/sh_functions" ~/.sh_functions
	ln -s -f "$CONFIG_DIR/zsh/zshenv" ~/.zshenv
	ln -s -f "$CONFIG_DIR/zsh/zshrc" ~/.zshrc
}

link_claude_config() {
	mkdir -p ~/.claude
	ln -s -f "$CONFIG_DIR/claude/settings.json" ~/.claude/settings.json
	ln -s -f "$CONFIG_DIR/claude/CLAUDE.md" ~/.claude/CLAUDE.md
	ln -s -f "$CONFIG_DIR/claude/statusline.sh" ~/.claude/statusline.sh
	link_files_into "$CONFIG_DIR/claude/commands" ~/.claude/commands
	link_files_into "$CONFIG_DIR/claude/agents" ~/.claude/agents
	link_files_into "$CONFIG_DIR/claude/guidelines" ~/.claude/guidelines

	# Prevent Claude from prompting on basic settings.
	if [ -f ~/.claude.json ]; then
		jq '.theme = "dark" | .hasCompletedOnboarding = true' ~/.claude.json >~/.claude.json.tmp && mv -f ~/.claude.json.tmp ~/.claude.json
	else
		echo '{"theme": "dark", "hasCompletedOnboarding": true}' >~/.claude.json
	fi
}

link_opencode_config() {
	mkdir -p ~/.config/opencode
	ln -s -f "$CONFIG_DIR/opencode/opencode.jsonc" ~/.config/opencode/opencode.jsonc
	ln -s -f "$CONFIG_DIR/claude/CLAUDE.md" ~/.config/opencode/AGENTS.md
	link_files_into "$CONFIG_DIR/opencode/agent" ~/.config/opencode/agent
	link_files_into "$CONFIG_DIR/claude/guidelines" ~/.config/opencode/guidelines
	link_files_into "$CONFIG_DIR/opencode/plugin" ~/.config/opencode/plugin
	link_files_into "$CONFIG_DIR/opencode/command" ~/.config/opencode/command
}

init_doom() {
	if [ "$INIT_DOOM" = "1" ]; then
		"$SCRIPT_DIR/init-doom.sh"
	fi
}

# Kali's desktop images log in to zsh, but not every Kali image does
# (containers run bash).
use_zsh_login_shell() {
	local user login_shell
	user=$(id -un)
	login_shell=$(getent passwd "$user" | cut -d: -f7)
	if [ "$(basename "$login_shell")" != zsh ]; then
		sudo chsh -s "$(command -v zsh)" "$user"
	fi
}

# Kali's QTerminal ships translucent (TerminalTransparency=5 in
# /etc/xdg/qterminal.org/qterminal.ini). The per-user file overrides that, and
# QTerminal reloads it when it changes.
make_qterminal_opaque() {
	local ini=~/.config/qterminal.org/qterminal.ini
	mkdir -p "$(dirname "$ini")"
	if ! grep -qs '^\[General\]$' "$ini"; then
		printf '[General]\n' >>"$ini"
	fi
	if grep -q '^TerminalTransparency=' "$ini"; then
		sed -i 's/^TerminalTransparency=.*/TerminalTransparency=0/' "$ini"
	else
		sed -i '/^\[General\]$/a TerminalTransparency=0' "$ini"
	fi

	# Open windows keep the old value, and a QTerminal started before the file
	# existed was not watching it, so it writes its stale settings on exit.
	if pgrep -x qterminal >/dev/null; then
		echo "QTerminal is running: restart it for an opaque background, and re-run init.sh if it is still translucent." >&2
	fi
}

# This goes through Xorg rather than Xfce's per-device setting because the
# pointer's name differs between VM backends. Xfce leaves it alone unless its
# "Reverse scroll direction" box has been toggled. It applies from next login.
use_natural_scrolling() {
	sudo install -D -m 0644 "$CONFIG_DIR/misc/xorg-natural-scrolling.conf" /etc/X11/xorg.conf.d/30-natural-scrolling.conf
}

"$SCRIPT_DIR/install-packages.sh"

if is_kali; then
	use_zsh_login_shell
	link_zsh_config
	link_claude_config
	link_opencode_config
	make_qterminal_opaque
	use_natural_scrolling
	init_doom
	exit 0
fi

link_zsh_config

# Setup tmux and tpm.
ln -s -f "$CONFIG_DIR/tmux/tmux.conf" ~/.tmux.conf

# If the tpm symlink already exists, clean it up.
if [ ! -d ~/.tmux/plugins/tpm ]; then
	mkdir -p ~/.tmux/plugins
	git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm
	~/.tmux/plugins/tpm/bin/install_plugins
fi
~/.tmux/plugins/tpm/bin/clean_plugins

# Configure ghostty.
mkdir -p ~/.config
if [ ! -L ~/.config/ghostty ]; then
	ln -s -f "$CONFIG_DIR/ghostty" ~/.config/ghostty
fi

link_claude_config
link_opencode_config

# btop (system monitor).
mkdir -p ~/.config/btop
ln -s -f "$CONFIG_DIR/misc/btop.conf" ~/.config/btop/btop.conf

# Menubar app preferences (Rectangle for window management). These are imported
# rather than symlinked because cfprefsd replaces its plists by atomic rename,
# which would clobber a link. A single agent watches every domain and mirrors UI
# changes back into the repo to close that gap. The app list lives in
# prefs-sync.sh.
readonly PREFS_SYNC="$CONFIG_DIR/misc/prefs-sync.sh"
"$PREFS_SYNC" import

mkdir -p ~/Library/LaunchAgents
readonly PREFS_AGENT=~/Library/LaunchAgents/com.panchr.prefs-sync.plist
# The watch paths are spliced in with `r` because a sed replacement cannot span
# newlines; `d` then drops the placeholder line itself.
sed -e "/__WATCH_PATHS__/r "<("$PREFS_SYNC" watch-paths | sed -e 's|.*|\t\t<string>&</string>|') \
	-e "/__WATCH_PATHS__/d" \
	-e "s|__CONFIG_DIR__|$CONFIG_DIR|g" \
	"$CONFIG_DIR/misc/prefs-sync.plist" >"$PREFS_AGENT"
launchctl unload "$PREFS_AGENT" 2>/dev/null || true
launchctl load "$PREFS_AGENT"

# Mise (environment management).
mkdir -p ~/.config/mise
ln -s -f "$CONFIG_DIR/misc/mise.toml" ~/.config/mise/config.toml
mise install

# Build the unrushed.io monorepo's everyday tools (git-remote-s3 and others)
# into its bin/, which zshenv puts on PATH. Trusting the checkout for this one
# run covers its per-project mise.toml files too, since trusted paths are
# prefixes.
readonly UNRUSHED_IO=~/projects/unrushed.io
if [ -d "$UNRUSHED_IO" ]; then
	(cd "$UNRUSHED_IO" && MISE_TRUSTED_CONFIG_PATHS="$UNRUSHED_IO" mise run //:bin)
fi

init_doom

# Configure git.
# TODO(rushy_panchal): This fails when PATH does not properly point to Homebrew, because it
# relies on a newer version of Git than MacOS installs.
git config set --global --all --fixed-value --value="$CONFIG_DIR/git/gitconfig" include.path "$CONFIG_DIR/git/gitconfig"
if command -v riff >/dev/null; then
	# Configure the 'riff' git differ.
	# See: https://github.com/walles/riff.
	git config set --global --all --fixed-value --value="$CONFIG_DIR/git/diffconfig" include.path "$CONFIG_DIR/git/diffconfig"
fi
