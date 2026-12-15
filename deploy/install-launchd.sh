#!/bin/sh
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
DATA=${WE_THE_PEOPLE_DATA:-$HOME/.we-the-people}
AGENTS=$HOME/Library/LaunchAgents
mkdir -p "$DATA/logs" "$AGENTS"
for template in "$REPO"/deploy/launchd/*.plist.template; do
  name=$(basename "$template" .plist.template)
  label=we-the-people.${name#we-the-people-}
  plist=$AGENTS/$label.plist
  sed -e "s|{{REPO}}|$REPO|g" -e "s|{{DATA}}|$DATA|g" "$template" > "$plist"
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$plist"
  echo "loaded $label"
done
