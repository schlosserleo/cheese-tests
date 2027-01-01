#!/bin/bash
# run.sh SYSTEM COMMAND… : runs `python -m drive COMMAND…` with the app in the folder app
set -euo pipefail
system=$1; shift
if [ "$1" = friend ] && [ -n "${GITHUB_ACTIONS:-}" ]; then
  bash=bash
  # The first bash Windows finds would be the one of its subsystem for Linux.
  [ "$system" != windows ] || bash="'C:/Program Files/Git/bin/bash.exe'"
  set -- "$@" --network "$bash scripts/cut.sh"
fi
case "$system" in
  gnome) scripts/session.sh /usr/bin/python3 -W ignore -m drive "$@" --system gnome --program "$PWD/app/cheese" ;;
  plasma) scripts/session.sh /usr/bin/python3 -W ignore -m drive "$@" --system plasma --program "$PWD/app/cheese-plasma" ;;
  macos) python3 -m drive "$@" --system macos --program "$PWD/app/cheese.app/Contents/MacOS/cheese" ;;
  windows) python -m drive "$@" --system windows --program "$(cygpath -w "$PWD/app/cheese/app/cheese.exe")" ;;
  android) python3 -m drive "$@" --system android --program "$PWD/app/cheese.apk" ;;
esac
