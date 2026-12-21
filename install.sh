#!/bin/bash
#
# install.sh sets up a new machine from scratch: it clones this repository over
# HTTPS (no GitHub credentials needed) and runs bootstrap/init.sh. It is meant
# to be piped from GitHub:
#
#   curl -fsSL https://raw.githubusercontent.com/panchr/dotfiles/main/install.sh | bash
#
# The checkout goes to ~/projects/config/dotfiles, or to $DOTFILES_DIR if set.
# An existing checkout there is used as it is, so running this again only
# re-runs init.sh, which is itself safe to repeat.

set -euo pipefail

readonly REPO_URL=https://github.com/panchr/dotfiles.git

# Ubuntu releases before 26.04 package older tools than this setup needs, such
# as Emacs before 30, so they are turned away before anything is installed.
require_supported_release() {
	if [ ! -r /etc/os-release ]; then
		return
	fi
	local id version
	id=$(. /etc/os-release && echo "${ID:-}")
	version=$(. /etc/os-release && echo "${VERSION_ID:-0}")
	if [ "$id" = ubuntu ] && [ "${version%%.*}" -lt 26 ]; then
		echo "Ubuntu $version is not supported: this setup needs Ubuntu 26.04 or newer." >&2
		exit 1
	fi
}

ensure_git() {
	case $(uname) in
	Darwin)
		# /usr/bin/git is only a stub until the Command Line Tools are installed,
		# and their installer is a GUI dialog that this script cannot wait on.
		if ! xcode-select -p >/dev/null 2>&1; then
			xcode-select --install
			echo "Finish installing the Command Line Tools, then run this again." >&2
			exit 1
		fi
		;;
	Linux)
		if ! command -v git >/dev/null; then
			sudo apt-get -y update
			sudo apt-get -y install git
		fi
		;;
	esac
}

# Everything runs from main, called on the last line, so a download cut short
# by the network runs nothing rather than half a script.
main() {
	local dir=${DOTFILES_DIR:-$HOME/projects/config/dotfiles}

	require_supported_release

	if [ ! -d "$dir/.git" ]; then
		if [ -e "$dir" ]; then
			echo "$dir exists but is not a git checkout; set DOTFILES_DIR to install elsewhere." >&2
			exit 1
		fi
		ensure_git
		mkdir -p "$(dirname "$dir")"
		git clone "$REPO_URL" "$dir"
	fi

	# Piped into bash, stdin is this script itself, so any prompt init.sh runs
	# (installers, apt) would read the script instead of the keyboard. Give it
	# the terminal when there is one.
	if [ ! -t 0 ] && (: </dev/tty) 2>/dev/null; then
		"$dir/bootstrap/init.sh" </dev/tty
	else
		"$dir/bootstrap/init.sh"
	fi
}

main "$@"
