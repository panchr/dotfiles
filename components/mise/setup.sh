#!/bin/bash
#
# Mise (environment management): the global config and the tools it pins.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

# On Linux, install-packages.sh puts mise in ~/.local/bin, which is not on PATH
# until a shell has started with the zsh component's zshenv.
PATH=$PATH:$HOME/.local/bin

mkdir -p ~/.config/mise
ln -s -f "$COMPONENTS_DIR/mise/mise.toml" ~/.config/mise/config.toml
mise install
