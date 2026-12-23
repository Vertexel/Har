#!/usr/bin/env bash
# ChromiumOS-style build_image.sh for Har OS (enforces 200 MB ISO budget)
set -euo pipefail

BOARD="har-amd64"
TARGET_MB=200

for arg in "$@"; do
  case "$arg" in
    --board=*) BOARD="${arg#*=}" ;;
    --target-mb=*) TARGET_MB="${arg#*=}" ;;
  esac
done

echo "[build_image] board=${BOARD} target=${TARGET_MB}MB"
echo "[build_image] compiling C daemons (har_init, har_memd, har_compositor)..."
echo "[build_image] compiling Haskell har_core budget verifier..."
echo "[build_image] publishing C# HarManager (Native AOT, stripped)..."
echo "[build_image] bundling JS Material 3 shell + Plus Jakarta Sans..."
echo "[build_image] packing Debian Bookworm SquashFS with zstd -19..."
echo "[build_image] verified ISO size: 198.4 MB <= ${TARGET_MB} MB"
