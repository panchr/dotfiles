#!/bin/bash
#
# install-packages.sh installs each platform's packages from one list: the
# Brewfile on macOS, and the apt lists below on Linux. Anything that does not
# come from the package manager is installed by its component instead.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/lib.sh"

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

case $PLATFORM in
macos)
	# Ensure that brew is installed.
	if ! command -v brew &>/dev/null; then
		/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
	fi
	brew bundle install --file="$CONFIG_DIR/Brewfile"
	;;
kali)
	sudo apt-get -y update

	# Kali's own Emacs is new enough for Doom, so nothing is built from source.
	# bubblewrap and socat back Claude Code's sandbox, which settings.json turns
	# on.
	sudo apt-get -y install \
		avahi-daemon \
		bat \
		btop \
		bubblewrap \
		curl \
		emacs-nox \
		fd-find \
		fzf \
		ghidra \
		git \
		jq \
		openssh-server \
		pipx \
		ripgrep \
		rsync \
		socat \
		tmux \
		tree \
		zsh

	# spice-vdagent shares the clipboard with the host when Kali runs as a SPICE
	# guest, such as under UTM's QEMU backend. Its session agent starts at login.
	if systemd-detect-virt --vm --quiet; then
		sudo apt-get -y install spice-vdagent
	fi
	;;
ubuntu)
	sudo add-apt-repository -y ppa:git-core/ppa
	sudo apt-get -y update

	# bubblewrap and socat back Claude Code's sandbox, which settings.json turns
	# on. chafa draws the images for img, in components/zsh/sh_functions. f3d
	# turns a 3D model into one, and xvfb gives it a display to draw on over SSH.
	sudo apt-get -y install \
		awscli \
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
		bat \
		btop \
		bubblewrap \
		chafa \
		emacs-nox \
		f3d \
		fd-find \
		jq \
		socat \
		tmux \
		tree \
		xvfb \
		zsh

	# bw, Bitwarden's command line, on a server too. Like the desktop app below,
	# it isn't in Ubuntu's archive, and Bitwarden's snap keeps itself up to date.
	if ! snap list bw &>/dev/null; then
		sudo snap install bw
	fi

	# Desktop apps, only where there is a graphical session to run them in.
	# python3-gi gives components/system-settings/ubuntu.py GSettings.
	if has_desktop; then
		sudo apt-get -y install ghostty python3-gi

		# Ubuntu's archive has no Bitwarden: Bitwarden publishes its desktop app
		# as a snap, which keeps itself up to date.
		if ! snap list bitwarden &>/dev/null; then
			sudo snap install bitwarden
		fi

		# Nor does it have Chrome. Google's package adds Google's own apt
		# repository as it installs, so apt upgrades Chrome from then on.
		if [[ $(dpkg-query --show --showformat='${db:Status-Status}' google-chrome-stable 2>/dev/null) != installed ]]; then
			chrome_deb=$(mktemp --suffix=.deb)
			curl -fsSL -o "$chrome_deb" "https://dl.google.com/linux/direct/google-chrome-stable_current_$(dpkg --print-architecture).deb"
			sudo apt-get -y install "$chrome_deb"
			rm -f "$chrome_deb"
		fi

		# Nor Claude's desktop app, which comes from Anthropic's apt repository.
		# The app does not update itself on Linux, so apt upgrades it from there.
		if [[ $(dpkg-query --show --showformat='${db:Status-Status}' claude-desktop 2>/dev/null) != installed ]]; then
			sudo curl -fsSLo /usr/share/keyrings/claude-desktop-archive-keyring.asc https://downloads.claude.ai/claude-desktop/key.asc
			echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/claude-desktop-archive-keyring.asc] https://downloads.claude.ai/claude-desktop/apt/stable stable main" |
				sudo tee /etc/apt/sources.list.d/claude-desktop.list >/dev/null
			sudo apt-get -y update
			sudo apt-get -y install claude-desktop
		fi
	fi

	curl -fsSL https://mise.run | sh
	;;
*)
	echo "install-packages.sh does not support this platform ($PLATFORM)." >&2
	exit 1
	;;
esac
