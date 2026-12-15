#!/bin/bash
#
# git: includes the repository's gitconfig (and riff's diffconfig, when riff is
# installed) from the global config.
#
# TODO(rushy_panchal): This fails when PATH does not properly point to Homebrew, because it
# relies on a newer version of Git than MacOS installs.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

# Drop includes of repository files that are gone, such as those left behind
# when a config file moves, since git skips a missing include without a word.
while read -r path; do
	if [[ $path == "$CONFIG_DIR"/* && ! -e $path ]]; then
		git config unset --global --all --fixed-value --value="$path" include.path
	fi
done < <(git config get --global --all include.path)

git config set --global --all --fixed-value --value="$COMPONENTS_DIR/git/gitconfig" include.path "$COMPONENTS_DIR/git/gitconfig"
if command -v riff >/dev/null; then
	# Configure the 'riff' git differ.
	# See: https://github.com/walles/riff.
	git config set --global --all --fixed-value --value="$COMPONENTS_DIR/git/diffconfig" include.path "$COMPONENTS_DIR/git/diffconfig"
fi
