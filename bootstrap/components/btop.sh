#!/bin/bash
#
# btop (system monitor): its config.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib.sh"

mkdir -p ~/.config/btop
ln -s -f "$CONFIG_DIR/misc/btop.conf" ~/.config/btop/btop.conf
