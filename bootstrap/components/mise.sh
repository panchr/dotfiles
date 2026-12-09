#!/bin/bash
#
# Mise (environment management): the global config and the tools it pins.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib.sh"

mkdir -p ~/.config/mise
ln -s -f "$CONFIG_DIR/misc/mise.toml" ~/.config/mise/config.toml
mise install
