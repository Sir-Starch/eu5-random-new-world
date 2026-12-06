#!/usr/bin/env bash
# Preserve the exact corresponding source archives for the Ubuntu binaries in the AppImage.
set -euo pipefail
manifest=$(realpath -- "${1:?Usage: ubuntu-sources.sh MANIFEST OUTPUT_TAR}")
output=$(realpath -m -- "${2:?Usage: ubuntu-sources.sh MANIFEST OUTPUT_TAR}")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd -- "$work"
mapfile -t sources < <(awk -F '\t' 'NR > 1 {print $3 "=" $4}' "$manifest" | sort -u)
if (( ${#sources[@]} == 0 )); then
    exit 1
fi
apt-get source --download-only "${sources[@]}"
cp -- "$manifest" .
tar -cf "$output" -- .
