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
    # Only for the emulator. That also saves compiling Stockfish, which is only for phones.
    sed -i 's/"debug" to listOf("arm64-v8a", "x86_64")/"debug" to listOf("x86_64")/' apps/android/app/build.gradle.kts
    # The program for phones takes ten minutes to get as small as possible. Not needed here.
    export CARGO_PROFILE_RELEASE_LTO=off CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16
    (cd apps/android && ./gradlew --quiet --no-daemon assembleDebug)
    cp apps/android/app/build/outputs/apk/debug/app-debug.apk ../app/cheese.apk ;;
esac
