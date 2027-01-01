#!/bin/bash
# packages.sh SYSTEM build|run : installs what building or using the app needs
set -euo pipefail
apt() { sudo apt-get update -qq; sudo apt-get install -qq -y --no-install-recommends "$@" >/dev/null; }
desktop="xvfb openbox xdotool imagemagick dbus-x11 at-spi2-core python3-gi gir1.2-atspi-2.0 dconf-gsettings-backend gsettings-desktop-schemas"
plasma="qml6-module-org-kde-kirigami qml6-module-org-kde-config qml6-module-org-kde-desktop qml6-module-qtcore qml6-module-qtquick-dialogs"
case "$1-$2" in
  gnome-build) apt libgtk-4-dev libadwaita-1-dev ;;
  gnome-run) apt $desktop libadwaita-1-0 adwaita-icon-theme ;;
  plasma-build) apt qt6-declarative-dev $plasma ;;
  plasma-run) apt $desktop $plasma libqt6svg6 breeze-icon-theme ;;
  windows-run) pip install -q uiautomation ;;
  macos-run) pip3 install -q --break-system-packages pyobjc-framework-ApplicationServices pyobjc-framework-Cocoa pyobjc-framework-Quartz ;;
esac
