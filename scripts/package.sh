#!/usr/bin/env bash
# Official device-repo packaging entry. This kebab 16K tree cannot yet produce
# a flashable image from a clean public checkout, so the script fails closed.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scripts/package.sh [--dry-run] [-h|--help]

This repository is not a reproducible UniXNU release tree yet.
A clean checkout lacks the Mac/Xcode 20H392 donor inputs, private firmware,
and a qualified unixnu release recipe. See docs/OFFICIAL-LAYOUT-MIGRATION.md.
EOF
}

case "${1:-}" in
  -h|--help)
    usage
    exit 0
    ;;
esac

usage >&2
echo "error: packaging is not yet reproducible from this public checkout" >&2
echo "live path remains the documented Mac native build plus P3 packaging; this script will not fake success" >&2
exit 1
