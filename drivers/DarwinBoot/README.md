# DarwinBoot

This device copy targets the Darwin 22 ARM64 boot argument layout for XNU 8796.
It uses [UniXNU/DarwinBoot at 28bf7ae](https://github.com/UniXNU/DarwinBoot/tree/28bf7aead2e1aa5db8433c58db5d3c9bad8bc71d)
with the [nuwa parameter changes](https://github.com/wh1stl3/UniXNU-nuwa/blob/d5ab2c6c6ca05d0b508ac764910018b31357ee4d/scripts/check-darwin22-loader.py#L45-L57).
The command line accepts up to 607 ASCII bytes plus the terminator.
See [the device build record](../../docs/16K-P31-20261227.md) for the host tests.
The features below describe upstream capabilities.

UEFI XNU loader with packed RAM disk, trustcache, and multi-bank memory window handoff.

- Boots `arm64` and `arm64e` `MH_EXECUTE` XNU kernels in both 16 KiB and 4 KiB CPU page modes with 16 KiB-aligned ADT, ramdisk, trustcache, and boot-args layout.
- Supports dynamic high-bank memory windows up to 16 GiB, `/chosen/darwinboot-memory-floor`, relocated HOB recovery, and outside-window memory adoption.

Build and interface details: [documentation](https://unixnu.com/drivers/darwin-boot). Component sources and dependencies: [catalog](https://unixnu.com/reference/components).
