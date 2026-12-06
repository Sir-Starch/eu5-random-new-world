#!/usr/bin/env bash
# Fetch the x86-64 build tool and runtime from pinned upstream releases.
set -euo pipefail
destination=${1:?Usage: build-tools.sh DIRECTORY}
mkdir -p -- "$destination"
cd -- "$destination"
curl --fail --location --retry 3 --silent --show-error \
    https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage \
    --output appimagetool
curl --fail --location --retry 3 --silent --show-error \
sha256sum --check <<'HASHES'
ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0  appimagetool
HASHES
chmod +x appimagetool
