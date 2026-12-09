#!/usr/bin/env bash
#
# Run a CodeRabbit review on local changes.
#
# Usage:
#   ./scripts/coderabbit-review.sh [branch|staged]
#
# Environment:
#   CODERABBIT_BASE    Base branch for comparison (default: main)
#   CODERABBIT_GATE    Gate threshold: critical|major|minor|trivial|info|none
#                      (default: major)
#   CODERABBIT_FORMAT  agent|plain (default: agent)
#   CODERABBIT_DIR     Optional review directory (passed to --dir)
#   CODERABBIT_CONFIG  Optional CodeRabbit config file
#   CODERABBIT_API_KEY Optional Agentic API key for non-interactive auth
#
set -uo pipefail

usage() {
  cat <<'EOF'
Usage: ./scripts/coderabbit-review.sh [branch|staged]

  branch  Review committed and uncommitted changes against CODERABBIT_BASE
  staged  Review only uncommitted/staged changes, including untracked files

Environment:
  CODERABBIT_BASE    Base branch (default: main)
  CODERABBIT_GATE    Gate threshold (default: major; use "none" to disable)
  CODERABBIT_FORMAT  agent|plain (default: agent)
  CODERABBIT_DIR     Optional review directory (passed to --dir)
  CODERABBIT_CONFIG  Optional CodeRabbit config file
  CODERABBIT_API_KEY Optional Agentic API key for non-interactive auth
EOF
}

case "${1:-}" in
  -h|--help|help)
    usage
    exit 0
    ;;
esac

MODE="${1:-branch}"
case "$MODE" in
  branch|staged) ;;
  *)
    usage >&2
    exit 64
    ;;
esac

BASE="${CODERABBIT_BASE:-main}"
GATE="${CODERABBIT_GATE:-major}"
FORMAT="${CODERABBIT_FORMAT:-agent}"
DIR="${CODERABBIT_DIR:-}"
CONFIG="${CODERABBIT_CONFIG:-}"

if ! command -v coderabbit >/dev/null 2>&1; then
  echo "CodeRabbit CLI is not installed." >&2
  echo "Install it with: brew install coderabbit" >&2
  echo "Then authenticate with: coderabbit auth login" >&2
  exit 1
fi

VERSION="$(coderabbit --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1)"
if [[ -z "$VERSION" ]]; then
  echo "Could not determine the CodeRabbit CLI version." >&2
  exit 1
fi

if ! python3 - "$VERSION" <<'PY'
import sys

def parts(value):
    return tuple(int(part) for part in value.split("."))

sys.exit(0 if parts(sys.argv[1]) >= (0, 9, 1) else 1)
PY
then
  echo "CodeRabbit CLI $VERSION is too old; 0.9.1 or newer is required." >&2
  echo "Update it with: brew upgrade coderabbit" >&2
  exit 1
fi

if [[ -n "${CODERABBIT_API_KEY:-}" ]]; then
  if ! coderabbit auth login --api-key "$CODERABBIT_API_KEY" >/dev/null 2>&1; then
    echo "Could not authenticate with CODERABBIT_API_KEY." >&2
    exit 1
  fi
elif ! coderabbit auth status --agent 2>/dev/null | python3 -c '
import json
import sys

lines = [line for line in sys.stdin if line.strip()]
try:
    payload = json.loads(lines[-1]) if lines else {}
except Exception:
    payload = {}
sys.exit(0 if payload.get("authenticated") else 1)
'
then
  echo "CodeRabbit is not authenticated." >&2
  echo "Run: coderabbit auth login" >&2
  exit 1
fi

ARGS=(review)
if [[ "$FORMAT" == "agent" ]]; then
  ARGS+=(--agent)
elif [[ "$FORMAT" != "plain" ]]; then
  echo "Unsupported CODERABBIT_FORMAT: $FORMAT (use agent or plain)." >&2
  exit 64
fi

ARGS+=(--base "$BASE")

if [[ "$MODE" == "staged" ]]; then
  ARGS+=(--uncommitted --include-untracked)
fi

if [[ "$GATE" != "none" ]]; then
  ARGS+=(--gate "$GATE")
fi

if [[ -n "$DIR" ]]; then
  ARGS+=(--dir "$DIR")
fi

if [[ -n "$CONFIG" ]]; then
  ARGS+=(--config "$CONFIG")
fi

mkdir -p .coderabbit
if [[ "$FORMAT" == "agent" ]]; then
  LOG_FILE=".coderabbit/last-review.ndjson"
else
  LOG_FILE=".coderabbit/last-review.txt"
fi

echo "Running CodeRabbit review ($MODE, base=$BASE, gate=$GATE)."
echo "Reviews commonly take 7-30+ minutes."
echo "Writing output to $LOG_FILE"

set +e
coderabbit "${ARGS[@]}" 2>&1 | tee "$LOG_FILE"
STATUS=${PIPESTATUS[0]}
set -e

if [[ "$FORMAT" == "agent" && -s "$LOG_FILE" ]]; then
  python3 scripts/coderabbit-summary.py "$LOG_FILE" || true
fi

exit "$STATUS"
