#!/bin/bash
# Run from any working directory; keep local credentials and checkpoints off Git.
set -euo pipefail
APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required. Install Python 3, then run topup.sh again." >&2
  exit 1
fi
exec python3 "$APP_DIR/Scripts/topup.py" "$@"
