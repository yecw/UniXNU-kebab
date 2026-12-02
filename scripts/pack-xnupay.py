#!/usr/bin/env python3
"""Pack a kernel + ramdisk into the XNUPAY01 payload container and splice it into a boot image.

Format reference: GFander/kebab-UEFI, src/Silicon/Silicium/SiliciumPkg/Library/BootManagerLib/
BootManager.c:1459-1503 (public source): 512-byte header, magic "XNUPAY01", kernel and ramdisk
offsets relative to the payload base, CRC32 of both blobs and of the header with its CRC field zero.
Payload base in boot_b is 0x800000 (XNU_PAYLOAD_BASE); the loader reads it from the raw partition.
"""
import argparse
import struct
import zlib
from pathlib import Path

MAGIC = b'XNUPAY01'
HEADER = 512
PAYLOAD_BASE = 0x800000
PAYLOAD_MAX = 0x05600000
IMAGE = 0x6000000


def align(value, step):
    return (value + step - 1) // step * step


def crc(data):
    return zlib.crc32(data) & 0xFFFFFFFF


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--kernel', required=True, type=Path)
    p.add_argument('--ramdisk', required=True, type=Path)
    p.add_argument('--base-image', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    a = p.parse_args()
    kernel = a.kernel.read_bytes()
    ramdisk = a.ramdisk.read_bytes()
    kernel_off = HEADER
    ramdisk_off = align(kernel_off + len(kernel), 0x1000)
    if ramdisk_off + len(ramdisk) > PAYLOAD_MAX:
        raise SystemExit(f'payload {ramdisk_off + len(ramdisk):#x} exceeds XNU_PAYLOAD_MAX {PAYLOAD_MAX:#x}')
    header = bytearray(HEADER)
    struct.pack_into('<8sII', header, 0, MAGIC, 1, HEADER)
    struct.pack_into('<Q', header, 16, 1)                     # Generation
    struct.pack_into('<QQ', header, 24, kernel_off, len(kernel))
    struct.pack_into('<QQ', header, 40, ramdisk_off, len(ramdisk))
    struct.pack_into('<I', header, 56, crc(kernel))           # KernelCrc32
    struct.pack_into('<I', header, 60, crc(ramdisk))          # RamdiskCrc32
    struct.pack_into('<I', header, 64, 0)                     # HeaderCrc32 placeholder
    struct.pack_into('<I', header, 64, crc(bytes(header)))
    payload = bytes(header) + kernel + b'\0' * (ramdisk_off - kernel_off - len(kernel)) + ramdisk
    base = bytearray(a.base_image.read_bytes()[:IMAGE])
    base[PAYLOAD_BASE:PAYLOAD_BASE + len(payload)] = payload
    if len(base) != IMAGE:
        base += b'\0' * (IMAGE - len(base))
    a.out.write_bytes(bytes(base))
    print(f'kernel {len(kernel)} @{kernel_off:#x} crc {crc(kernel):#010x}')
    print(f'ramdisk {len(ramdisk)} @{ramdisk_off:#x} crc {crc(ramdisk):#010x}')
    print(f'payload {len(payload)} bytes @{PAYLOAD_BASE:#x}; image {a.out} ({len(base)} bytes)')


if __name__ == '__main__':
    main()
