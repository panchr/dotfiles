#!/bin/bash
#
# Ghostty: its config, on Kali the app itself, and on Ubuntu the user's default
# terminal. macOS gets the app from the Brewfile, and Ubuntu from its apt list.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

# Neither Kali nor Debian packages Ghostty. Its docs point Debian users at
# mkasberg/ghostty-ubuntu's community .debs, whose forky build matches the
# Debian testing that Kali rolling follows. That project's install.sh only
# knows Kali 2025 (mapped to trixie), so the .deb is fetched directly. It is
# installed once and not upgraded by later runs.
if [ "$PLATFORM" = kali ] && ! command -v ghostty >/dev/null; then
	arch=$(dpkg --print-architecture)
	deb_url=$(curl -fsSL https://api.github.com/repos/mkasberg/ghostty-ubuntu/releases/latest |
		jq -r --arg suffix "_${arch}_forky.deb" \
			'.assets[] | select(.name | endswith($suffix)) | .browser_download_url')
	if [ -z "$deb_url" ]; then
		echo "The latest ghostty-ubuntu release has no forky .deb for $arch." >&2
		exit 1
	fi
	deb=$(mktemp --suffix=.deb)
	curl -fsSL -o "$deb" "$deb_url"
	sudo apt-get install -y "$deb"
	rm -f "$deb"
fi

# -n replaces an existing link, even one left dangling by a move in the
# repository, instead of following it and linking inside the directory it names.
mkdir -p ~/.config
ln -s -f -n "$COMPONENTS_DIR/ghostty" ~/.config/ghostty

# GNOME opens every terminal through xdg-terminal-exec: Ctrl+Alt+T, Nautilus,
# and apps that run in one. It reads the user's list ahead of Ubuntu's, which
# names Ptyxis.
if [ "$PLATFORM" = ubuntu ]; then
	ln -s -f "$COMPONENTS_DIR/ghostty/xdg-terminals.list" ~/.config/xdg-terminals.list
fi
