#!/bin/bash
#
# init-kali.sh sets up a Kali machine, usually a VM: packages (through
# install-packages.sh), zsh, tmux, btop, git, Ghostty, the coding agents, Doom,
# an SSH server, and a few desktop defaults. init.sh hands off to it on Kali.

set -euxo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
CONFIG_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd -P)
source "$SCRIPT_DIR/lib.sh"

if ! is_kali; then
	echo "init-kali.sh only supports Kali; run init.sh instead." >&2
	exit 1
fi

# Kali's desktop images log in to zsh, but not every Kali image does
# (containers run bash).
use_zsh_login_shell() {
	local user login_shell
	user=$(id -un)
	login_shell=$(getent passwd "$user" | cut -d: -f7)
	if [ "$(basename "$login_shell")" != zsh ]; then
		sudo chsh -s "$(command -v zsh)" "$user"
	fi
}

# Kali's QTerminal ships translucent (TerminalTransparency=5 in
# /etc/xdg/qterminal.org/qterminal.ini). The per-user file overrides that, and
# QTerminal reloads it when it changes.
make_qterminal_opaque() {
	local ini=~/.config/qterminal.org/qterminal.ini
	mkdir -p "$(dirname "$ini")"
	if ! grep -qs '^\[General\]$' "$ini"; then
		printf '[General]\n' >>"$ini"
	fi
	if grep -q '^TerminalTransparency=' "$ini"; then
		sed -i 's/^TerminalTransparency=.*/TerminalTransparency=0/' "$ini"
	else
		sed -i '/^\[General\]$/a TerminalTransparency=0' "$ini"
	fi

	# Open windows keep the old value, and a QTerminal started before the file
	# existed was not watching it, so it writes its stale settings on exit.
	if pgrep -x qterminal >/dev/null; then
		echo "QTerminal is running: restart it for an opaque background, and re-run init-kali.sh if it is still translucent." >&2
	fi
}

# Ghostty is too slow under the VM's software OpenGL, so the Mac's Ghostty
# reaches the VM over SSH instead, at kali.local through avahi's mDNS. Password
# login stays on, as Debian ships it: UTM's shared network keeps the VM off the
# LAN. Kali leaves network services disabled, hence the explicit enable.
enable_ssh_server() {
	sudo systemctl enable --now ssh avahi-daemon
}

# This goes through Xorg rather than Xfce's per-device setting because the
# pointer's name differs between VM backends. Xfce leaves it alone unless its
# "Reverse scroll direction" box has been toggled. It applies from next login.
use_natural_scrolling() {
	sudo install -D -m 0644 "$CONFIG_DIR/misc/xorg-natural-scrolling.conf" /etc/X11/xorg.conf.d/30-natural-scrolling.conf
}

"$SCRIPT_DIR/install-packages.sh"

use_zsh_login_shell
link_zsh_config
setup_tmux
link_btop_config
link_git_config
link_ghostty_config
link_claude_config
link_opencode_config
make_qterminal_opaque
use_natural_scrolling
enable_ssh_server
init_doom
