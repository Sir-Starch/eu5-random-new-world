#!/usr/bin/env bash
# Run inside the Alpine build container, or on an Alpine build host with the same dependencies.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p -- "${1:?Usage: build-appimage-runtime.sh OUTPUT_DIRECTORY}"
output=$(cd -- "$1" && pwd -P)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd -- "$work"
revision=dd6cebedcbddde9c82f89b011e8e1d40b6e43868
curl --fail --location --retry 3 --silent --show-error \
    "https://codeload.github.com/AppImage/type2-runtime/tar.gz/$revision" --output type2-runtime.tar.gz
printf '%s\n' 'f5fec23be76e50e2445ed2d018bac49b367490fc483c62c4637e99ec705d27ba  type2-runtime.tar.gz' | sha256sum -c
mkdir source
tar -xf type2-runtime.tar.gz --strip-components=1 -C source
cd source
patch --batch --fuzz=0 -p1 < "$here/appimage-extraction.patch"
# We only link libfuse. Its installation must not create device nodes in the container.
sed -i 's/meson configure --default-library static/meson configure --default-library static -Dutils=false -Dtests=false -Dexamples=false/' \
    scripts/common/install-dependencies.sh
bash scripts/common/install-dependencies.sh
bash scripts/build-runtime.sh
install -m755 out/runtime-x86_64 "$output/runtime-x86_64"
install -m644 LICENSE "$output/runtime-LICENSE"

# Preserve the sources for the statically linked runtime and the Alpine package versions.
cd "$work"
curl --fail --location --retry 3 --silent --show-error \
    https://github.com/libfuse/libfuse/releases/download/fuse-3.15.0/fuse-3.15.0.tar.xz \
    --output fuse-3.15.0.tar.xz
curl --fail --location --retry 3 --silent --show-error \
    https://github.com/vasi/squashfuse/archive/0.5.2.tar.gz --output squashfuse-0.5.2.tar.gz
curl --fail --location --retry 3 --silent --show-error \
    https://raw.githubusercontent.com/microsoft/mimalloc/v2.1.7/LICENSE --output mimalloc-LICENSE
sha256sum -c <<'HASHES'
70589cfd5e1cff7ccd6ac91c86c01be340b227285c5e200baa284e401eea2ca0  fuse-3.15.0.tar.xz
db0238c5981dabbd80ee09ae15387f390091668ca060a7bc38047912491443d3  squashfuse-0.5.2.tar.gz
19c99805e7a44a34b297a75d1edea9985e300066dfc024d5c99d4236d4573b5d  mimalloc-LICENSE
HASHES
apk list --installed | grep -E '^(mimalloc2-dev|musl|zlib-static|zstd-static)-[0-9]' > alpine-packages.txt
install -m644 alpine-packages.txt mimalloc-LICENSE "$output/"
cp -- "$here/appimage-extraction.patch" "$here/build-appimage-runtime.sh" .
tar -cf "$output/appimage-runtime-sources.tar" type2-runtime.tar.gz fuse-3.15.0.tar.xz \
    squashfuse-0.5.2.tar.gz alpine-packages.txt mimalloc-LICENSE appimage-extraction.patch \
    build-appimage-runtime.sh
