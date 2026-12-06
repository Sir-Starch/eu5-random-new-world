#!/usr/bin/env bash
# Ubuntu 22.04 build hosts need the installed WebKit version and its matching source index.
set -euo pipefail
sudo add-apt-repository --yes --enable-source universe
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    bubblewrap xdg-dbus-proxy cmake ninja-build lld pkg-config libxdo-dev libssl-dev \
    libwebkit2gtk-4.1-dev librsvg2-dev librsvg2-common libgdk-pixbuf2.0-bin glib-networking \
    libegl1 libgl1 libgles2 libgl1-mesa-dri libxkbcommon0 libxkbcommon-x11-0 libfontconfig1 \
    libxcb-cursor0 libxcb-xkb1 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 \
    libxcb-shape0 libxcb-xinerama0 libxcb-randr0 libxcb-xfixes0 libxcb-render0 libxcb-shm0 libxcb-glx0 libxcb-sync1 \
    fonts-dejavu-core fonts-noto-cjk shared-mime-info desktop-file-utils squashfs-tools
sudo apt-get build-dep -y --no-install-recommends webkit2gtk
