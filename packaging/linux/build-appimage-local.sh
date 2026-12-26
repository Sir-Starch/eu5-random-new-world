#!/usr/bin/env bash
# Build and verify the AppImage and AUR recipe on this machine, in podman containers.
# WebKitGTK is not compiled: the patched files come unchanged out of an earlier release's
# AppImage built from the same Ubuntu source. When Ubuntu ships a new WebKitGTK source,
# pass an empty PREVIOUS_APPIMAGE once to compile it (about an hour on 16 threads).
# Usage, from a clean checkout of the release commit: build-appimage-local.sh vX.Y.Z PREVIOUS_APPIMAGE
set -euo pipefail
tag=${1:?Usage: build-appimage-local.sh vX.Y.Z PREVIOUS_APPIMAGE}
previous=${2?Usage: build-appimage-local.sh vX.Y.Z PREVIOUS_APPIMAGE}
root=$(cd -- "$(dirname -- "$0")/../.." && pwd)
cd -- "$root"
mkdir -p build/appimage-tools build/previous
if [[ -n $previous ]]; then
    previous=$(realpath -- "$previous")
    chmod +x "$previous"
    (cd build/previous && "$previous" --appimage-extract >/dev/null)
fi
podman run --rm -v "$root:/rnw" docker.io/library/alpine@sha256:2d8a11041a92082ba21e364dec73559ce44f1de69b60fa68315f6d3774e59117 sh -ec '
    apk add --no-cache ca-certificates curl wget bash alpine-sdk util-linux strace file autoconf automake libtool xz eudev-dev gettext-dev linux-headers meson zstd-dev zstd-static zlib-dev zlib-static clang musl-dev mimalloc-dev
    bash /rnw/packaging/linux/build-appimage-runtime.sh /rnw/build/appimage-tools
'
podman run --rm -v "$root:/rnw" -w /rnw -e RELEASE_TAG="$tag" -e DEBIAN_FRONTEND=noninteractive \
    docker.io/library/ubuntu:22.04 bash packaging/linux/build-appimage-ubuntu.sh
for image in docker.io/library/ubuntu:22.04 docker.io/library/debian:12-slim; do
    podman run --rm --init --cap-add SYS_ADMIN --security-opt seccomp=unconfined \
        --security-opt apparmor=unconfined -v "$root:/rnw:ro" "$image" bash -ec '
            apt-get update -qq
            apt-get install -y --no-install-recommends dbus-x11 xvfb xauth xdotool imagemagick jq procps tesseract-ocr
            if ldconfig -p | grep -Eq "libwebkit2gtk|libQt6|libfuse"; then exit 1; fi
            useradd -m smoke
            runuser -u smoke -- dbus-run-session -- xvfb-run -a -s "-screen 0 1600x1000x24" \
                /rnw/packaging/linux/smoke.sh /rnw/dist/linux/*.AppImage /tmp/rnw-smoke
        '
done
mkdir -p dist/aur-metadata
podman run --rm --init --cap-add SYS_ADMIN --security-opt seccomp=unconfined \
    --security-opt apparmor=unconfined -v "$root:/rnw:ro" -v "$root/dist/aur-metadata:/metadata" \
    docker.io/library/archlinux:base bash -ec '
        pacman -Syu --noconfirm --needed base-devel dbus weston imagemagick jq tesseract tesseract-data-eng
        useradd -m smoke
        install -d -o smoke -g smoke /tmp/aur
        cp /rnw/dist/aur/PKGBUILD /rnw/dist/linux/*.AppImage /tmp/aur/
        cd /tmp/aur
        runuser -u smoke -- makepkg --noconfirm
        pacman -U --noconfirm ./*.pkg.tar.zst
        if ldconfig -p | grep -Eq "libwebkit2gtk|libQt6|libfuse"; then exit 1; fi
        runuser -u smoke -- dbus-run-session -- \
            /rnw/packaging/linux/smoke.sh /usr/bin/random-new-world /tmp/rnw-smoke wayland
        cp PKGBUILD /metadata/
        runuser -u smoke -- makepkg --printsrcinfo > /metadata/.SRCINFO
    '
tar -C dist/aur-metadata -czf dist/RandomNewWorld-AUR.tar.gz PKGBUILD .SRCINFO
echo "Built and verified: $(ls dist/linux/*.AppImage)"
