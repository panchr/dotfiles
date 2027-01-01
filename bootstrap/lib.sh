# shellcheck shell=bash
#
# lib.sh is sourced by init.sh, install-packages.sh and every component's
# setup.sh. It locates the repository and names the platform being set up.

BOOTSTRAP_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
# shellcheck disable=SC2034 # Used by the scripts that source this file.
CONFIG_DIR=$(cd -- "$BOOTSTRAP_DIR/.." && pwd -P)
# COMPONENTS_DIR holds one folder per component: its setup.sh, and the config
# files that script links into place.
# shellcheck disable=SC2034 # Used by the scripts that source this file.
COMPONENTS_DIR="$CONFIG_DIR/components"

# PLATFORM is macos on a Mac, and the distribution's ID (kali, ubuntu, ...) on
# Linux. init.sh decides which of these it supports.
PLATFORM=unknown
if [ "$(uname)" = Darwin ]; then
	PLATFORM=macos
elif [ -r /etc/os-release ]; then
	PLATFORM=$(. /etc/os-release && echo "${ID:-unknown}")
fi

# Only a terminal opened after Homebrew was installed has it on PATH, so the run
# that installs it on a new Mac would find neither brew nor what it installs,
# such as mise. First, as in zshenv, so that its git is the one used: Apple's
# can be too old for components/git/setup.sh. An Intel Mac has Homebrew in
# /usr/local/bin, which is on PATH already.
if [ "$PLATFORM" = macos ]; then
	PATH=/opt/homebrew/bin:$PATH
fi

# require_platform exits unless this machine is one of the given platforms, for
# components that only make sense there.
require_platform() {
	local platform
	for platform in "$@"; do
		if [ "$PLATFORM" = "$platform" ]; then
			return 0
		fi
	done
	echo "$(basename "$0") only supports: $*" >&2
	exit 1
}

# has_desktop succeeds where there is a graphical session to log in to: always
# on a Mac, and on Linux wherever a desktop has installed a session for the
# login screen to offer, which a server or a headless VM has not. It looks at
# what is installed rather than at the current session, so it answers the same
# over SSH.
has_desktop() {
	if [ "$PLATFORM" = macos ]; then
		return 0
	fi
	compgen -G '/usr/share/wayland-sessions/*.desktop' >/dev/null ||
		compgen -G '/usr/share/xsessions/*.desktop' >/dev/null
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
