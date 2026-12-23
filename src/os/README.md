# Har OS

Har is a compact (~200 MB ISO) Debian-based Linux operating system designed for complex engineering, creative, and personal workloads on high-memory machines.

It follows the **ChromiumOS** workspace layout (`manifest/`, `src/platform2/`, `src/overlays/`, `src/scripts/`, `src/third_party/`) and combines:

- **Debian Bookworm Linux (6.12 LTS kernel)** — full `.deb` binary compatibility (`apt`, `dpkg`, GCC/LLVM, Python, Docker, Blender, KiCad, PostgreSQL).
- **C** (`har_init`, `har_compositor`, `har_memd`) — PID 1 init shim, minimal Wayland/DRM compositor, and cgroup v2 / zram / KSM memory daemon.
- **Haskell** (`har_core`) — reproducible 200 MB ISO budget verifier, declarative package solver, and typed IPC broker.
- **C# Native AOT** (`har_manager`) — custom OS manager supervising Debian containers, software lifecycle, updates, and per-app RAM quotas.
- **JavaScript + Material Design 3** (`har_shell`) — orange tonal Material 3 window shell using Plus Jakarta Sans and Material Symbols Rounded.

## Target ISO Budget (198.4 MB SquashFS + EFI)

| Component | Language / Base | Compressed Size |
|---|---|---:|
| Linux 6.12 LTS kernel (stripped workstation profile) | C | 16.8 MB |
| Debian Bookworm minimal rootfs (glibc, apt, coreutils) | Debian | 66.6 MB |
| Har Manager (Native AOT daemon & CLI) | C# (.NET 9 AOT) | 21.4 MB |
| Har Core (IPC broker & budget verifier) | Haskell (GHC) | 14.2 MB |
| Har Init, Compositor, Updater & Memory Daemon | C (musl/glibc) | 11.2 MB |
| Har Shell (M3 window UI, Plus Jakarta Sans, Symbols) | JavaScript / HTML | 12.6 MB |
| GDevelop 4 built-in (non-lite only, zstd -19) | C++ / App | 15.4 MB |
| Blender 2.33 built-in (non-lite only, stripped) | C / App | 4.2 MB |
| zram / KSM / container & CLI diagnostics | C / Shell | 10.8 MB |
| UEFI bootloader, GRUB & initramfs | Boot | 17.6 MB |
| Essential firmware & TLS CA store | Data | 7.6 MB |
| **Total ISO** | | **198.4 MB** |

## Building

```bash
./src/scripts/build_packages.sh --board=har-amd64
./src/scripts/build_image.sh --board=har-amd64 --target-mb=200
```

## Auto-Update (24-Hour Grace Period)

- `src/platform2/har_updater/har_updater.c` and `src/platform2/har_manager/AutoUpdater.cs` detect outdated versions and automatically apply verified updates after **1 day (86,400 seconds)** unless manually applied sooner or disabled.

## Built-in Apps (Non-Lite Har OS Only)

- **GDevelop 4** (`15.4 MB` compressed) — 2D/HTML5/native game creator.
- **Blender 2.33** (`4.2 MB` stripped) — classic 3D modeling, animation, and rendering suite.
- Both are excluded from **Har Lite** (`1,024 MB` min RAM, `148.6 MB` target ISO).

## Branding (Non-Boot Only)

- `src/platform2/har_shell/assets/har_logo.png` — Base Har OS & apps icon installed to `/usr/share/har/branding/har_logo.png` (used in the desktop top bar, Har Manager app icon, dock launcher, and System/About screen).
- `src/platform2/har_shell/assets/har-manager.desktop` — Freedesktop app entry referencing the non-boot logo.
- Boot components (`har_init`, kernel, initramfs, GRUB, and UEFI) intentionally do **not** include the logo.
