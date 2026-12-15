#!/bin/bash
#
# Natural (macOS-style) scrolling for every pointer, through an Xorg config.
#
# This goes through Xorg rather than Xfce's per-device setting because the
# pointer's name differs between VM backends. Xfce leaves it alone unless its
# "Reverse scroll direction" box has been toggled. It applies from next login.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform kali

sudo install -D -m 0644 "$COMPONENTS_DIR/natural-scrolling/xorg-natural-scrolling.conf" /etc/X11/xorg.conf.d/30-natural-scrolling.conf
