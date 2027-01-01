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
esac
