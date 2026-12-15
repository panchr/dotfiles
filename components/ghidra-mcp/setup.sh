#!/bin/bash
#
# pyghidra-mcp: a headless Ghidra MCP server, which opencode.kali.json
# hands to OpenCode. Ghidra itself comes from Kali's apt list.
#
# It drives Ghidra through PyGhidra rather than a Ghidra extension, so it need
# not match the exact Ghidra build Kali ships, and it runs without the GUI, as
# the VM is mostly used over SSH. It is installed once and not upgraded by later
# runs; `pipx upgrade pyghidra-mcp` does that.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform kali

if [ ! -x ~/.local/bin/pyghidra-mcp ]; then
	pipx install pyghidra-mcp
fi
