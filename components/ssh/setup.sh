#!/bin/bash
#
# ssh: includes the repository's ssh config from ~/.ssh/config, and opens
# Secretive the first time. Secretive keeps SSH keys in the Mac's Secure
# Enclave, behind Touch ID, and only the app itself can install its agent and
# make a key, so that much is by hand (see the README).

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos

readonly SSH_CONFIG=~/.ssh/config
readonly SECRETIVE_SOCKET=~/Library/Containers/com.maxgoedjen.Secretive.SecretAgent/Data/socket.ssh

mkdir -p ~/.ssh
chmod 700 ~/.ssh
if [ ! -e "$SSH_CONFIG" ]; then
	(umask 077 && touch "$SSH_CONFIG")
fi

# At the top, since ssh keeps the first value it finds for a setting, and an
# Include further down would belong to the Host above it. Any other line that
# includes one of the repository's files goes, such as one left behind when a
# config file moves.
config=$(
	echo "Include \"$COMPONENTS_DIR/ssh/config\""
	grep -vF "Include \"$CONFIG_DIR/" "$SSH_CONFIG" || true
)
if [ "$config" != "$(cat "$SSH_CONFIG")" ]; then
	printf '%s\n' "$config" >"$SSH_CONFIG"
fi
# ssh refuses to start with a config that others can write to.
chmod go-w "$COMPONENTS_DIR/ssh/config"

if [ ! -S "$SECRETIVE_SOCKET" ]; then
	open -a Secretive
fi
