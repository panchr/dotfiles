#!/bin/bash
#
# init.sh sets up this machine: it installs the platform's packages with
# install-packages.sh, then runs each of the platform's components, listed
# below, from components/. A component can also be re-run on its own, e.g.
# bootstrap/components/tmux.sh. SKIP_COMPONENTS (space-separated) leaves some
# out, e.g. SKIP_COMPONENTS=doom for a quicker run.
#
# Note the script may need to be run twice, once zshenv and zshrc are setup.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib.sh"

# git stays last: on a fresh Mac it can fail until Homebrew's git is on PATH
# (see components/git.sh), and nothing else should wait on it.
case $PLATFORM in
macos)
	components=(zsh tmux btop ghostty claude opencode prefs-sync mise unrushed-io doom git)
	;;
kali)
	components=(zsh tmux btop ghostty claude opencode ghidra-mcp qterminal natural-scrolling ssh-server doom git)
	;;
ubuntu)
	components=(zsh tmux btop claude opencode doom git)
	;;
*)
	echo "init.sh does not support this platform ($PLATFORM)." >&2
	exit 1
	;;
esac

"$BOOTSTRAP_DIR/install-packages.sh"

for component in "${components[@]}"; do
	if [[ " ${SKIP_COMPONENTS:-} " == *" $component "* ]]; then
		continue
	fi
	"$BOOTSTRAP_DIR/components/$component.sh"
done
