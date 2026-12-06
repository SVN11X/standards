#!/usr/bin/env bash
# Builds, validates and installs the native Antigravity plugin for Desktop App and agy CLI.
# Usage: scripts/install-antigravity.sh [--out-dir PATH] [--build-only]
set -euo pipefail

out_dir=""
build_only=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --out-dir) out_dir="$2"; shift 2 ;;
    --build-only) build_only=1; shift ;;
    *) echo "Usage: scripts/install-antigravity.sh [--out-dir PATH] [--build-only]" >&2; exit 2 ;;
  esac
done

root="$(cd "$(dirname "$0")/.." && pwd)"
cleanup=0
if [ -z "$out_dir" ]; then
  out_dir="$(mktemp -d)/antigravity-standards"
  cleanup=1
  trap 'rm -rf "$(dirname "$out_dir")"' EXIT
fi

python "$root/scripts/standard.py" antigravity-plugin "$out_dir"

if ! command -v agy >/dev/null 2>&1; then
  if [ "$build_only" -eq 1 ]; then
    echo "Built Antigravity plugin in $out_dir (agy not found on PATH; skipped validate and install)."
    exit 0
  fi
  echo "agy CLI not found on PATH. Install Antigravity CLI, or pass --build-only --out-dir <path>." >&2
  exit 1
fi

agy plugin validate --strict "$out_dir"
if [ "$build_only" -eq 0 ]; then
  agy plugin install "$out_dir"
  echo "Installed SVN11X/standards plugin into Antigravity."
else
  echo "Built and validated Antigravity plugin in $out_dir"
fi
