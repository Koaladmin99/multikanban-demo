#!/bin/sh
# Installe le CLI/daemon Multica (même version que le serveur) dans /usr/local/bin.
# Usage : install-multica-cli.sh v0.3.12
set -eu
TAG="${1:?version Multica requise (ex. v0.3.12)}"
VERSION="${TAG#v}"
case "$(uname -m)" in
  x86_64)        ARCH=amd64 ;;
  aarch64|arm64) ARCH=arm64 ;;
  *) echo "Architecture non supportée : $(uname -m)" >&2; exit 1 ;;
esac
URL="https://github.com/multica-ai/multica/releases/download/${TAG}/multica-cli-${VERSION}-linux-${ARCH}.tar.gz"
TMP="$(mktemp -d)"
echo "Téléchargement ${URL}"
curl -fsSL --retry 3 "$URL" -o "$TMP/multica.tar.gz"
tar -xzf "$TMP/multica.tar.gz" -C "$TMP" multica
install -m 0755 "$TMP/multica" /usr/local/bin/multica
rm -rf "$TMP"
multica version || true
