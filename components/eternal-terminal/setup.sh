#!/bin/bash
#
# Eternal Terminal's server, for terminals that outlive a closed laptop or a
# change of network: `et <server>` logs in over SSH, then reconnects by itself
# on its own port, TCP 2022. The Mac's client comes from the Brewfile.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform ubuntu

# Ubuntu's archive has no package for it. The project's Debian repository has
# the current release, built without the telemetry that is otherwise on by
# default, and apt upgrades it from there. The build for Debian 13 (trixie) runs
# on the libraries Ubuntu 26.04 has; the one for the Debian after it does not.
# et.asc is the key the repository is signed with.
if [[ $(dpkg-query --show --showformat='${db:Status-Status}' et 2>/dev/null) != installed ]]; then
	sudo install -m 644 "$COMPONENTS_DIR/eternal-terminal/et.asc" /usr/share/keyrings/et.asc
	echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/et.asc] https://mistertea.github.io/debian-et/debian-source/ trixie main" |
		sudo tee /etc/apt/sources.list.d/et.list >/dev/null
	sudo apt-get -y update
	sudo apt-get -y install et
fi

# A copy rather than a link, so that changing what root runs takes sudo. Open
# sessions carry on through the restart.
dropin=/etc/systemd/system/et.service.d/server.conf
if ! cmp -s "$COMPONENTS_DIR/eternal-terminal/server.conf" "$dropin"; then
	sudo install -D -m 644 "$COMPONENTS_DIR/eternal-terminal/server.conf" "$dropin"
	sudo systemctl daemon-reload
	sudo systemctl restart et
fi
