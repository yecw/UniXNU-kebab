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
PATCHES=patches/xnu-8796-kebab
COMPAT=scripts/xnu-16k-compat

# --- source and the ordered board series -----------------------------------
if [ ! -d refer/xnu/.git ]; then
  echo 'refer/xnu is missing; run "unixnu fetch" first' >&2
  exit 1
fi
if [ ! -d .cache/xnu-work/.git ]; then
  git clone --shared refer/xnu .cache/xnu-work
elif ! git -C .cache/xnu-work cat-file -e "$XNU_COMMIT^{commit}" 2>/dev/null; then
  # A tree shared with another OS profile may predate this source tag.
  rm -rf .cache/xnu-work
  git clone --shared refer/xnu .cache/xnu-work
fi
# The identity of the applied source: every board patch and every build-compat patch.
PATCH_ID=$( { cat "$PATCHES"/*.patch "$COMPAT"/*.patch; } | shasum -a 256 | cut -d' ' -f1)
STAMP=.cache/xnu-work/.kebab-16k-$PATCH_ID
# A local tree (--local-module refer:xnu) can be the same source content under a
# different commit object; fall back to its HEAD when the pinned hash is absent.
BASE_COMMIT=$XNU_COMMIT
if [ ! -d .cache/xnu-work/.git ] || ! git -C .cache/xnu-work cat-file -e "$XNU_COMMIT^{commit}" 2>/dev/null; then
  BASE_COMMIT=$(git -C .cache/xnu-work rev-parse HEAD)
  echo "build-xnu-16k-kebab.sh: $XNU_COMMIT not in the work tree; using $BASE_COMMIT" >&2
fi
if [ ! -f "$STAMP" ]; then
  git -C .cache/xnu-work reset --hard --quiet "$BASE_COMMIT"
  git -C .cache/xnu-work clean -fdq
  for patch in "$ROOT/$PATCHES"/*.patch "$ROOT/$COMPAT"/*.patch; do
    git -C .cache/xnu-work apply "$patch"
  done
  rm -f .cache/xnu-work/.kebab-16k-*
  touch "$STAMP"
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
  # Weak kebab probe stubs and any board-selected extra link inputs.
  ARCHIVES="$ARCHIVES ${XNU_EXTRA_LD_ARCHIVES:-}"
  EXTRA_MAKE_ARGS+=("LD_KERNEL_ARCHIVES=$KERNEL_EXTRA_ARCHIVES$ARCHIVES")
fi

# --- build ------------------------------------------------------------------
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
