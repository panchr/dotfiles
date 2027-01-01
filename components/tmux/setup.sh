#!/bin/bash
#
# tmux: its config and the tpm plugins it lists.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

ln -s -f "$COMPONENTS_DIR/tmux/tmux.conf" ~/.tmux.conf

# tpm and its plugins are cloned on the first run; later runs only prune
# plugins that tmux.conf no longer lists.
if [ ! -d ~/.tmux/plugins/tpm ]; then
	mkdir -p ~/.tmux/plugins
	git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm
	~/.tmux/plugins/tpm/bin/install_plugins
fi
~/.tmux/plugins/tpm/bin/clean_plugins

# A running tmux keeps the config it started with. Reloading leaves its sessions
# open, and a failed reload shouldn't stop init.sh before the other components.
if tmux has-session 2>/dev/null; then
	tmux source-file ~/.tmux.conf || echo "tmux: couldn't reload ~/.tmux.conf" >&2
fi
