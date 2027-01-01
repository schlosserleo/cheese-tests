#!/bin/bash
# fetch.sh SYSTEM TAG : puts the finished app of a release into the folder app, like build.sh does
set -euo pipefail
tag=$2; version=${tag#v}; from=https://git.twinkspace.org/Leo/cheese/releases/download/$tag
mkdir -p app release
case "$1" in
  gnome)
    curl -fsSL -o release/cheese.deb "$from/cheese-chess_${version}_amd64.deb"
    dpkg-deb -x release/cheese.deb release; cp release/usr/bin/cheese-chess app/cheese ;;
  macos)
    curl -fsSL -o release/cheese.zip "$from/cheese-$version-macos.zip"
    unzip -q release/cheese.zip -d release; cp -R release/cheese/cheese.app app/ ;;
  windows)
    curl -fsSL -o release/cheese.zip "$from/cheese-$version-windows-x64.zip"
    # Git has no unzip there, but the tar of Windows knows zips.
    /c/Windows/System32/tar.exe -xf release/cheese.zip -C app ;;
  *) echo "a release has nothing for $1 that can be tested here"; exit 1 ;;
esac
