#!/bin/bash
#
# Build the unrushed.io monorepo's everyday tools (git-remote-s3 and others)
# into ~/.local/bin, which zshenv puts on PATH. Trusting the checkout for this
# one run covers its per-project mise.toml files too, since trusted paths are
# prefixes.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

readonly UNRUSHED_IO=~/projects/unrushed.io
if [ -d "$UNRUSHED_IO" ]; then
	(cd "$UNRUSHED_IO" && MISE_TRUSTED_CONFIG_PATHS="$UNRUSHED_IO" mise run //:bin)
fi
