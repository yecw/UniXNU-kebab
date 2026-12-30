#!/bin/bash
# Apply the original-IOSurface follow-up patches to an XNU tree.
#
# Typical macOS use, after this branch is checked out:
#   scripts/apply-orig-iosurface-patches.sh /path/to/xnu-work
#
# The XNU tree must already contain the orig-display-migration series through
# 0699 (0621-0624 applied, built-in classes renamed). The normal unixnu kernel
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
