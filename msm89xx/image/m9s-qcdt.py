#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build a legacy Qualcomm QCDT v3 table and attach it to an Android boot image.

The M9S factory boot image contains these MSM8916 (platform 0xce) match
records. Each record is retained, but points to the M9S DTB so that the
bootloader can select the entry matching its board/subtype identifiers.
"""
import argparse
import os
import struct
import tempfile

PAGE_SIZE = 2048
QCDT_HEADER = struct.Struct("<4sII")
QCDT_RECORD = struct.Struct("<10I")
QCDT_MAGIC = b"QCDT"
QCDT_VERSION = 3

# Exact MSM8916 platform-0xce records found in the factory QCDT:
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


def build_qcdt(dtb):
    if len(dtb) < 40 or dtb[:4] != b"\xd0\x0d\xfe\xed":
        raise ValueError("input is not a valid flattened device tree")
    total_size = struct.unpack_from(">I", dtb, 4)[0]
    if total_size < 40 or total_size > len(dtb):
        raise ValueError("invalid FDT totalsize")
    dtb = dtb[:total_size]

    table_start = align(QCDT_HEADER.size + len(MSM8916_MATCHES) *
                        QCDT_RECORD.size, PAGE_SIZE)
    payload = bytearray()
    records = []
    offset = table_start
    padded_dtb_size = align(len(dtb), PAGE_SIZE)
    padded_dtb = dtb + bytes(padded_dtb_size - len(dtb))

    for match in MSM8916_MATCHES:
        records.append((*match, offset, padded_dtb_size))
        payload.extend(padded_dtb)
        offset += padded_dtb_size

    table = bytearray(QCDT_HEADER.pack(QCDT_MAGIC, QCDT_VERSION,
                                       len(records)))
    for record in records:
        table.extend(QCDT_RECORD.pack(*record))
    table.extend(bytes(table_start - len(table)))
    table.extend(payload)
    return bytes(table)


def append_qcdt(boot_path, dtb_path):
    with open(dtb_path, "rb") as f:
        dtb = f.read()
    qcdt = build_qcdt(dtb)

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
        f"QCDT v{QCDT_VERSION}: {len(MSM8916_MATCHES)} MSM8916 match records, "
        f"{len(qcdt)} bytes; appended at 0x{dt_offset:x}"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", required=True)
    parser.add_argument("--dtb", required=True)
    args = parser.parse_args()
    append_qcdt(args.boot, args.dtb)


if __name__ == "__main__":
    main()
