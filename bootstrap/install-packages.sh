#!/bin/bash

set -euxo pipefail

DIR="$(dirname -- "$BASH_SOURCE")"
CONFIG_DIR=$(cd -- "$DIR/.." && pwd -P)

usage() {
	cat <<-EOF
		Usage: install-packages.sh [OPTIONS]

		Install system packages for the current platform.

		Options:
		  --help      Show this help message
	EOF
}

for arg in "$@"; do
	case "$arg" in
	--help)
		usage
		exit 0
		;;
	*) echo "Unknown flag: $arg" && exit 1 ;;
	esac
done

PACKAGE_MANAGER=(brew)
REPOSITORY_MANAGER=(brew tap)

# Kali gets its own branch because the generic Linux one assumes Ubuntu: it
# adds PPAs and builds Emacs against jammy's sources.
PLATFORM=$(uname)
if [ "$PLATFORM" = Linux ] && [ -r /etc/os-release ] && (. /etc/os-release && [ "${ID:-}" = kali ]); then
	PLATFORM=Kali
fi

case $PLATFORM in
Darwin)
	# Ensure that brew is installed.
	if ! command -v "$PACKAGE_MANAGER" &>/dev/null; then
		/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
	fi
	;;
Linux | Kali)
	PACKAGE_MANAGER=(sudo apt-get -y)
	REPOSITORY_MANAGER=(sudo add-apt-repository -y)
	;;
FreeBSD)
	# do nothing
	;;
esac

case $PLATFORM in
Darwin)
	"${PACKAGE_MANAGER[@]}" bundle install --file="$CONFIG_DIR/Brewfile"
	;;
Kali)
	"${PACKAGE_MANAGER[@]}" update

	# Kali's own Emacs is new enough for Doom, so nothing is built from source.
	# bubblewrap and socat back Claude Code's sandbox, which settings.json turns
	# on.
	"${PACKAGE_MANAGER[@]}" install \
		bat \
		bubblewrap \
		curl \
		emacs-nox \
		fd-find \
		fzf \
		git \
		jq \
		ripgrep \
		socat \
		zsh

	# spice-vdagent shares the clipboard with the host when Kali runs as a SPICE
	# guest, such as under UTM's QEMU backend. Its session agent starts at login.
	if systemd-detect-virt --vm --quiet; then
		"${PACKAGE_MANAGER[@]}" install spice-vdagent
	fi

	mkdir -p ~/.local/bin
	# Debian names the binary batcat to avoid a clash with another package, but
	# zshrc and its fzf previews call bat.
	ln -s -f /usr/bin/batcat ~/.local/bin/bat

	# Both agents update themselves in place, so they are only installed once.
	if [ ! -x ~/.local/bin/claude ]; then
		curl -fsSL https://claude.ai/install.sh | bash
	fi
	# Left alone, the OpenCode installer appends to ~/.zshrc, which is the
	# repository's copy once init.sh links it. Its binary is linked next to
	# Claude's instead, so one PATH entry covers both.
	if [ ! -x ~/.opencode/bin/opencode ]; then
		curl -fsSL https://opencode.ai/install | bash -s -- --no-modify-path
	fi
	ln -s -f ~/.opencode/bin/opencode ~/.local/bin/opencode
	;;
Linux)
	"${REPOSITORY_MANAGER[@]}" ppa:git-core/ppa
	# "${REPOSITORY_MANAGER[@]}" ppa:kelleyk/emacs
	"${PACKAGE_MANAGER[@]}" update

	"${PACKAGE_MANAGER[@]}" install \
		make \
		build-essential \
		libssl-dev \
		zlib1g-dev \
		libbz2-dev \
		libreadline-dev \
		libsqlite3-dev \
		libpq-dev \
		wget \
		curl \
		llvm \
		libncurses5-dev \
		libncursesw5-dev \
		xz-utils \
		tk-dev \
		libffi-dev \
		liblzma-dev \
		python3-openssl \
		git \
		ripgrep \
		fzf \
		bat

	sudo bash "$DIR/install-emacs30-ubuntu.sh"
	curl -fsSL https://mise.run | sh
	;;
FreeBSD)
	# do nothing
	;;
esac
