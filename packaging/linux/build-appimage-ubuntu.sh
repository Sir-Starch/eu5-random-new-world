#!/usr/bin/env bash
# The Ubuntu 22.04 half of build-appimage-local.sh; runs as root inside its container.
set -euo pipefail
cd /rnw
apt-get update
apt-get upgrade -y
# sudo drops the environment, and tzdata would then stop to ask for a time zone.
mkdir -p /etc/sudoers.d
echo 'Defaults env_keep += "DEBIAN_FRONTEND"' > /etc/sudoers.d/noninteractive
apt-get install -y --no-install-recommends sudo software-properties-common curl ca-certificates \
    xz-utils git build-essential binutils file patchelf dpkg-dev gcc-12 g++-12
packaging/linux/build-dependencies.sh
curl -fsSL https://astral.sh/uv/install.sh | sh
curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.100.1
node=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | awk '/linux-x64.tar.xz/ {print $2}')
curl -fsSL "https://nodejs.org/dist/latest-v22.x/$node" | tar -xJ -C /usr/local --strip-components=1
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH" UV_PYTHON=3.12 UV_PROJECT_ENVIRONMENT=/root/venv
uv sync --locked --group gui --group packaging
uv run --locked --group packaging python packaging/build.py
packaging/linux/build-tools.sh build/appimage-tools
install=build/portable-webkit/install
if [[ -d build/previous/squashfs-root ]]; then
    source_dir=build/previous/squashfs-root/usr/lib/random-new-world
    version=$(dpkg-query -W -f='${source:Version}' libwebkit2gtk-4.1-0)
    built=$(awk -F '\t' '$1 == "libwebkit2gtk-4.1-0" {print $4}' "$source_dir/licenses/linux/ubuntu-packages.tsv")
    if [[ $built != "$version" ]]; then
        echo "The previous AppImage has WebKitGTK $built, Ubuntu now ships $version" >&2
        exit 1
    fi
    lib=$install/usr/lib/x86_64-linux-gnu
    helpers=$install/usr/libexec/webkit2gtk-4.1
    mkdir -p "$lib/webkit2gtk-4.1/injected-bundle" "$helpers"
    cp "$source_dir"/runtime/lib/{libwebkit2gtk-4.1.so.0,libjavascriptcoregtk-4.1.so.0} "$lib/"
    cp "$source_dir"/runtime/libexec/WebKit*Process "$helpers/"
    cp "$source_dir"/runtime/libexec/injected-bundle/libwebkit2gtkinjectedbundle.so "$lib/webkit2gtk-4.1/injected-bundle/"
    printf '%s\n' "$version" > "$install/RNW-WEBKIT-SOURCE-VERSION"
else
    RNW_WEBKIT_JOBS=16 packaging/linux/build-webkit.sh build/portable-webkit
fi
uv run python packaging/release.py appimage dist/RandomNewWorld dist/linux --tag "$RELEASE_TAG" \
    --webkit "$install" --tools build/appimage-tools
uv run python packaging/release.py aur dist/linux/*.AppImage dist/aur --tag "$RELEASE_TAG"
mkdir -p dist/linux-sources
cp build/appimage-tools/appimage-runtime-sources.tar \
    "dist/linux-sources/RandomNewWorld-${RELEASE_TAG#v}-AppImage-runtime-sources.tar"
packaging/linux/ubuntu-sources.sh \
    dist/RandomNewWorld.AppDir/usr/lib/random-new-world/licenses/linux/ubuntu-packages.tsv \
    "dist/linux-sources/RandomNewWorld-${RELEASE_TAG#v}-Ubuntu-runtime-sources.tar"
uv run python packaging/release.py checksum dist/linux-sources
