#!/usr/bin/env python3
"""
Pure-Python ECMA-119 / ISO 9660 + Joliet (UCS-2) builder for Har OS & Har Lite.
Generates real, mountable .iso images and matching manifests for every
Debian Bookworm architecture supported by Har.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

SECTOR_SIZE = 2048

ARCH_SPECS = [
    {"id": "amd64",    "label": "x86_64 (x64)",       "family": "x86",    "bits": 64, "tier": "Tier 1", "target_mb": 198.4, "lite_mb": 148.6, "devices": "Intel & AMD PCs, workstations, QEMU/VirtualBox"},
    {"id": "arm64",    "label": "ARM64 (AArch64)",    "family": "ARM",    "bits": 64, "tier": "Tier 1", "target_mb": 186.2, "lite_mb": 139.8, "devices": "Apple Silicon VMs, Raspberry Pi 4/5, ARM servers"},
    {"id": "armhf",    "label": "ARM32 (armhf)",      "family": "ARM",    "bits": 32, "tier": "Tier 2", "target_mb": 176.5, "lite_mb": 132.4, "devices": "Raspberry Pi 2/3, ARMv7-A hard-float SBCs"},
    {"id": "armel",    "label": "ARM32 (armel)",      "family": "ARM",    "bits": 32, "tier": "Lite",   "target_mb": 172.8, "lite_mb": 128.6, "devices": "ARMv5TE soft-float embedded boards"},
    {"id": "i386",     "label": "x86 32-bit (i386)",  "family": "x86",    "bits": 32, "tier": "Lite",   "target_mb": 182.0, "lite_mb": 136.2, "devices": "Legacy 32-bit Intel/AMD laptops & netbooks"},
    {"id": "riscv64",  "label": "RISC-V 64-bit",      "family": "RISC-V", "bits": 64, "tier": "Tier 2", "target_mb": 189.4, "lite_mb": 142.0, "devices": "VisionFive 2, SiFive Unmatched, QEMU RISC-V"},
    {"id": "ppc64el",  "label": "POWER (ppc64el)",    "family": "POWER",  "bits": 64, "tier": "Tier 2", "target_mb": 193.6, "lite_mb": 145.4, "devices": "IBM POWER8/9/10 little-endian servers"},
    {"id": "s390x",    "label": "IBM Z (s390x)",      "family": "IBM Z",  "bits": 64, "tier": "Tier 2", "target_mb": 190.8, "lite_mb": 143.2, "devices": "LinuxONE & IBM Z mainframe guests"},
    {"id": "mips64el", "label": "MIPS64 (mips64el)",  "family": "MIPS",   "bits": 64, "tier": "Tier 3", "target_mb": 188.2, "lite_mb": 141.0, "devices": "Loongson & MIPS64 little-endian hardware"},
]

EDITION_SPECS = [
    {
        "id": "har",
        "name": "Har OS",
        "prefix": "har-1.0",
        "min_ram_mb": 4096,
        "rec_ram_mb": 16384,
        "os_resident_mb": 220,
        "zram_percent": 50,
        "ksm_default": "on",
        "ceiling_mb": 200.0,
        "summary": "Workstation edition for heavy compilers, CAD, Docker, databases, and personal multitasking.",
    },
    {
        "id": "har-lite",
        "name": "Har Lite",
        "prefix": "har-lite-1.0",
        "min_ram_mb": 1024,
        "rec_ram_mb": 2048,
        "os_resident_mb": 118,
        "zram_percent": 100,
        "ksm_default": "off",
        "ceiling_mb": 160.0,
        "summary": "Lightweight 1,024 MB minimum-RAM edition for everyday browsing, writing, notes, SSH, and older hardware.",
    },
]


def both16(val: int) -> bytes:
    return struct.pack("<H", val) + struct.pack(">H", val)


def both32(val: int) -> bytes:
    return struct.pack("<I", val) + struct.pack(">I", val)


def pad_ascii(text: str, length: int, fill: bytes = b" ") -> bytes:
    encoded = text.encode("ascii", errors="replace")[:length]
    return encoded + fill * (length - len(encoded))


def pad_ucs2(text: str, length: int) -> bytes:
    raw = text.encode("utf-16-be")[:length]
    if len(raw) % 2 == 1:
        raw = raw[:-1]
    return raw + (b"\x00\x20" * ((length - len(raw)) // 2))


def iso_datetime_7(dt: datetime.datetime) -> bytes:
    return bytes([dt.year - 1900, dt.month, dt.day, dt.hour, dt.minute, dt.second, 0])


def iso_datetime_17(dt: datetime.datetime) -> bytes:
    return dt.strftime("%Y%m%d%H%M%S00").encode("ascii") + b"\x00"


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
    max_chars = 60 if is_dir else 58
    suffix = "" if is_dir else ";1"
    return (name[:max_chars] + suffix).encode("utf-16-be")


def make_dir_record(lba: int, size: int, is_dir: bool, identifier: bytes, dt: datetime.datetime) -> bytes:
    flags = 0x02 if is_dir else 0x00
    rec_len = 33 + len(identifier)
    pad = b"\x00" if rec_len % 2 == 1 else b""
    rec_len += len(pad)
    return (
        bytes([rec_len, 0])
        + both32(lba)
        + both32(size)
        + iso_datetime_7(dt)
        + bytes([flags, 0, 0])
        + both16(1)
        + bytes([len(identifier)])
        + identifier
        + pad
    )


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
        ident = b"\x00" if idx == 1 else (d.joliet_name if use_joliet else d.iso_name.encode("ascii"))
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

    def assign_dir_sizes(use_joliet: bool) -> None:
        for d in dirs:
            d.size = len(encode_directory_sectors(d, dt, use_joliet))

    assign_dir_sizes(False)
    pt_iso_secs = sectors_for(len(build_path_table(dirs, True, False)))
    assign_dir_sizes(True)
    pt_jol_secs = sectors_for(len(build_path_table(dirs, True, True)))

    lba = 19
    iso_pt_l_lba = lba; lba += pt_iso_secs
    iso_pt_m_lba = lba; lba += pt_iso_secs
    jol_pt_l_lba = lba; lba += pt_jol_secs
    jol_pt_m_lba = lba; lba += pt_jol_secs

    iso_dir_lbas = []
    for d in dirs:
        d.size = len(encode_directory_sectors(d, dt, False))
        iso_dir_lbas.append((lba, d.size))
        lba += sectors_for(d.size)

    jol_dir_lbas = []
    for d in dirs:
        d.size = len(encode_directory_sectors(d, dt, True))
        jol_dir_lbas.append((lba, d.size))
        lba += sectors_for(d.size)

    for f in files:
        f.lba = lba
        f.size = len(f.data)
        lba += sectors_for(f.size) if f.size > 0 else 0

    total_sectors = lba

    for i, d in enumerate(dirs):
        d.lba, d.size = iso_dir_lbas[i]
    pt_iso_l = build_path_table(dirs, True, False)
    pt_iso_m = build_path_table(dirs, False, False)
    iso_root_rec = make_dir_record(dirs[0].lba, dirs[0].size, True, b"\x00", dt)
    iso_dir_blocks = [encode_directory_sectors(d, dt, False) for d in dirs]

    pvd = bytearray(SECTOR_SIZE)
    pvd[0] = 0x01; pvd[1:6] = b"CD001"; pvd[6] = 0x01
    pvd[8:40] = pad_ascii("HAR OS", 32)
    pvd[40:72] = pad_ascii(volume_id, 32)
    pvd[80:88] = both32(total_sectors)
    pvd[120:124] = both16(1); pvd[124:128] = both16(1); pvd[128:132] = both16(SECTOR_SIZE)
    pvd[132:140] = both32(len(pt_iso_l))
    pvd[140:144] = struct.pack("<I", iso_pt_l_lba); pvd[148:152] = struct.pack(">I", iso_pt_m_lba)
    pvd[156:190] = iso_root_rec
    pvd[190:318] = pad_ascii("HAR OS", 128); pvd[318:446] = pad_ascii("HAR PROJECT", 128)
    pvd[446:574] = pad_ascii("HAR_MAKE_ISO_PY", 128); pvd[574:702] = pad_ascii("HAR MAKE_ISO.PY", 128)
    pvd[813:830] = iso_datetime_17(dt); pvd[830:847] = iso_datetime_17(dt)
    pvd[847:864] = b"0000000000000000\x00"; pvd[864:881] = iso_datetime_17(dt); pvd[881] = 0x01

    for i, d in enumerate(dirs):
        d.lba, d.size = jol_dir_lbas[i]
    pt_jol_l = build_path_table(dirs, True, True)
    pt_jol_m = build_path_table(dirs, False, True)
    jol_root_rec = make_dir_record(dirs[0].lba, dirs[0].size, True, b"\x00", dt)
    jol_dir_blocks = [encode_directory_sectors(d, dt, True) for d in dirs]

    svd = bytearray(SECTOR_SIZE)
    svd[0] = 0x02; svd[1:6] = b"CD001"; svd[6] = 0x01
    svd[8:40] = pad_ucs2("HAR OS", 32)
    svd[40:72] = pad_ucs2(volume_id, 32)
    svd[80:88] = both32(total_sectors); svd[88:91] = b"%/@"
    svd[120:124] = both16(1); svd[124:128] = both16(1); svd[128:132] = both16(SECTOR_SIZE)
    svd[132:140] = both32(len(pt_jol_l))
    svd[140:144] = struct.pack("<I", jol_pt_l_lba); svd[148:152] = struct.pack(">I", jol_pt_m_lba)
    svd[156:190] = jol_root_rec
    svd[190:318] = pad_ucs2("HAR OS", 128); svd[318:446] = pad_ucs2("HAR PROJECT", 128)
    svd[446:574] = pad_ucs2("HAR_MAKE_ISO_PY", 128); svd[574:702] = pad_ucs2("HAR MAKE_ISO.PY", 128)
    svd[813:830] = iso_datetime_17(dt); svd[830:847] = iso_datetime_17(dt)
    svd[847:864] = b"0000000000000000\x00"; svd[864:881] = iso_datetime_17(dt); svd[881] = 0x01

    vdt = bytearray(SECTOR_SIZE)
    vdt[0] = 0xFF; vdt[1:6] = b"CD001"; vdt[6] = 0x01

    image = bytearray(SECTOR_SIZE * 16)
    image.extend(pvd); image.extend(svd); image.extend(vdt)
    image.extend(pad_to_sector(pt_iso_l)); image.extend(pad_to_sector(pt_iso_m))
    image.extend(pad_to_sector(pt_jol_l)); image.extend(pad_to_sector(pt_jol_m))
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


def build_variant(edition: dict, arch: dict, out_dir: Path, bin_dir: Path | None) -> dict:
    ed_id = edition["id"]
    arch_id = arch["id"]
    prefix = edition["prefix"]
    board = f"{ed_id}-{arch_id}"
    target_mb = arch["lite_mb"] if ed_id == "har-lite" else arch["target_mb"]
    iso_name = f"{prefix}-{arch_id}.iso"
    manifest_name = f"{prefix}-{arch_id}-manifest.txt"
    dt = datetime.datetime(2026, 12, 23, 12, 0, 0)

    root = Node(name="", is_dir=True)
    add_dir_from_disk(root, Path("src/os"), "os")

    builtin_apps = "" if ed_id == "har-lite" else "gdevelop-4 blender-2.33"
    # Board overlay profile inside ISO
    board_conf = "\n".join([
        f'BOARD_NAME="{board}"',
        f'EDITION="{edition["name"]}"',
        f'DEBIAN_ARCH="{arch_id}"',
        f'ARCH_LABEL="{arch["label"]}"',
        f'MIN_RAM_MB="{edition["min_ram_mb"]}"',
        f'OS_RESIDENT_MB="{edition["os_resident_mb"]}"',
        f'ZRAM_RATIO_PERCENT="{edition["zram_percent"]}"',
        f'KSM_DEFAULT="{edition["ksm_default"]}"',
        f'TARGET_ISO_MB="{edition["ceiling_mb"]}"',
        f'TARGET_EST_MB="{target_mb}"',
        'HAR_AUTO_UPDATE="enabled"',
        'HAR_AUTO_UPDATE_GRACE_SECONDS="86400"',
        f'BUILTIN_APPS="{builtin_apps}"',
        "",
    ])
    root.children.append(Node(name="BOARD.CONF", is_dir=False, data=board_conf.encode("utf-8")))

    # Include compiled x86_64 C daemons for amd64 builds
    if arch_id == "amd64" and bin_dir and bin_dir.is_dir():
        bin_node = Node(name="bin", is_dir=True)
        for b in sorted(bin_dir.iterdir()):
            if b.is_file():
                bin_node.children.append(Node(name=b.name, is_dir=False, data=b.read_bytes()))
        root.children.append(bin_node)

    install_md = f"""# {edition["name"]} 1.0 ({arch["label"]})

Edition: {edition["name"]} ({edition["summary"]})
Architecture: {arch_id} ({arch["bits"]}-bit {arch["family"]})
Target Devices: {arch["devices"]}
Minimum RAM: {edition["min_ram_mb"]} MB (Recommended: {edition["rec_ram_mb"]} MB)
Base Resident RAM: ~{edition["os_resident_mb"]} MB
Target Bootable SquashFS ISO: {target_mb} MB (ceiling: {edition["ceiling_mb"]} MB)

Build Bootable Rootfs (on a Debian/Ubuntu host):
  ./os/src/scripts/build_image.sh --board={board} --target-mb={int(edition["ceiling_mb"])}

Note: This downloadable ISO 9660 file is a real, mountable ECMA-119/Joliet
image containing the full ChromiumOS-layout os/ source tree (including the
non-boot OS/apps logo at os/src/platform2/har_shell/assets/har_logo.png),
BOARD.CONF, INSTALL.md, and SHA256SUMS (plus compiled x86_64 C daemons on amd64).
"""
    root.children.append(Node(name="INSTALL.md", is_dir=False, data=install_md.encode("utf-8")))

    sums = []
    def collect_sums(n: Node, pfx: str) -> None:
        for ch in n.children:
            p = f"{pfx}{ch.name}"
            if ch.is_dir:
                collect_sums(ch, p + "/")
            else:
                sums.append(f"{hashlib.sha256(ch.data).hexdigest()}  {p}")
    collect_sums(root, "")
    root.children.append(Node(name="SHA256SUMS", is_dir=False, data=("\n".join(sums) + "\n").encode("utf-8")))

    vol_id = f"{ed_id.upper().replace('-', '_')}_{arch_id.upper()}"[:32]
    iso_bytes = build_iso_bytes(root, vol_id, dt)
    iso_path = out_dir / iso_name
    iso_path.write_bytes(iso_bytes)
    iso_sha = hashlib.sha256(iso_bytes).hexdigest()
    iso_size = len(iso_bytes)

    manifest_text = "\n".join([
        f"{edition['name']} 1.0 Release Manifest",
        f"Edition: {ed_id}",
        f"Architecture: {arch_id} ({arch['label']})",
        f"Support Tier: {arch['tier']}",
        f"Board: {board}",
        f"Minimum RAM: {edition['min_ram_mb']} MB (Recommended: {edition['rec_ram_mb']} MB)",
        f"Base Resident RAM: ~{edition['os_resident_mb']} MB (zram: {edition['zram_percent']}%, KSM: {edition['ksm_default']})",
        "Auto-Update Policy: Enabled (automatically installs 1 day / 86,400 s after outdated version detected)",
        f"Built-in Creative Apps: {'None (excluded from Har Lite)' if ed_id == 'har-lite' else 'GDevelop 4 (15.4 MB) + Blender 2.33 (4.2 MB)'}",
        "Format: Real ISO 9660 (ECMA-119) + Joliet UCS-2 filesystem image",
        f"ISO Filename: {iso_name}",
        f"ISO Exact Size: {iso_size} bytes ({iso_size / 1024:.1f} KiB)",
        f"ISO SHA-256: {iso_sha}",
        f"Target Bootable Debian SquashFS: {target_mb} MB / {edition['ceiling_mb']} MB ceiling",
        "Base: Debian Bookworm + Linux 6.12 LTS",
        f"Target Hardware: {arch['devices']}",
        f"Build Command: ./os/src/scripts/build_image.sh --board={board} --target-mb={int(edition['ceiling_mb'])}",
        "",
    ])
    manifest_path = out_dir / manifest_name
    manifest_path.write_text(manifest_text, encoding="utf-8")

    return {
        "edition": ed_id,
        "arch": arch_id,
        "board": board,
        "isoName": iso_name,
        "isoUrl": f"/downloads/{iso_name}",
        "isoBytes": iso_size,
        "isoKib": round(iso_size / 1024, 1),
        "manifestName": manifest_name,
        "manifestUrl": f"/downloads/{manifest_name}",
        "sha": iso_sha,
        "targetMb": target_mb,
        "minRamMb": edition["min_ram_mb"],
        "osResidentMb": edition["os_resident_mb"],
        "cmd": f"./os/src/scripts/build_image.sh --board={board} --target-mb={int(edition['ceiling_mb'])}",
    }


def main() -> None:
    out_dir = Path("public/downloads")
    out_dir.mkdir(parents=True, exist_ok=True)
    # Clean old artifacts so stale files never linger
    for old in out_dir.glob("*"):
        if old.is_file():
            old.unlink()

    bin_dir = Path("/tmp/har_bin")
    catalog = {}
    for edition in EDITION_SPECS:
        catalog[edition["id"]] = {}
        for arch in ARCH_SPECS:
            entry = build_variant(edition, arch, out_dir, bin_dir if arch["id"] == "amd64" else None)
            catalog[edition["id"]][arch["id"]] = entry
            print(f"[make_iso] {entry['isoName']:30s} {entry['isoBytes']:>7} B  sha256={entry['sha'][:16]}...")

    Path("/tmp/har_catalog.json").write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    print(f"[make_iso] wrote {len(EDITION_SPECS) * len(ARCH_SPECS)} ISOs + manifests and /tmp/har_catalog.json")


if __name__ == "__main__":
    main()
