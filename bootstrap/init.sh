#!/bin/bash
#
# init.sh sets up configuration, installing packages first with
# install-packages.sh. Kali is handed off to init-kali.sh; everything else here
# assumes macOS.
#
# Note the script may need to be run twice, once zshenv and zshrc are setup.

set -euxo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
CONFIG_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd -P)
source "$SCRIPT_DIR/lib.sh"

if is_kali; then
	exec "$SCRIPT_DIR/init-kali.sh"
fi

"$SCRIPT_DIR/install-packages.sh"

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

link_ghostty_config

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
