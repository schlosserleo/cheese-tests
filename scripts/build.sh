#!/bin/bash
# build.sh SYSTEM : builds the app from the folder cheese into the folder app
set -euo pipefail
mkdir -p app
cd cheese
case "$1" in
  gnome) cargo build --locked -p cheese-linux; cp target/debug/cheese ../app/ ;;
  plasma) cargo build --locked -p cheese-plasma; cp target/debug/cheese ../app/cheese-plasma ;;
  macos) bash apps/macos/package.sh --trial; cp -R target/macos-package/trial/cheese/cheese.app ../app/ ;;
  windows) pwsh apps/windows/package.ps1 -Trial; cp -r target/windows-package/trial/cheese ../app/ ;;
  android)
    # Only for the emulator, and with a Stockfish for it. The one for phones takes ten minutes.
    sed -i -e 's/"debug" to listOf("arm64-v8a", "x86_64")/"debug" to listOf("x86_64")/' \
      -e 's/ARCH=arm64-universal/ARCH=x86-64-sse41-popcnt/' \
      -e 's|"arm64-v8a/libstockfish.so"|"x86_64/libstockfish.so"|' apps/android/app/build.gradle.kts
    git --no-pager diff --stat
    (cd apps/android && ./gradlew --no-daemon --console=plain assembleDebug)
    cp apps/android/app/build/outputs/apk/debug/app-debug.apk ../app/cheese.apk ;;
esac
