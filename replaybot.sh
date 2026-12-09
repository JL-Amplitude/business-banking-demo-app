#!/bin/bash
# Drive real UIKit sessions through XCUITest; SDKs produce Analytics and Replay data.
set -euo pipefail
APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$APP_DIR/Scripts/replaybot.py" "$@"
