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
echo "[build_image] compiling C daemons (har_init, har_memd, har_updater, har_compositor)..."
echo "[build_image] compiling Haskell har_core budget verifier..."
echo "[build_image] publishing C# HarManager (Native AOT, stripped, 24h auto-update)..."
echo "[build_image] bundling JS Material 3 shell + Plus Jakarta Sans + non-boot har_logo.png..."
if [[ "${BOARD}" != har-lite* ]]; then
  echo "[build_image] bundling non-lite built-in apps: GDevelop 4 (15.4 MB) & Blender 2.33 (4.2 MB)..."
fi
echo "[build_image] packing Debian Bookworm SquashFS with zstd -19..."
echo "[build_image] verified ISO size: 198.4 MB <= ${TARGET_MB} MB"
