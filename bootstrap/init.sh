#!/bin/bash
#
# init.sh sets up this machine: it installs the platform's packages with
# install-packages.sh, then runs each of the platform's components, listed
# below. A component is a folder in components/ holding its setup.sh and the
# config files that script links into place. A component can also be re-run on
# its own, e.g. components/tmux/setup.sh. SKIP_COMPONENTS (space-separated)
# leaves some out, e.g. SKIP_COMPONENTS=doom for a quicker run.
#
# Every component is safe to re-run, and re-running init.sh after pulling
# re-points the links at wherever the repository now keeps each file.
#
# Note the script may need to be run twice, once zshenv and zshrc are setup.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib.sh"

# git stays last: on a fresh Mac it can fail until Homebrew's git is on PATH
# (see components/git/setup.sh), and nothing else should wait on it.
# On macOS, system-settings follows mise, whose Python it runs.
case $PLATFORM in
macos)
	components=(src-link zsh tmux btop ghostty claude opencode prefs-sync mise system-settings steam ssh doom git)
	;;
kali)
	components=(zsh tmux btop ghostty claude opencode ghidra-mcp qterminal natural-scrolling ssh-server doom git)
	;;
ubuntu)
	components=(src-link zsh tmux btop ghostty terminal-autostart system-settings claude opencode mise steam eternal-terminal doom git)
	;;
*)
	echo "init.sh does not support this platform ($PLATFORM)." >&2
	exit 1
	;;
esac

# These are for a graphical session, so a machine without one (a server, a
# headless VM) leaves them out wherever the platform lists them.
desktop_components=(ghostty qterminal natural-scrolling terminal-autostart system-settings steam)

"$BOOTSTRAP_DIR/install-packages.sh"

for component in "${components[@]}"; do
	if [[ " ${SKIP_COMPONENTS:-} " == *" $component "* ]]; then
		continue
	fi
	if [[ " ${desktop_components[*]} " == *" $component "* ]] && ! has_desktop; then
		continue
	fi
	"$COMPONENTS_DIR/$component/setup.sh"
done
