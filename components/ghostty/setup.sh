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

# ~/.config/ghostty holds links to single files, not a link to this directory,
# so that config-platform, which differs between machines, stays out of the
# repository. A link to the whole directory, as older runs made, is replaced
# first, or the links below would land in the repository itself.
if [ -L ~/.config/ghostty ]; then
	rm -f ~/.config/ghostty
fi
mkdir -p ~/.config/ghostty
ln -s -f "$COMPONENTS_DIR/ghostty/config" "$COMPONENTS_DIR/ghostty/Ghostty.icns" ~/.config/ghostty/

# config loads config-platform, if it exists, for this platform's own settings.
if [ -f "$COMPONENTS_DIR/ghostty/config-$PLATFORM" ]; then
	ln -s -f "$COMPONENTS_DIR/ghostty/config-$PLATFORM" ~/.config/ghostty/config-platform
else
	rm -f ~/.config/ghostty/config-platform
fi

# GNOME opens every terminal through xdg-terminal-exec: Ctrl+Alt+T, Nautilus,
# and apps that run in one. It reads the user's list ahead of Ubuntu's, which
# names Ptyxis.
if [ "$PLATFORM" = ubuntu ]; then
	ln -s -f "$COMPONENTS_DIR/ghostty/xdg-terminals.list" ~/.config/xdg-terminals.list
fi
