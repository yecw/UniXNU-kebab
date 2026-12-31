#!/usr/bin/env python3
"""Replay the kebab series onto a pristine xnu-8796.141.3 tree and check IOSurface follow-up patches."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

SERIES_NEW = (
    "0625-kebab-orig-iosurface-unpublish-builtin-surface-root.patch",
    "0626-kebab-orig-iosurface-reject-builtin-surface-capture.patch",
    "0627-kebab-orig-iosurface-selftest-original-roots.patch",
)


def apply_series(repo: pathlib.Path, tree: pathlib.Path) -> int:
    applied = 0
    for raw in (repo / "patches/xnu/series").read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not line.startswith("device:"):
            raise SystemExit(f"unexpected series line: {line}")
        patch = repo / line[len("device:") :]
        subprocess.run(
            ["git", "apply", "--whitespace=nowarn", str(patch)],
            cwd=tree,
            check=True,
        )
        applied += 1
    return applied


def read(tree: pathlib.Path, rel: str) -> str:
    return (tree / rel).read_text()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[3])
    parser.add_argument("--xnu", type=pathlib.Path, required=True, help="pristine xnu git checkout containing 1b191cb")
    args = parser.parse_args()
    repo = args.repo.resolve()
    xnu = args.xnu.resolve()

    series = (repo / "patches/xnu/series").read_text()
    for name in SERIES_NEW:
        if f"device:patches/xnu-8796-kebab/{name}" not in series:
            raise SystemExit(f"{name} is not listed in patches/xnu/series")

    subprocess.run(["git", "-C", str(xnu), "rev-parse", "--verify", "1b191cb^{commit}"], check=True)

    with tempfile.TemporaryDirectory(prefix="orig-iosurface-replay-") as tmp:
        tree = pathlib.Path(tmp) / "xnu"
        subprocess.run(["git", "clone", "-q", "--shared", str(xnu), str(tree)], check=True)
        subprocess.run(["git", "-C", str(tree), "checkout", "-q", "1b191cb"], check=True)
        applied = apply_series(repo, tree)

        tables = read(tree, "iokit/KernelConfigTables.cpp")
        kebab = tables.split("#if defined(ARM64_BOARD_CONFIG_NEGRONI)")[0]
        assert "KebabSurfaceRoot" not in kebab, "KEBAB catalogue still matches KebabSurfaceRoot"
        assert "IOCoreSurfaceRoot" not in kebab, "KEBAB catalogue still matches IOCoreSurfaceRoot"

        surface = read(tree, "iokit/Kernel/arm/KebabSurface.cpp")
        assert 'setName("IOCoreSurfaceRoot")' not in surface
        assert "registerService();" not in surface.split("KebabSurfaceRoot::start", 1)[1].split("class KebabSurfaceRootUserClient", 1)[0]
        assert "built-in KebabSurfaceRoot unpublished" in surface

        framebuffer = read(tree, "iokit/Kernel/arm/KebabFramebuffer.cpp")
        capture = framebuffer.split("kebab_capture_open", 1)[1].split("kebab_capture_close", 1)[0]
        assert "kebab_surface_copy" not in capture
        # 0633 exposes the GOP only. Original IOSurface ID capture stays unsupported.
        source3, source2 = capture.split("if(source==3)", 1)[1].split("if(source==2)", 1)
        assert "source 3 rejected" in source3 and "return 95;" in source3
        assert "native_legacy_gop_capture_copy(data," in source2
        assert "native_legacy_gop_capture_copy(check," in source2
        assert "image->source=2;" in source2 and "image->stable=1;" in source2

        files = read(tree, "iokit/conf/files.arm64")
        assert "KebabSoftwareScaler.cpp" not in files
        assert "KebabSurface.cpp" not in files
        assert "KebabFramebuffer.cpp" in files
        assert "kebab_surface_" not in framebuffer

        selftest = read(tree, "iokit/Kernel/arm/KebabDriverSelfTest.cpp")
        assert 'nameMatching("IOCoreSurfaceRoot")' in selftest
        assert "limits[0x16] == 1" not in selftest
        assert 'serviceMatching("KebabAppleCLCD")' not in selftest

        manifest = read(tree, "iokit/Kernel/arm/KebabDriverManifest.h")
        assert "KebabSurfaceRoot" not in manifest
        assert "KebabAppleCLCD" not in manifest

        gop = (repo / "package/KebabGopDisplay.cpp").read_text()
        assert 'withCString("IOCoreSurfaceRoot")' in gop
        display = (repo / "drivers/GopFramebuffer/NativeLegacyDisplay.cpp").read_text()
        assert 'metaCast("IOSurface")' in display

        print(f"orig-iosurface replay checks PASS patches={applied}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
