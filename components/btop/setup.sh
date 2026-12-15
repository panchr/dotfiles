#!/bin/bash
#
# btop (system monitor): its config.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

mkdir -p ~/.config/btop
ln -s -f "$COMPONENTS_DIR/btop/btop.conf" ~/.config/btop/btop.conf
