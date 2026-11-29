#!/usr/bin/env bash
# Git Bash/Linux/macOS convenience wrapper; Python entry point also runs on Windows.
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$script_dir/setup_branches.py" "$@"
fi
exec python "$script_dir/setup_branches.py" "$@"
