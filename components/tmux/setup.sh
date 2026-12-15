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
