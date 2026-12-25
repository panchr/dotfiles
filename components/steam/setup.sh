#!/bin/bash
#
# Steam's desktop client: Homebrew's cask on macOS, and Ubuntu's own
# steam-installer, from multiverse. It is installed once and not upgraded by
# later runs, since the client updates itself, and the first start downloads
# the rest of it.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos ubuntu

case $PLATFORM in
macos)
	if ! brew list --cask steam &>/dev/null; then
		brew install --cask steam
	fi
	;;
ubuntu)
	# steam-installer depends on Steam's 32-bit libraries (steam-libs-i386),
	# which apt offers only once the i386 architecture is on.
	if [[ $(dpkg-query --show --showformat='${db:Status-Status}' steam-installer 2>/dev/null) != installed ]]; then
		sudo dpkg --add-architecture i386
		sudo add-apt-repository -y multiverse
		sudo apt-get -y update
		# Its note on an NVIDIA machine names Debian's package for the driver's
		# 32-bit libraries, which Ubuntu calls something else and which are
		# installed below, so the note would only stop the install.
		sudo env DEBIAN_FRONTEND=noninteractive apt-get -y install steam-installer
	fi

	# Steam's 32-bit programs, older games among them, draw through the 32-bit
	# half of the graphics driver. Mesa's comes with steam-libs-i386, but
	# NVIDIA's has to match the 64-bit libnvidia-gl its driver installed, so it
	# is checked on every run, to follow a driver upgrade.
	for package in $(dpkg-query --show --showformat='${Package}:${Architecture}=${db:Status-Status}\n' 'libnvidia-gl-*' 2>/dev/null | sed -n 's/:amd64=installed$//p'); do
		if [[ $(dpkg-query --show --showformat='${db:Status-Status}' "$package:i386" 2>/dev/null) != installed ]]; then
			sudo apt-get -y install "$package:i386"
		fi
	done

	# Steam's first start links a steam.desktop of its own into
	# ~/.local/share/applications. That copy hides the system's, and with it the
	# steam:// handler the system's MIME cache records, since nothing builds a
	# cache for that folder, so every steam:// link failed. A default in
	# mimeapps.list names the app by its id, which holds whichever copy is found.
	# Once Steam's own install is deleted, its link points at nothing, and GLib
	# gives up on the id there instead of falling back to the system's copy, so
	# gio below fails and so does every steam:// link. Steam's next start makes
	# the link again.
	steam_link=~/.local/share/applications/steam.desktop
	if [ -L "$steam_link" ] && [ ! -e "$steam_link" ]; then
		rm -f "$steam_link"
	fi
	for scheme in steam steamlink; do
		gio mime "x-scheme-handler/$scheme" steam.desktop
	done
	;;
esac
