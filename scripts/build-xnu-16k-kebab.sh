#!/usr/bin/env bash
set -euo pipefail
# kebab (OnePlus 8T / SM8250): the 16 KiB XNU 8796 kernel of the ios16 port.
#
# The board patches add a KEBAB machine config to xnu-8796 with -D__ARM_16K_PG__
# and -DKEBAB, and move the link address to 0xfffffe0006004000 so its low 25
# bits match the 0x4000 offset of the physical load address (32 MiB L2 blocks).
# This script applies the ordered series, prepares the kernel fakeroot, and
# builds/links a native (not prelinked) kernel into build/xnu/kernel.macho.
trap 'echo "build-xnu-16k-kebab.sh: line $LINENO: $BASH_COMMAND failed" >&2' ERR
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
XNU_TAG=${UNIXNU_XNU_TAG:-xnu-8796.141.3}
XNU_COMMIT=${UNIXNU_XNU_COMMIT:-1b191cb58250d0705d8a51287127505aa4bc0789}
XNU_DARWIN=${UNIXNU_XNU_DARWIN:-22.6.0}
XNU_VERSION=${UNIXNU_XNU_VERSION:-8796.141.3}
XNU_ARCH=${UNIXNU_XNU_ARCH:-arm64}
IOS_VERSION=${UNIXNU_IOS_VERSION:-16.7}
case "${UNIXNU_XNU_TARGET:-ios}" in
  ios) TARGET_DEFINE=-DXNU_TARGET_OS_IOS ;;
  macosx) TARGET_DEFINE=-DXNU_TARGET_OS_OSX ;;
  *) echo 'UNIXNU_XNU_TARGET must be ios or macosx' >&2; exit 1 ;;
esac
BOOTSTRAP=${XNU_BOOTSTRAP:-0}
if [ "$BOOTSTRAP" != 0 ] && [ "$BOOTSTRAP" != 1 ]; then
  echo 'XNU_BOOTSTRAP must be 0 or 1' >&2
  exit 1
fi
OBJ=build/xnu/ios-obj/DEVELOPMENT_ARM64_KEBAB
KERNEL=$OBJ/mach.development.kebab.unstripped
# The UniXNU archive builders look up compile records under the baseline name.
mkdir -p build/xnu/ios-obj
ln -sfn DEVELOPMENT_ARM64_KEBAB build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837
# --- source and the ordered board series -----------------------------------
if [ ! -d refer/xnu/.git ]; then
  echo 'refer/xnu is missing; run "unixnu fetch" first' >&2
  exit 1
fi
if [ "$(git -C refer/xnu rev-parse HEAD)" != "$XNU_COMMIT" ]; then
  echo 'error: unexpected XNU reference revision' >&2
  exit 1
fi

# Format 2 has already run unixnu.patches.prepare. Only standalone builds
# need the local replay and its separate input record.
if [ -z "${UNIXNU_PATCH_LIST:-}" ]; then
# Use UniXNU's series resolver in the assembled tree. For a standalone build
# put the UniXNU scripts directory on PYTHONPATH (see docs/DEVELOPMENT.md).
# Source preparation follows unixnu/patches.py (0ae58170). As in upstream
# 73a793d2, the 8796 sources need no additional DriverKit header restoration.
python3 -B - <<'PYTHON'
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path('scripts').resolve()))
from unixnu.config import load_toml
from unixnu.patches import plan
from unixnu.util import git, log, run

tree = Path.cwd()
device = (tree / 'patches/xnu').resolve().parents[1]
ctx = SimpleNamespace(device=device, profile_roots={'device': device},
                      board=load_toml(device / 'board.toml'), tree=tree, work=tree / '.cache')
selected = plan(ctx, {})
source = (tree / 'refer/xnu').resolve()
revision = git(source, 'rev-parse', 'HEAD').strip()
signature = {'source': str(source), 'commit': revision,
             'patches': [{'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                         for path in selected]}
work = ctx.tree / '.cache/xnu-work'
stamp = ctx.work / 'xnu-inputs.json'
try:
    previous = json.loads(stamp.read_text())
except (FileNotFoundError, ValueError):
    previous = None
if previous != signature or not (work / '.git').is_dir():
    log(f'kernel: prepare XNU {revision[:12]}')
    stamp.unlink(missing_ok=True)
    work.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='xnu-previous-', dir=work.parent) as directory:
        previous = Path(directory) / 'source'
        if work.exists() or work.is_symlink():
            work.rename(previous)
        try:
            run(['git', 'clone', '--quiet', '--shared', '--no-checkout', source, work])
            git(work, 'checkout', '--quiet', '--detach', revision)
            for path in selected:
                log(f'kernel: patch {path.name}')
                git(work, 'apply', str(path))
            # Unchanged source and restored headers retain their timestamps,
            # so make can reuse the matching compiled objects.
            for directory, folders, files in os.walk(work):
                folders[:] = [name for name in folders if name != '.git']
                for name in files:
                    current = Path(directory) / name
                    old = previous / current.relative_to(work)
                    if current.is_symlink() or old.is_symlink() or not old.is_file():
                        continue
                    stat = old.stat()
                    if current.stat().st_size == stat.st_size and current.read_bytes() == old.read_bytes():
                        os.utime(current, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        except Exception:
            if work.exists():
                shutil.rmtree(work)
            if previous.exists() or previous.is_symlink():
                previous.rename(work)
            raise
    stamp.write_text(json.dumps(signature, indent=2) + '\n')
patch_list = ctx.work / 'xnu-patches.list'
patch_list.write_text(''.join(str(path) + '\n' for path in selected))
PYTHON
  PATCH_ID=$(shasum -a 256 .cache/xnu-inputs.json | cut -d' ' -f1)
else
  PATCH_ID=$(shasum -a 256 "$(dirname "$UNIXNU_PATCH_LIST")/xnu-inputs.json" | cut -d' ' -f1)
fi


# --- fakeroot: libplatform, libdispatch headers, Apple kernel headers ------
export KERNEL_SDKROOT=$ROOT/.cache/fakeroot
export XNU_AVAILABILITY_PL=$KERNEL_SDKROOT/usr/local/libexec/availability.pl
export ZERO_AR_DATE=1
mkdir -p "$KERNEL_SDKROOT/usr/local/include/kernel" "$ROOT/build/xnu/obj/EXPORT_HDRS/libsa"
copy_tree () { mkdir -p "$2"; cp -R "$1/." "$2/"; }
copy_tree refer/libplatform/include "$KERNEL_SDKROOT/usr/local/include"
copy_tree refer/libplatform/private "$KERNEL_SDKROOT/usr/local/include"
copy_tree refer/libplatform/private/platform "$KERNEL_SDKROOT/System/Library/Frameworks/Kernel.framework/Versions/A/PrivateHeaders/platform"
if [ ! -x "$XNU_AVAILABILITY_PL" ]; then
  make -C refer/AvailabilityVersions install -j"${JOBS:-10}" \
    OBJROOT="$ROOT/build/availability" SYMROOT="$ROOT/build/availability" \
    DSTROOT="$KERNEL_SDKROOT" CMAKE="$(command -v cmake)" NINJA="$(command -v ninja)"
fi
python3 - <<'PY'
from pathlib import Path
import subprocess
output = Path('.cache/fakeroot/usr/local/include/os')
output.mkdir(parents=True, exist_ok=True)
for header in Path('refer/libdispatch/os').glob('*.h'):
    result = subprocess.run(['unifdef', '-DKERNEL=1', '-DOS_FIREHOSE_SPI=1',
                             '-DOS_VOUCHER_ACTIVITY_SPI_TYPES=1',
                             '-UOS_VOUCHER_ACTIVITY_SPI', str(header)], capture_output=True)
    if result.returncode not in (0, 1):
        raise SystemExit(result.stderr.decode())
    target = output / header.name
    if not target.exists() or target.read_bytes() != result.stdout:
        target.write_bytes(result.stdout)
PY
SEAL="$KERNEL_SDKROOT/.xnu-$XNU_VERSION-kebab-$PATCH_ID-headers"
if [ ! -f "$SEAL" ]; then
  make -C .cache/xnu-work installhdrs SDKROOT=macosx ARCH_CONFIGS=ARM64 \
    MACHINE_CONFIGS=KEBAB KERNEL_CONFIGS=DEVELOPMENT \
    RC_DARWIN_KERNEL_VERSION="$XNU_DARWIN" RC_ProjectSourceVersion="$XNU_VERSION" \
    MAKEJOBS=-j"${JOBS:-10}" OBJROOT="$ROOT/build/xnu/obj" \
    SYMROOT="$ROOT/build/xnu/sym" DSTROOT="$KERNEL_SDKROOT"
  # The kernel build reads the exported headers from its own OBJROOT; refresh that copy too.
  make -C .cache/xnu-work installhdrs SDKROOT=macosx ARCH_CONFIGS=ARM64 \
    MACHINE_CONFIGS=KEBAB KERNEL_CONFIGS=DEVELOPMENT \
    RC_DARWIN_KERNEL_VERSION="$XNU_DARWIN" RC_ProjectSourceVersion="$XNU_VERSION" \
    MAKEJOBS=-j"${JOBS:-10}" OBJROOT="$ROOT/build/xnu/ios-obj" \
    SYMROOT="$ROOT/build/xnu/ios-sym" DSTROOT="$KERNEL_SDKROOT"
  touch "$SEAL"
fi
if [ ! -f "$KERNEL_SDKROOT/usr/local/lib/kernel/libfirehose_kernel.a" ]; then
  UNIXNU_IOS_VERSION="$IOS_VERSION" UNIXNU_XNU_ARCH="$XNU_ARCH" \
    bash scripts/build-firehose.sh
fi

# --- link inputs ------------------------------------------------------------
EXTRA_MAKE_ARGS=()
EXTRA_CFLAGS=${XNU_EXTRA_CFLAGS:--Wno-reserved-identifier -Wno-pre-c11-compat \
  -Wno-missing-designated-field-initializers -Wno-suggest-override \
  -Wno-unknown-warning-option -Wno-unnecessary-virtual-specifier \
  -Wno-suggest-destructor-override -Wno-ms-bitfield-padding}
# iphoneos SDK headers carry availability macros; xnu's own headers come first.
EXTRA_CFLAGS="$EXTRA_CFLAGS -Wno-nullability-completeness -Wno-deprecated-declarations"
# LSE atomics (casa) are ARMv8.1 too; the commpage and machine-routine assembly
# use them and clang needs the architecture level to accept the mnemonics.
for object in commpage_asm.o machine_routines_asm.o; do
  EXTRA_MAKE_ARGS+=("${object}_SFLAGS_ADD=-march=armv8.1-a")
done
# Privileged Access Never is an ARMv8.1 feature; clang rejects the "pan" register
# name unless the objects that use __builtin_arm_{r,w}sr("pan") build with it.
if [ "${XNU_NATIVE_PAN:-0}" = 1 ]; then
  EXTRA_CFLAGS="$EXTRA_CFLAGS -DXNU_NATIVE_PAN=1"
  for object in arm_init.o pmap.o copyio.o pcb.o platform_tests.o; do
    EXTRA_MAKE_ARGS+=("${object}_CFLAGS_ADD=-march=armv8.1-a")
  done
fi
if [ "${XNU_SOURCE_CORECRYPTO14:-0}" = 1 ]; then
  EXTRA_CFLAGS="$EXTRA_CFLAGS -DXNU_SOURCE_CORECRYPTO14=1"
fi
if [ "$BOOTSTRAP" = 0 ]; then
  KERNEL_EXTRA_ARCHIVES="-L$KERNEL_SDKROOT/usr/local/lib/kernel -lfirehose_kernel"
  KERNEL_ARCHIVE_DEPENDENCIES=""
  ARCHIVES=""
  if [ "${XNU_SOURCE_CORECRYPTO14:-0}" = 1 ]; then
    CRYPTO_ARCHIVE=$ROOT/build/corecrypto-2023/libcorecrypto_kernel_noasm-namespaced.a
    test -f "$CRYPTO_ARCHIVE"
    ARCHIVES="$ARCHIVES $CRYPTO_ARCHIVE"
  fi
  if [ "${XNU_ARM_DT_PLATFORM:-0}" = 1 ]; then
    ARM_DT_ARCHIVE=$ROOT/build/armdt-platform/libArmDTPlatform.a
    test -f "$ARM_DT_ARCHIVE"
    ARCHIVES="$ARCHIVES -Wl,-force_load,$ARM_DT_ARCHIVE"
  fi
  if [ "${XNU_ARMCPU:-0}" = 1 ]; then
    ARMCPU_ARCHIVE=$ROOT/build/armcpu/libArmCpu.a
    test -f "$ARMCPU_ARCHIVE"
    ARCHIVES="$ARCHIVES -Wl,-force_load,$ARMCPU_ARCHIVE"
  fi
  # 0073-kebab-builtin-pthread vendors libpthread under bsd/pthread/kebab_libpthread;
  # linking the external Darwin 23 archive as well would duplicate _pthread_init.
  # A650 GPU probe (pipa/Adreno650) from scripts/build-gpu-pipa-16k.py.
  GPU_ARCHIVE=$ROOT/build/adreno740/libAdreno740.a
  if [ "${XNU_PIPA_GPU:-1}" != 0 ] && [ -f "$GPU_ARCHIVE" ]; then
    ARCHIVES="$ARCHIVES -Wl,-force_load,$GPU_ARCHIVE"
    KERNEL_ARCHIVE_DEPENDENCIES="$KERNEL_ARCHIVE_DEPENDENCIES $GPU_ARCHIVE"
  fi
  # Original display stack: GopFramebuffer NativeLegacyDisplay bound to the
  # prelinked 20H392 IOMobileFramebufferLegacy (build-gop-legacy-display-16k.py).
  GOP_ARCHIVE=$ROOT/build/gop-legacy-display/libKebabLegacyDisplay.a
  if [ "${XNU_KEBAB_GOP_DISPLAY:-1}" != 0 ] && [ -f "$GOP_ARCHIVE" ]; then
    ARCHIVES="$ARCHIVES -Wl,-force_load,$GOP_ARCHIVE"
    KERNEL_ARCHIVE_DEPENDENCIES="$KERNEL_ARCHIVE_DEPENDENCIES $GOP_ARCHIVE"
  fi
  # Board-selected extra link inputs.
  ARCHIVES="$ARCHIVES ${XNU_EXTRA_LD_ARCHIVES:-}"
  EXTRA_MAKE_ARGS+=("LD_KERNEL_ARCHIVES=$KERNEL_EXTRA_ARCHIVES$ARCHIVES")
  if [ -n "$KERNEL_ARCHIVE_DEPENDENCIES" ]; then
    EXTRA_MAKE_ARGS+=("XNU_EXTERNAL_KERNEL_ARCHIVES=$KERNEL_ARCHIVE_DEPENDENCIES")
  fi
fi

# --- build ------------------------------------------------------------------
# XNU's link target does not list external archives as dependencies. Remove the
# previous linked kernel before make so an updated GPU archive is always linked.
rm -f "$OBJ/mach.development.kebab" "$OBJ/mach.development.kebab.unstripped"
# The DEVELOPMENT config of xnu-8796 links the UBSan minimal runtime, which the
# Xcode 16 toolchain only ships as a dynamic dylib and xnu expects from the
# matching KDK. This hold has no KDK 13.5, so build the bring-up kernel with
# UBSan disabled: no instrumented integer-overflow checks, no runtime symbols.
make -C .cache/xnu-work "${XNU_BUILD_TARGET:-build}" SDKROOT=iphoneos ARCH_CONFIGS=ARM64 \
  MACHINE_CONFIGS=KEBAB KERNEL_CONFIGS=DEVELOPMENT \
  ARCH_STRING_FOR_CURRENT_MACHINE_CONFIG="$XNU_ARCH" \
  DEPLOYMENT_TARGET_FLAGS="-miphoneos-version-min=$IOS_VERSION $TARGET_DEFINE" \
  DEPLOYMENT_LINKER_FLAGS="-Wl,-ios_version_min,$IOS_VERSION" \
  RC_DARWIN_KERNEL_VERSION="$XNU_DARWIN" RC_ProjectSourceVersion="$XNU_VERSION" \
  ARM64_LINK_ADDR=0xfffffe0006004000 ARM64_PLKSEG_ADDR=0xfffffe0003004000 \
  LARGE_MEMORY_DEFINE=-DARM_LARGE_MEMORY=1 \
  UBSAN_CHECKS= UBSAN_RUNTIME= \
  BUILD_LTO=0 BOUND_CHECKS=0 BUILD_WERROR="${XNU_BUILD_WERROR:-0}" MAKEJOBS=-j"${JOBS:-10}" \
  CFLAGS_EXTRA="$EXTRA_CFLAGS" ${EXTRA_MAKE_ARGS[@]+"${EXTRA_MAKE_ARGS[@]}"} \
  OBJROOT="$ROOT/build/xnu/ios-obj" SYMROOT="$ROOT/build/xnu/ios-sym" DSTROOT="$ROOT/build/xnu/ios-dst"
if [ "$BOOTSTRAP" = 0 ]; then
  test -f "$KERNEL"
  mkdir -p build/xnu
  cp "$KERNEL" build/xnu/kernel.macho
  echo "kernel: build/xnu/kernel.macho from $KERNEL"
fi
