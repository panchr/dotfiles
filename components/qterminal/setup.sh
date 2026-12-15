#!/bin/bash
#
# QTerminal, Kali's default terminal: an opaque background.
#
# Kali ships it translucent (TerminalTransparency=5 in
# /etc/xdg/qterminal.org/qterminal.ini). The per-user file overrides that, and
# QTerminal reloads it when it changes.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform kali

ini=~/.config/qterminal.org/qterminal.ini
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
	echo "QTerminal is running: restart it for an opaque background, and re-run $0 if it is still translucent." >&2
fi
