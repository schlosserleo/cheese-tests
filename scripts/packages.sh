#!/bin/bash
# packages.sh SYSTEM build|run : installs what building or using the app needs
set -euo pipefail
apt() { sudo apt-get update -qq; sudo apt-get install -qq -y --no-install-recommends "$@" >/dev/null; }
chess() { /usr/bin/python3 -m pip install -q --break-system-packages chess; }
desktop="xvfb openbox xdotool imagemagick dbus-x11 at-spi2-core python3-gi gir1.2-atspi-2.0 dconf-gsettings-backend gsettings-desktop-schemas"
plasma="qml6-module-org-kde-kirigami qml6-module-org-kde-config qml6-module-org-kde-desktop qml6-module-qtcore qml6-module-qtquick-dialogs"
case "$1-$2" in
  gnome-build) apt libgtk-4-dev libadwaita-1-dev ;;
  gnome-run) apt $desktop libadwaita-1-0 adwaita-icon-theme; chess ;;
  plasma-build) apt qt6-declarative-dev $plasma ;;
  plasma-run) apt $desktop $plasma libqt6svg6 breeze-icon-theme; chess ;;
  android-build)
    sdk="${ANDROID_HOME:?}"
    (yes || true) | "$sdk/cmdline-tools/latest/bin/sdkmanager" --install "ndk;30.0.16248370" >/dev/null
    rustup target add x86_64-linux-android aarch64-linux-android
    command -v cargo-ndk >/dev/null || cargo install --quiet --locked cargo-ndk ;;
  android-run)
    pip3 install -q --break-system-packages uiautomator2 chess
    sdk="${ANDROID_HOME:?}"; tools="$sdk/cmdline-tools/latest/bin"; image="system-images;android-36;google_apis;x86_64"
    # Otherwise the two tools look for the phone in different folders.
    export ANDROID_AVD_HOME="$HOME/.android/avd"; mkdir -p "$ANDROID_AVD_HOME"
    sudo chmod 666 /dev/kvm
    (yes || true) | "$tools/sdkmanager" --install "$image" emulator platform-tools >/dev/null
    echo no | "$tools/avdmanager" create avd --force --name phone --package "$image" --device pixel_7 >/dev/null
    echo "$sdk/platform-tools" >> "${GITHUB_PATH:-/dev/null}"
    nohup "$sdk/emulator/emulator" -avd phone -no-window -no-audio -no-boot-anim -no-snapshot \
      -gpu swiftshader_indirect -memory 4096 > emulator.log 2>&1 &
    timeout 300 "$sdk/platform-tools/adb" wait-for-device || { cat emulator.log; exit 1; }
    for _ in $(seq 180); do
      [ "$("$sdk/platform-tools/adb" shell getprop sys.boot_completed | tr -d '\r')" = 1 ] && break; sleep 2
    done
    "$sdk/platform-tools/adb" shell getprop ro.build.version.release
    nohup "$sdk/platform-tools/adb" logcat '*:I' > logcat.txt 2>&1 &
    sleep 10 ;;
  windows-run) pip install -q uiautomation chess ;;
  macos-run) pip3 install -q --break-system-packages pyobjc-framework-ApplicationServices pyobjc-framework-Cocoa pyobjc-framework-Quartz chess ;;
esac
