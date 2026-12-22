#!/bin/bash
#
# System settings (keyboard, trackpad, Dock, power and more), kept in
# settings.toml by what they do, so each platform's script can apply the same
# choices its own way. Only macOS has a script so far.
#
# This rewrites any setting that differs from settings.toml, including one
# changed in System Settings since. To see those first, so they can be copied
# into settings.toml instead:
#
#   components/system-settings/macos.py check

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos

# macOS's own Python predates tomllib, so this uses the one mise pins.
mise exec python -- python3 "$COMPONENTS_DIR/system-settings/macos.py" apply
