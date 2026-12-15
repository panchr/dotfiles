#!/bin/bash
#
# Mise (environment management): the global config and the tools it pins.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

mkdir -p ~/.config/mise
ln -s -f "$COMPONENTS_DIR/mise/mise.toml" ~/.config/mise/config.toml
mise install
