#!/bin/bash
#
# src-link: ~/src as a second name for ~/projects.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos ubuntu

# ln would put the link inside a real directory rather than replace it.
if [ -e ~/src ] && [ ! -L ~/src ]; then
	echo "$HOME/src already exists and is not a link. Refusing to overwrite" >&2
	echo "  Consider moving what it holds into $HOME/projects, then removing it" >&2
	exit 1
fi

# The repository may be cloned elsewhere (DOTFILES_DIR), leaving no ~/projects.
mkdir -p ~/projects
# -n replaces an existing link instead of following it into ~/projects.
ln -s -f -n ~/projects ~/src
