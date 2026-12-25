#!/bin/bash
#
# System settings (keyboard, trackpad, Dock, power and more), kept in
# settings.toml by what they do, so each platform's script can apply the same
# choices its own way: macos.py on macOS, and ubuntu.py on Ubuntu's GNOME
# desktop.
#
# This rewrites any setting that differs from settings.toml, including one
# changed in System Settings (Settings on Ubuntu) since. To see those first, so
# they can be copied into settings.toml instead:
#
#   components/system-settings/macos.py check
#   components/system-settings/ubuntu.py check

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos ubuntu

# install_gnome_extension installs GNOME Shell extension $1 from
# extensions.gnome.org, in its release for this GNOME, unless it is installed
# already, and enables it from the next login. Unlike GNOME Shell's own install,
# it shows no dialog, so it also works over SSH. It returns rather than exits
# on failure, which `set -e` would not do in an `if`.
install_gnome_extension() {
	local uuid=$1 shell_version info archive enabled
	if [[ ! -d ~/.local/share/gnome-shell/extensions/$uuid && ! -d /usr/share/gnome-shell/extensions/$uuid ]]; then
		shell_version=$(gnome-shell --version | grep -oE '[0-9]+' | head -1) || return 1
		info=$(curl -fsSL "https://extensions.gnome.org/extension-info/?uuid=$uuid&shell_version=$shell_version") || return 1
		# extensions.gnome.org answers with its nearest release even when no
		# release supports this GNOME, which would install one that cannot load.
		if ! jq -e --arg version "$shell_version" '.shell_version_map[$version]' <<<"$info" >/dev/null; then
			echo "system-settings: $uuid has no release for GNOME $shell_version" >&2
			return 1
		fi
		archive=$(mktemp --suffix=.zip) || return 1
		curl -fsSL -o "$archive" "https://extensions.gnome.org$(jq -r .download_url <<<"$info")" &&
			gnome-extensions install --force "$archive"
		local installed=$?
		rm -f "$archive"
		((installed == 0)) || return 1
	fi
	enabled=$(gsettings get org.gnome.shell enabled-extensions) || return 1
	case $enabled in
	*"'$uuid'"*) ;;
	"@as []") gsettings set org.gnome.shell enabled-extensions "['$uuid']" ;;
	*) gsettings set org.gnome.shell enabled-extensions "${enabled%]}, '$uuid']" ;;
	esac
}

# bind_toshy_to_desktop rewrites the units of Toshy's keymapper and session
# monitor in the Toshy release at $1 to start with a desktop login and stop
# when it ends. As released they start with this user's systemd instance,
# which lingering (below) runs from boot and every SSH login reaches too. There
# Toshy finds no desktop, exits and restarts every five seconds, and after a
# logout it goes on remapping the keyboard for whoever logs in next. Toshy's
# setup enables each unit by its [Install] section, which systemd reads only
# from the unit file, not from a drop-in, so this edits the files themselves
# before the installer copies them, and Toshy's later re-setups copy them as
# edited. It fails if this release's units lack the lines it replaces.
bind_toshy_to_desktop() {
	local unit
	for unit in "$1/systemd-user-service-units/toshy-config.service" "$1/systemd-user-service-units/toshy-session-monitor.service"; do
		sed -i \
			-e 's/^After=default\.target$/After=graphical-session.target\nPartOf=graphical-session.target\nRequisite=graphical-session.target/' \
			-e 's/^WantedBy=default\.target$/WantedBy=graphical-session.target/' \
			"$unit" || return 1
		if ! grep -qx 'Requisite=graphical-session.target' "$unit" || ! grep -qx 'WantedBy=graphical-session.target' "$unit"; then
			echo "system-settings: $unit no longer starts with default.target as this script expects" >&2
			return 1
		fi
	done
}

case $PLATFORM in
macos)
	# macOS's own Python predates tomllib, so this uses the one mise pins.
	mise exec python -- python3 "$COMPONENTS_DIR/system-settings/macos.py" apply
	;;
ubuntu)
	# Toshy makes a Mac keyboard work as on a Mac in every app, Command+C and
	# Option+Left among them, and carries the rules ubuntu.py writes for the
	# shortcuts in settings.toml. A failed step leaves the rest of init.sh to
	# run, and ubuntu.py binds the shortcuts as written until Toshy is there.
	#
	# Toshy learns which app has focus from a GNOME Shell extension. Its
	# installer would have GNOME Shell install one, which needs someone at the
	# desktop to answer GNOME's dialog, so this installs the one it would pick
	# itself, and the installer leaves extensions alone.
	if ! install_gnome_extension xremap@k0kubun.com; then
		echo "system-settings: Toshy cannot tell apps apart until a window extension is installed." >&2
	fi

	# Its installer needs sudo, so it runs only while the installed Toshy is not
	# this release. It replaces ~/.config/toshy whole, which takes the marker
	# with it. It takes Toshy's keymapper, xwaykeyz, from that project's main
	# branch, which this cannot pin. Its two questions, whether this user can
	# use sudo and whether the system is up to date, are answered yes with the
	# flags Toshy's own one-line installer passes once it has asked them: init.sh
	# already needs sudo, and Ubuntu's apt brings what Toshy's packages need.
	toshy_release=Toshy_v26.12.2
	toshy_marker=~/.config/toshy/.dotfiles-release
	if [[ $(cat "$toshy_marker" 2>/dev/null) != "$toshy_release" ]]; then
		toshy_source=$(mktemp -d)
		trap 'rm -rf "$toshy_source"' EXIT
		git clone --quiet --depth 1 --branch "$toshy_release" https://github.com/RedBearAK/toshy.git "$toshy_source"
		# The installer builds Toshy's Python environment from the first python3
		# on PATH, which should be Ubuntu's, not one mise may remove. It also
		# adds ~/.local/bin to the shell's startup files when PATH lacks it, and
		# those are the repository's own.
		if bind_toshy_to_desktop "$toshy_source" &&
			PATH=/usr/bin:$HOME/.local/bin:$PATH /usr/bin/python3 "$toshy_source/setup_toshy.py" install \
				--admin-capable yes --skip-update-check --skip-gnome-extensions; then
			echo "$toshy_release" >"$toshy_marker"
		else
			echo "system-settings: Toshy did not install; run this script again to retry." >&2
		fi
	fi

	# Ubuntu's own Python, which has PyGObject for GSettings, as mise's has not.
	/usr/bin/python3 "$COMPONENTS_DIR/system-settings/ubuntu.py" apply

	# tmux runs each pane in its own scope under this user's systemd instance,
	# which logind stops once the user's last login ends, closing every pane and
	# then the tmux server. Lingering keeps that instance running from boot to
	# shutdown, so panes and whatever they started outlive logging out of the
	# desktop and of SSH alike.
	user=$(id -un)
	if [[ $(loginctl show-user "$user" --property=Linger --value 2>/dev/null) != yes ]]; then
		sudo loginctl enable-linger "$user"
	fi
	;;
esac
