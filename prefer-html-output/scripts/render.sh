#!/usr/bin/env bash
# render.sh — Standardized HTML output for prefer-html-output skill
# Usage:   render.sh <html_file> [--scenario <key>] [--no-open] [--long-term]
# Output:  最终绝对路径到 stdout

set -euo pipefail

HTML_FILE=""
SCENARIO=""
NO_OPEN=false
LONG_TERM=false
USAGE="Usage: render.sh <html_file> [--scenario <key>] [--no-open] [--long-term]"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --scenario)
      if [[ $# -lt 2 ]]; then
        echo "--scenario requires a value" >&2
        exit 2
      fi
      SCENARIO="$2"
      shift 2
      ;;
    --no-open)
      NO_OPEN=true
      shift
      ;;
    --long-term)
      LONG_TERM=true
      shift
      ;;
    -h|--help)
      echo "$USAGE"
      exit 0
      ;;
    -*)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
    *)
      HTML_FILE="$1"
      shift
      ;;
  esac
done

# Validate
if [[ -z "$HTML_FILE" ]]; then
  echo "$USAGE" >&2
  exit 2
fi
if [[ ! -f "$HTML_FILE" ]]; then
  echo "File not found: $HTML_FILE" >&2
  exit 1
fi
if [[ "$HTML_FILE" != *.html ]]; then
  echo "Not an .html file: $HTML_FILE" >&2
  exit 1
fi

# Long-form scenarios → 文章/
LONGFORM=("weekly-report" "incident-report" "concept-explainer" "feature-explainer" "slide-deck")

is_in_array() {
  local needle="$1"
  shift
  for x in "$@"; do
    [[ "$x" == "$needle" ]] && return 0
  done
  return 1
}

CLAUDECODE_ROOT="$HOME/Documents/Agent/ClaudeCode"
CWD="$(pwd)"
DATE="$(date +%Y-%m-%d)"
TIME="$(date +%H%M%S)"

if [[ "$CWD" == "$CLAUDECODE_ROOT" || "$CWD" == "$CLAUDECODE_ROOT/"* ]]; then
  if $LONG_TERM; then
    TARGET_DIR="$CLAUDECODE_ROOT/常驻文件/html"
  elif [[ -n "$SCENARIO" ]] && is_in_array "$SCENARIO" "${LONGFORM[@]}"; then
    TARGET_DIR="$CLAUDECODE_ROOT/文章/$DATE"
  else
    TARGET_DIR="$CLAUDECODE_ROOT/临时/html-output"
  fi
else
  TARGET_DIR="$CWD/html-output/$DATE"
fi

mkdir -p "$TARGET_DIR"

BASE="$(basename "$HTML_FILE" .html)"
TARGET_PATH="$TARGET_DIR/${BASE}-${TIME}.html"

# 避免极端情况下同秒重名
if [[ -e "$TARGET_PATH" ]]; then
  TARGET_PATH="$TARGET_DIR/${BASE}-${TIME}-$$.html"
fi

mv "$HTML_FILE" "$TARGET_PATH"

if ! $NO_OPEN; then
  open "$TARGET_PATH"
fi

echo "$TARGET_PATH"
