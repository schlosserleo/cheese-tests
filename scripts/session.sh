#!/bin/bash
# session.sh COMMAND… : runs a command on an invisible screen of its own, with a window manager and the
# interface for screen readers that the tests use.
set -eu
number=70
while [ -e "/tmp/.X$number-lock" ]; do number=$((number + 1)); done
export DISPLAY=":$number" GDK_BACKEND=x11 GSK_RENDERER=cairo QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_ACCESSIBILITY=1
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-$(mktemp -d)}"
Xvfb "$DISPLAY" -noreset -screen 0 1280x900x24 >/dev/null 2>&1 &
screen=$!
trap 'kill $screen' EXIT
sleep 1
dbus-run-session -- bash -c '
  gsettings set org.gnome.desktop.interface toolkit-accessibility true || true
  openbox >/dev/null 2>&1 &
  sleep 1
  "$@"' session "$@"
