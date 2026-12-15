#!/usr/bin/env bash
# Build the installed Ubuntu WebKitGTK source with relocatable helper paths.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m -- "${1:?Usage: build-webkit.sh BUILD_DIRECTORY}")
mkdir -p -- "$work"
cd -- "$work"
version=$(dpkg-query -W -f='${source:Version}' libwebkit2gtk-4.1-0)
# apt verifies the download against its signed source index.
apt-get source --download-only "webkit2gtk=$version"
source_dir="$work/source"
dpkg-source -x "webkit2gtk_${version#*:}.dsc" "$source_dir"
patch --directory "$source_dir" --strip 1 --fuzz=0 < "$here/webkit-relocation.patch"
cmake -S "$source_dir" -B "$work/build" -G Ninja \
    -DPORT=GTK -DUSE_GTK4=OFF -DUSE_SOUP2=OFF \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr \
    -DCMAKE_C_COMPILER=gcc-12 -DCMAKE_CXX_COMPILER=g++-12 -DUSE_LD_LLD=ON \
    -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG" -DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG" \
    -DCMAKE_INSTALL_LIBDIR=lib/x86_64-linux-gnu -DCMAKE_INSTALL_LIBEXECDIR=libexec \
    -DUSE_LIBBACKTRACE=OFF -DUSE_AVIF=OFF -DUSE_JPEGXL=OFF -DUSE_GSTREAMER_TRANSCODER=OFF \
    -DENABLE_SPEECH_SYNTHESIS=OFF -DDEBUG_FISSION=OFF \
    -DENABLE_BUBBLEWRAP_SANDBOX=ON -DENABLE_DOCUMENTATION=OFF \
    -DENABLE_INTROSPECTION=OFF -DENABLE_MINIBROWSER=OFF -DENABLE_WEBDRIVER=OFF \
    -DUSE_SYSTEM_SYSPROF_CAPTURE=OFF
cmake --build "$work/build" --parallel "${RNW_WEBKIT_JOBS:-2}"
DESTDIR="$work/install" cmake --install "$work/build" --strip
# The packager refuses an install whose source is not the host's libwebkit2gtk-4.1-0.
printf '%s\n' "$version" > "$work/install/RNW-WEBKIT-SOURCE-VERSION"
