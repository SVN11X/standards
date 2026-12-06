#!/usr/bin/env bash
# Owner-only interactive launcher: checks Claude Code's handoff queue for the current repository
# and starts an interactive agy session on /assigned-tasks when open tasks exist.
# Never invoke this from Claude Code, orchestrate.py, or automated loops.
# Usage: scripts/agy-assigned.sh [--model <model-id>] [--repo <path>]
set -euo pipefail

model=""
repo="."
while [ "$#" -gt 0 ]; do
  case "$1" in
    --model) model="$2"; shift 2 ;;
    --repo) repo="$2"; shift 2 ;;
    *) echo "Usage: scripts/agy-assigned.sh [--model <model-id>] [--repo <path>]" >&2; exit 2 ;;
  esac
done

python_cmd=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    python_cmd="$candidate"
    break
  fi
done
if [ -z "$python_cmd" ]; then
  echo "Python not found on PATH." >&2
  exit 1
fi

scripts_dir="$(cd "$(dirname "$0")" && pwd)"
handoff="$scripts_dir/handoff.py"
if [ ! -f "$handoff" ]; then
  echo "handoff.py not found at $handoff" >&2
  exit 1
fi

raw="$("$python_cmd" "$handoff" list --repo "$repo" --state open --json)"
summary="$("$python_cmd" -c 'import json, sys
tasks = json.loads(sys.stdin.read() or "[]")
if not tasks:
    sys.exit(0)
print(f"Pending assigned tasks from Claude Code ({len(tasks)}):")
for t in tasks:
    print(f"  - [{t[\"id\"]}] ({t[\"state\"]}) {t[\"title\"]}")
' <<< "$raw")"

if [ -z "$summary" ]; then
  echo "No pending assigned tasks from Claude Code for this repository."
  exit 0
fi

printf '%s\n' "$summary"

if ! command -v agy >/dev/null 2>&1; then
  echo "agy CLI not found on PATH. Install Antigravity CLI and run again." >&2
  exit 1
fi

cd "$repo"
if [ -n "$model" ]; then
  exec agy --model "$model" -i "/assigned-tasks"
fi
exec agy -i "/assigned-tasks"
