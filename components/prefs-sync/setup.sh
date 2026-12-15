#!/bin/bash
#
# Menubar app preferences (Rectangle for window management), kept in sync with
# the repository.
#
# These are imported rather than symlinked because cfprefsd replaces its plists
# by atomic rename, which would clobber a link. A single agent watches every
# domain and mirrors UI changes back into the repo to close that gap. The app
# list lives in prefs-sync.sh.

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"
require_platform macos

readonly PREFS_SYNC="$COMPONENTS_DIR/prefs-sync/prefs-sync.sh"
"$PREFS_SYNC" import

mkdir -p ~/Library/LaunchAgents
readonly PREFS_AGENT=~/Library/LaunchAgents/com.panchr.prefs-sync.plist
# The watch paths are spliced in with `r` because a sed replacement cannot span
# newlines; `d` then drops the placeholder line itself.
sed -e "/__WATCH_PATHS__/r "<("$PREFS_SYNC" watch-paths | sed -e 's|.*|\t\t<string>&</string>|') \
	-e "/__WATCH_PATHS__/d" \
	-e "s|__CONFIG_DIR__|$CONFIG_DIR|g" \
	"$COMPONENTS_DIR/prefs-sync/prefs-sync.plist" >"$PREFS_AGENT"
launchctl unload "$PREFS_AGENT" 2>/dev/null || true
launchctl load "$PREFS_AGENT"
