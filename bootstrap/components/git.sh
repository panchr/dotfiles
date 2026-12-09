#!/bin/bash
#
# git: includes the repository's gitconfig (and riff's diffconfig, when riff is
# installed) from the global config.
#
# TODO(rushy_panchal): This fails when PATH does not properly point to Homebrew, because it
# relies on a newer version of Git than MacOS installs.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib.sh"

git config set --global --all --fixed-value --value="$CONFIG_DIR/git/gitconfig" include.path "$CONFIG_DIR/git/gitconfig"
if command -v riff >/dev/null; then
	# Configure the 'riff' git differ.
	# See: https://github.com/walles/riff.
	git config set --global --all --fixed-value --value="$CONFIG_DIR/git/diffconfig" include.path "$CONFIG_DIR/git/diffconfig"
fi
