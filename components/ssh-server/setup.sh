#!/bin/bash
#
# An SSH server, reachable as <hostname>.local through avahi's mDNS.
#
# Ghostty is too slow under the VM's software OpenGL, so the Mac's Ghostty
# reaches the VM over SSH instead. Password login stays on, as Debian ships it:
# UTM's shared network keeps the VM off the LAN. Kali leaves network services
# disabled, hence the explicit enable.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform kali

sudo systemctl enable --now ssh avahi-daemon
