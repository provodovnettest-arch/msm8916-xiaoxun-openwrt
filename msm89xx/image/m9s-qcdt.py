#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build a legacy Qualcomm QCDT v3 table from the six factory M9S DTBs."""
import argparse
import os
import struct
import tempfile
from pathlib import Path

PAGE_SIZE = 2048
# Factory QCDT places its first FDT at +0x1000, even with six MSM8916 records.
QCDT_DATA_ALIGNMENT = 4096
QCDT_HEADER = struct.Struct("<4sII")
QCDT_RECORD = struct.Struct("<10I")
QCDT_MAGIC = b"QCDT"
QCDT_VERSION = 3

# Exact MSM8916 platform-0xce records, in the same order as factory-ce-0..5.dtb.
# platform, variant, subtype, soc_rev, pmic0..pmic3.
MSM8916_MATCHES = (
    (0xCE, 0x01, 0x000, 0, 0, 0, 0, 0),
    (0xCE, 0x01, 0x001, 0, 0, 0, 0, 0),
    (0xCE, 0x08, 0x000, 0, 0, 0, 0, 0),
    (0xCE, 0x08, 0x100, 0, 0, 0, 0, 0),
    (0xCE, 0x0F, 0x000, 0, 0, 0, 0, 0),
    (0xCE, 0x10, 0x000, 0, 0, 0, 0, 0),
)


def align(value, boundary):
    return (value + boundary - 1) // boundary * boundary


def read_fdt(path):
    data = Path(path).read_bytes()
    if len(data) < 40 or data[:4] != b"\xd0\x0d\xfe\xed":
        raise ValueError(f"{path}: input is not a valid flattened device tree")
    total_size = struct.unpack_from(">I", data, 4)[0]
    if total_size < 40 or total_size > len(data):
        raise ValueError(f"{path}: invalid FDT totalsize")
    return data[:total_size]


def build_qcdt(dtb_dir, m9s_dtb=None):
    payload = bytearray()
    records = []
    table_start = align(
        QCDT_HEADER.size + len(MSM8916_MATCHES) * QCDT_RECORD.size,
        QCDT_DATA_ALIGNMENT,
    )
    offset = table_start

    for index, match in enumerate(MSM8916_MATCHES):
        path = Path(m9s_dtb) if m9s_dtb else Path(dtb_dir) / f"factory-ce-{index}.dtb"
        dtb = read_fdt(path)
        padded_size = align(len(dtb), PAGE_SIZE)
        payload.extend(dtb)
        payload.extend(bytes(padded_size - len(dtb)))
        records.append((*match, offset, padded_size))
        print(f"DTB {path.name}: {len(dtb)} bytes, QCDT offset 0x{offset:x}")
        offset += padded_size

    table = bytearray(QCDT_HEADER.pack(QCDT_MAGIC, QCDT_VERSION, len(records)))
    for record in records:
        table.extend(QCDT_RECORD.pack(*record))
    table.extend(bytes(table_start - len(table)))
    table.extend(payload)
    return bytes(table)


def append_qcdt(boot_path, dtb_dir, m9s_dtb=None):
    qcdt = build_qcdt(dtb_dir, m9s_dtb)
    with open(boot_path, "rb") as f:
        boot = bytearray(f.read())

    if len(boot) < PAGE_SIZE or boot[:8] != b"ANDROID!":
        raise ValueError("input is not a legacy Android boot image")
    kernel_size, = struct.unpack_from("<I", boot, 8)
    kernel_addr, = struct.unpack_from("<I", boot, 12)
    ramdisk_size, = struct.unpack_from("<I", boot, 16)
    second_size, = struct.unpack_from("<I", boot, 24)
    page_size, = struct.unpack_from("<I", boot, 36)
    old_dt_size, = struct.unpack_from("<I", boot, 40)

    if kernel_addr != 0x80008000:
        raise ValueError(f"unexpected kernel load address: 0x{kernel_addr:x}")
    if page_size != PAGE_SIZE:
        raise ValueError(f"unexpected boot page size: {page_size}")
    if old_dt_size:
        raise ValueError(f"boot image already has a DT table ({old_dt_size} bytes)")

    dt_offset = (PAGE_SIZE + align(kernel_size, page_size) +
                 align(ramdisk_size, page_size) +
                 align(second_size, page_size))
    if len(boot) != dt_offset:
        raise ValueError(
            f"unexpected boot image layout: file ends at {len(boot)}, "
            f"expected DT offset {dt_offset}"
        )
    if len(qcdt) > 0xFFFFFFFF:
        raise ValueError("QCDT is too large for legacy boot header")

    boot.extend(qcdt)
    struct.pack_into("<I", boot, 40, len(qcdt))

    directory = os.path.dirname(os.path.abspath(boot_path))
    fd, temp_path = tempfile.mkstemp(prefix=".m9s-boot-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(boot)
        os.replace(temp_path, boot_path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    print(
        f"QCDT v{QCDT_VERSION}: {len(MSM8916_MATCHES)} factory DTBs, "
        f"{len(qcdt)} bytes; appended at 0x{dt_offset:x}"
    )



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", required=True)
    parser.add_argument("--dtb-dir", required=True,
                        help="directory containing factory-ce-0.dtb through factory-ce-5.dtb")
    parser.add_argument("--m9s-dtb", help="compiled mainline M9S DTB for all six QCDT match records")
    args = parser.parse_args()
    append_qcdt(args.boot, args.dtb_dir, args.m9s_dtb)


if __name__ == "__main__":
    main()
