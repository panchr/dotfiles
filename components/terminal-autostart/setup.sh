#!/bin/bash
#
# Opens a window of the user's default terminal, through xdg-terminal-exec,
# whenever the desktop session starts. It goes through XDG autostart, which
# only the graphical session reads, so SSH and console logins are left alone.
# It applies from next login.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform ubuntu

mkdir -p ~/.config/autostart
ln -s -f "$COMPONENTS_DIR/terminal-autostart/terminal.desktop" ~/.config/autostart/
