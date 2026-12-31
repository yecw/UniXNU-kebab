#!/bin/bash
# Apply the original-IOSurface follow-up patches to an XNU tree.
#
# Typical macOS use, after this branch is checked out:
#   scripts/apply-orig-iosurface-patches.sh /path/to/xnu-work
#
# The XNU tree must already contain the orig-display-migration series through
# 0624 (built-in classes renamed; temporary 0699 removed). The normal unixnu kernel
# build also applies these patches automatically because they are listed in
# patches/xnu/series.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
tree=${1:-}
if [ -z "$tree" ] || [ ! -d "$tree" ]; then
	echo "usage: $0 /path/to/xnu-tree" >&2
	exit 2
fi

patches=(
	"$repo/patches/xnu-8796-kebab/0625-kebab-orig-iosurface-unpublish-builtin-surface-root.patch"
	"$repo/patches/xnu-8796-kebab/0626-kebab-orig-iosurface-reject-builtin-surface-capture.patch"
	"$repo/patches/xnu-8796-kebab/0627-kebab-orig-iosurface-selftest-original-roots.patch"
	"$repo/patches/xnu-8796-kebab/0628-kebab-orig-display-bind-backlight-to-original-service.patch"
	"$repo/patches/xnu-8796-kebab/0629-kebab-orig-display-stop-compiling-builtin-scaler.patch"
	"$repo/patches/xnu-8796-kebab/0630-kebab-orig-display-isolate-builtin-surface-calls.patch"
	"$repo/patches/xnu-8796-kebab/0631-kebab-orig-display-stop-compiling-builtin-surface.patch"
	"$repo/patches/xnu-8796-kebab/0632-kebab-orig-iosurface-selftest-open-close-only.patch"
	"$repo/patches/xnu-8796-kebab/0633-kebab-orig-display-capture-gop-source2.patch"
	"$repo/patches/xnu-8796-kebab/0634-kebab-orig-display-use-nld-vblank-snapshot.patch"
	"$repo/patches/xnu-8796-kebab/0635-kebab-orig-display-backlight-applearmbacklight-identity.patch"
	"$repo/patches/xnu-8796-kebab/0636-kebab-orig-display-backlight-corebrightness-nits-range.patch"
	"$repo/patches/xnu-8796-kebab/0637-kebab-diag-hold-zero-brightness.patch"
	"$repo/patches/xnu-8796-kebab/0638-kebab-diag-unhandled-backlight-property-log.patch"
	"$repo/patches/xnu-8796-kebab/0639-kebab-diag-displaybrightness-payload-log.patch"
	"$repo/patches/xnu-8796-kebab/0640-kebab-diag-displaybrightness-values-only.patch"
	"$repo/patches/xnu-8796-kebab/0641-kebab-m4-gpu-overlay-preboot.patch"
	"$repo/patches/xnu-8796-kebab/0642-kebab-m4-trust-report.patch"
)

for patch in "${patches[@]}"; do
	if git -C "$tree" apply --reverse --check --whitespace=nowarn "$patch" >/dev/null 2>&1; then
		echo "already applied: ${patch##*/}"
		continue
	fi
	git -C "$tree" apply --check --whitespace=error-all "$patch"
	git -C "$tree" apply --whitespace=error-all "$patch"
	echo "applied: ${patch##*/}"
done
