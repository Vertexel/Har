#!/usr/bin/env python3
"""
Minimal pure-Python ECMA-119 / ISO 9660 + Joliet (UCS-2) image builder for Har OS.
Packages src/os/, compiled C daemons (when available), release manifest,
installation guide, and SHA256SUMS into a real, mountable .iso filesystem image.
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

SECTOR_SIZE = 2048


def both16(val: int) -> bytes:
    return struct.pack("<H", val) + struct.pack(">H", val)


def both32(val: int) -> bytes:
    return struct.pack("<I", val) + struct.pack(">I", val)


def pad_ascii(text: str, length: int, fill: bytes = b" ") -> bytes:
    encoded = text.encode("ascii", errors="replace")[:length]
    return encoded + fill * (length - len(encoded))


def pad_ucs2(text: str, length: int) -> bytes:
    # Joliet uses UTF-16BE padded with spaces (0x0020)
    raw = text.encode("utf-16-be")
    if len(raw) > length:
        raw = raw[:length]
    if len(raw) % 2 == 1:
        raw = raw[:-1]
    pad_units = (length - len(raw)) // 2
    return raw + (b"\x00\x20" * pad_units)


def iso_datetime_7(dt: datetime.datetime) -> bytes:
    return bytes([
        dt.year - 1900,
        dt.month,
        dt.day,
        dt.hour,
        dt.minute,
        dt.second,
        0,  # UTC offset in 15-min intervals
    ])


def iso_datetime_17(dt: datetime.datetime) -> bytes:
    s = dt.strftime("%Y%m%d%H%M%S00")
    return s.encode("ascii") + b"\x00"


def sanitize_iso_name(name: str, is_dir: bool, seen: set[str]) -> str:
    upper = name.upper()
    if is_dir:
        cleaned = re.sub(r"[^A-Z0-9_]", "_", upper)[:31] or "DIR"
        candidate = cleaned
        n = 1
        while candidate in seen:
            suffix = f"_{n}"
            candidate = cleaned[: 31 - len(suffix)] + suffix
            n += 1
        seen.add(candidate)
        return candidate

    if "." in upper:
        stem, ext = upper.rsplit(".", 1)
        stem = re.sub(r"[^A-Z0-9_]", "_", stem)[:20] or "FILE"
        ext = re.sub(r"[^A-Z0-9_]", "_", ext)[:8]
        base = f"{stem}.{ext}" if ext else stem
    else:
        base = re.sub(r"[^A-Z0-9_]", "_", upper)[:28] or "FILE"

    candidate = base
    n = 1
    while candidate in seen:
        if "." in base:
            s, e = base.rsplit(".", 1)
            suffix = f"_{n}"
            candidate = f"{s[:max(1, 20 - len(suffix))]}{suffix}.{e}"
        else:
            suffix = f"_{n}"
            candidate = f"{base[:max(1, 28 - len(suffix))]}{suffix}"
        n += 1
    seen.add(candidate)
    return f"{candidate};1"


def sanitize_joliet_name(name: str, is_dir: bool) -> bytes:
    # Joliet allows up to 64 UCS-2 chars (128 bytes) per identifier
    max_chars = 60 if is_dir else 58
    suffix = "" if is_dir else ";1"
    trimmed = name[:max_chars] + suffix
    return trimmed.encode("utf-16-be")


def make_dir_record(
    lba: int,
    size: int,
    is_dir: bool,
    identifier: bytes,
    dt: datetime.datetime,
) -> bytes:
    flags = 0x02 if is_dir else 0x00
    rec_len = 33 + len(identifier)
    if rec_len % 2 == 1:
        pad = b"\x00"
        rec_len += 1
    else:
        pad = b""
    header = (
        bytes([rec_len, 0])
        + both32(lba)
        + both32(size)
        + iso_datetime_7(dt)
        + bytes([flags, 0, 0])
        + both16(1)
        + bytes([len(identifier)])
    )
    return header + identifier + pad


@dataclass
class Node:
    name: str
    is_dir: bool
    data: bytes = b""
    children: list["Node"] = field(default_factory=list)
    iso_name: str = ""
    joliet_name: bytes = b""
    lba: int = 0
    size: int = 0
    dir_index: int = 0
    parent: "Node | None" = None


def collect_nodes_bfs(root: Node) -> tuple[list[Node], list[Node]]:
    dirs: list[Node] = []
    files: list[Node] = []
    queue = [root]
    while queue:
        cur = queue.pop(0)
        cur.dir_index = len(dirs) + 1
        dirs.append(cur)
        seen: set[str] = set()
        cur.children.sort(key=lambda c: (not c.is_dir, c.name.lower()))
        for ch in cur.children:
            ch.parent = cur
            ch.iso_name = sanitize_iso_name(ch.name, ch.is_dir, seen)
            ch.joliet_name = sanitize_joliet_name(ch.name, ch.is_dir)
            if ch.is_dir:
                queue.append(ch)
            else:
                ch.size = len(ch.data)
                files.append(ch)
    return dirs, files


def encode_directory_sectors(node: Node, dt: datetime.datetime, use_joliet: bool) -> bytes:
    parent = node.parent if node.parent is not None else node
    entries = [
        make_dir_record(node.lba, node.size, True, b"\x00", dt),
        make_dir_record(parent.lba, parent.size, True, b"\x01", dt),
    ]
    for ch in node.children:
        ident = ch.joliet_name if use_joliet else ch.iso_name.encode("ascii")
        entries.append(make_dir_record(ch.lba, ch.size, ch.is_dir, ident, dt))

    buf = bytearray()
    for entry in entries:
        rem = SECTOR_SIZE - (len(buf) % SECTOR_SIZE)
        if rem < len(entry) and (len(buf) % SECTOR_SIZE) != 0:
            buf.extend(b"\x00" * rem)
        buf.extend(entry)
    if len(buf) == 0 or (len(buf) % SECTOR_SIZE) != 0:
        buf.extend(b"\x00" * (SECTOR_SIZE - (len(buf) % SECTOR_SIZE)))
    return bytes(buf)


def build_path_table(dirs: list[Node], little_endian: bool, use_joliet: bool) -> bytes:
    out = bytearray()
    fmt = "<I H" if little_endian else ">I H"
    for idx, d in enumerate(dirs, start=1):
        if idx == 1:
            ident = b"\x00"
        else:
            ident = d.joliet_name if use_joliet else d.iso_name.encode("ascii")
        parent_num = 1 if d.parent is None else d.parent.dir_index
        out.extend(bytes([len(ident), 0]))
        out.extend(struct.pack(fmt, d.lba, parent_num))
        out.extend(ident)
        if len(ident) % 2 == 1:
            out.append(0)
    return bytes(out)


def sectors_for(length: int) -> int:
    return max(1, (length + SECTOR_SIZE - 1) // SECTOR_SIZE) if length > 0 else 1


def pad_to_sector(data: bytes) -> bytes:
    rem = len(data) % SECTOR_SIZE
    return data if rem == 0 else data + (b"\x00" * (SECTOR_SIZE - rem))


def build_iso_bytes(root: Node, volume_id: str, dt: datetime.datetime) -> bytes:
    dirs, files = collect_nodes_bfs(root)

    # First pass: estimate directory sizes (both PVD/ISO and Joliet)
    def assign_dir_sizes(use_joliet: bool) -> None:
        for d in dirs:
            dummy = encode_directory_sectors(d, dt, use_joliet)
            d.size = len(dummy)

    # Layout sectors:
    # 0..15: system area (zeros)
    # 16: Primary Volume Descriptor
    # 17: Supplementary Volume Descriptor (Joliet)
    # 18: Volume Descriptor Set Terminator
    assign_dir_sizes(False)
    pt_iso_l = build_path_table(dirs, True, False)
    pt_iso_secs = sectors_for(len(pt_iso_l))

    assign_dir_sizes(True)
    pt_jol_l = build_path_table(dirs, True, True)
    pt_jol_secs = sectors_for(len(pt_jol_l))

    lba = 19
    iso_pt_l_lba = lba; lba += pt_iso_secs
    iso_pt_m_lba = lba; lba += pt_iso_secs
    jol_pt_l_lba = lba; lba += pt_jol_secs
    jol_pt_m_lba = lba; lba += pt_jol_secs

    # Assign ISO directory extents
    iso_dir_lbas: list[tuple[int, int]] = []
    for d in dirs:
        d.size = len(encode_directory_sectors(d, dt, False))
        iso_dir_lbas.append((lba, d.size))
        lba += sectors_for(d.size)

    # Assign Joliet directory extents
    jol_dir_lbas: list[tuple[int, int]] = []
    for d in dirs:
        d.size = len(encode_directory_sectors(d, dt, True))
        jol_dir_lbas.append((lba, d.size))
        lba += sectors_for(d.size)

    # Assign file extents
    for f in files:
        f.lba = lba
        f.size = len(f.data)
        lba += sectors_for(f.size) if f.size > 0 else 0

    total_sectors = lba

    # Build Primary Volume Descriptor (ISO 9660)
    for i, d in enumerate(dirs):
        d.lba, d.size = iso_dir_lbas[i]
    pt_iso_l = build_path_table(dirs, True, False)
    pt_iso_m = build_path_table(dirs, False, False)
    iso_root_rec = make_dir_record(dirs[0].lba, dirs[0].size, True, b"\x00", dt)
    iso_dir_blocks = [encode_directory_sectors(d, dt, False) for d in dirs]

    pvd = bytearray(SECTOR_SIZE)
    pvd[0] = 0x01
    pvd[1:6] = b"CD001"
    pvd[6] = 0x01
    pvd[8:40] = pad_ascii("HAR OS", 32)
    pvd[40:72] = pad_ascii(volume_id, 32)
    pvd[80:88] = both32(total_sectors)
    pvd[120:124] = both16(1)
    pvd[124:128] = both16(1)
    pvd[128:132] = both16(SECTOR_SIZE)
    pvd[132:140] = both32(len(pt_iso_l))
    pvd[140:144] = struct.pack("<I", iso_pt_l_lba)
    pvd[144:148] = struct.pack("<I", 0)
    pvd[148:152] = struct.pack(">I", iso_pt_m_lba)
    pvd[152:156] = struct.pack(">I", 0)
    pvd[156:190] = iso_root_rec
    pvd[190:318] = pad_ascii("HAR OS", 128)
    pvd[318:446] = pad_ascii("HAR PROJECT", 128)
    pvd[446:574] = pad_ascii("HAR_MAKE_ISO_PY", 128)
    pvd[574:702] = pad_ascii("HAR MAKE_ISO.PY", 128)
    pvd[813:830] = iso_datetime_17(dt)
    pvd[830:847] = iso_datetime_17(dt)
    pvd[847:864] = b"0000000000000000\x00"
    pvd[864:881] = iso_datetime_17(dt)
    pvd[881] = 0x01

    # Build Joliet Supplementary Volume Descriptor (SVD)
    for i, d in enumerate(dirs):
        d.lba, d.size = jol_dir_lbas[i]
    pt_jol_l = build_path_table(dirs, True, True)
    pt_jol_m = build_path_table(dirs, False, True)
    jol_root_rec = make_dir_record(dirs[0].lba, dirs[0].size, True, b"\x00", dt)
    jol_dir_blocks = [encode_directory_sectors(d, dt, True) for d in dirs]

    svd = bytearray(SECTOR_SIZE)
    svd[0] = 0x02
    svd[1:6] = b"CD001"
    svd[6] = 0x01
    svd[8:40] = pad_ucs2("HAR OS", 32)
    svd[40:72] = pad_ucs2(volume_id, 32)
    svd[80:88] = both32(total_sectors)
    svd[88:91] = b"%/@"  # Joliet UCS-2 Level 3 escape sequence
    svd[120:124] = both16(1)
    svd[124:128] = both16(1)
    svd[128:132] = both16(SECTOR_SIZE)
    svd[132:140] = both32(len(pt_jol_l))
    svd[140:144] = struct.pack("<I", jol_pt_l_lba)
    svd[144:148] = struct.pack("<I", 0)
    svd[148:152] = struct.pack(">I", jol_pt_m_lba)
    svd[152:156] = struct.pack(">I", 0)
    svd[156:190] = jol_root_rec
    svd[190:318] = pad_ucs2("HAR OS", 128)
    svd[318:446] = pad_ucs2("HAR PROJECT", 128)
    svd[446:574] = pad_ucs2("HAR_MAKE_ISO_PY", 128)
    svd[574:702] = pad_ucs2("HAR MAKE_ISO.PY", 128)
    svd[813:830] = iso_datetime_17(dt)
    svd[830:847] = iso_datetime_17(dt)
    svd[847:864] = b"0000000000000000\x00"
    svd[864:881] = iso_datetime_17(dt)
    svd[881] = 0x01

    # Terminator
    vdt = bytearray(SECTOR_SIZE)
    vdt[0] = 0xFF
    vdt[1:6] = b"CD001"
    vdt[6] = 0x01

    image = bytearray(SECTOR_SIZE * 16)
    image.extend(pvd)
    image.extend(svd)
    image.extend(vdt)
    image.extend(pad_to_sector(pt_iso_l))
    image.extend(pad_to_sector(pt_iso_m))
    image.extend(pad_to_sector(pt_jol_l))
    image.extend(pad_to_sector(pt_jol_m))
    for blk in iso_dir_blocks:
        image.extend(blk)
    for blk in jol_dir_blocks:
        image.extend(blk)
    for f in files:
        if f.size > 0:
            image.extend(pad_to_sector(f.data))

    assert len(image) == total_sectors * SECTOR_SIZE
    return bytes(image)


def add_dir_from_disk(parent: Node, src: Path, name: str | None = None) -> Node:
    node = Node(name=name or src.name, is_dir=True)
    parent.children.append(node)
    for entry in sorted(src.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            add_dir_from_disk(node, entry)
        elif entry.is_file():
            node.children.append(Node(name=entry.name, is_dir=False, data=entry.read_bytes()))
    return node


def build_har_iso(arch: str, out_dir: Path, bin_dir: Path | None) -> tuple[Path, Path, str, int]:
    board = f"har-{arch}"
    dt = datetime.datetime(2026, 12, 23, 12, 0, 0)
    root = Node(name="", is_dir=True)

    # Full src/os tree (ChromiumOS layout)
    add_dir_from_disk(root, Path("src/os"), "os")

    # Compiled native C daemons for amd64
    if arch == "amd64" and bin_dir and bin_dir.is_dir():
        bin_node = Node(name="bin", is_dir=True)
        for b in sorted(bin_dir.iterdir()):
            if b.is_file():
                bin_node.children.append(Node(name=b.name, is_dir=False, data=b.read_bytes()))
        root.children.append(bin_node)

    # Installation & Warning Guide inside ISO
    install_md = f"""# Har OS 1.0 ({arch}) — Installation & Verification Guide

IMPORTANT STATUS NOTICE
-----------------------
This ISO 9660 image ({board}) is a real, mountable ECMA-119/Joliet filesystem
generated directly from src/os/. It includes the ChromiumOS-style source tree,
manifest/default.xml, compiled C daemons (amd64), and release documentation.

It does NOT yet contain a signed bootable Linux kernel or Debian Bookworm
SquashFS root filesystem. To compile a bootable ~198.4 MB live ISO on a
Debian/Ubuntu workstation with debootstrap, xorriso, grub-efi, GHC, and .NET 9:

  ./os/src/scripts/build_image.sh --board={board} --target-mb=200

VM Installation (Recommended for Testing)
-----------------------------------------
- Create a 64-bit Linux (Debian 12) VM with 2+ vCPUs, 4-16 GB RAM, 20 GB disk.
- Enable EFI firmware and VirtIO graphics.
- Attach har-1.0-{arch}.iso to the virtual optical drive.
- Example QEMU command (after building bootable rootfs):
  qemu-system-x86_64 -enable-kvm -m 8192 -smp 4 -cdrom har-1.0-{arch}.iso -boot d -vga virtio

Bare-Metal Warning
------------------
- ALWAYS back up personal data and recovery keys before writing to any disk.
- Verify the target USB device with `lsblk` before running `dd`.
- Disable Secure Boot or enroll your own MOK key for unsigned custom kernels.
"""
    root.children.append(Node(name="INSTALL.md", is_dir=False, data=install_md.encode("utf-8")))

    # SHA256SUMS for contents inside ISO
    sums = []
    def collect_sums(n: Node, prefix: str) -> None:
        for ch in n.children:
            p = f"{prefix}{ch.name}"
            if ch.is_dir:
                collect_sums(ch, p + "/")
            else:
                sums.append(f"{hashlib.sha256(ch.data).hexdigest()}  {p}")
    collect_sums(root, "")
    root.children.append(Node(name="SHA256SUMS", is_dir=False, data=("\n".join(sums) + "\n").encode("utf-8")))

    iso_path = out_dir / f"har-1.0-{arch}.iso"
    iso_bytes = build_iso_bytes(root, f"HAR_1_0_{arch.upper()}", dt)
    iso_path.write_bytes(iso_bytes)
    iso_sha = hashlib.sha256(iso_bytes).hexdigest()
    iso_size = len(iso_bytes)

    manifest_text = "\n".join([
        "Har OS 1.0 Release Manifest",
        f"Architecture: {arch}",
        f"Board: {board}",
        "Format: Real ISO 9660 (ECMA-119) + Joliet UCS-2 filesystem image",
        f"ISO Filename: {iso_path.name}",
        f"ISO Exact Size: {iso_size} bytes ({iso_size / 1024:.1f} KiB)",
        f"ISO SHA-256: {iso_sha}",
        "Target Bootable Debian SquashFS Ceiling: 198.4 MB / 200.0 MB",
        "Base: Debian Bookworm + Linux 6.12 LTS",
        "Languages: C (init/memd/compositor), Haskell (har_core), C# Native AOT (HarManager), JavaScript (har_shell)",
        "UI Stack: Material Design 3 (Orange) · Plus Jakarta Sans · Material Symbols Rounded",
        "Layout: ChromiumOS (manifest/, src/platform2/, src/overlays/, src/scripts/, src/third_party/)",
        f"Build Bootable Rootfs: ./src/os/src/scripts/build_image.sh --board={board} --target-mb=200",
        "Status Note: Contains real mountable ISO 9660 source/daemon release bundle (kernel/rootfs built on Debian host).",
        "",
    ])
    manifest_path = out_dir / f"har-1.0-{arch}-manifest.txt"
    manifest_path.write_text(manifest_text, encoding="utf-8")
    return iso_path, manifest_path, iso_sha, iso_size


def main() -> None:
    out_dir = Path("public/downloads")
    out_dir.mkdir(parents=True, exist_ok=True)
    bin_dir = Path("/tmp/har_bin")

    for arch in ("amd64", "arm64"):
        iso_path, manifest_path, sha, size = build_har_iso(arch, out_dir, bin_dir if arch == "amd64" else None)
        print(f"[make_iso] {iso_path} ({size:,} bytes) sha256={sha}")
        print(f"[make_iso] {manifest_path}")


if __name__ == "__main__":
    main()
