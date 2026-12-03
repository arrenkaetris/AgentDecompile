#!/usr/bin/env bash
# Copybara-style unidirectional clean mirror exporter.
# Produces a sanitized bare mirror from a private working repository using
# git-filter-repo and verifies it with scripts/check-local-hygiene.sh.
#
# Usage:
#   scripts/export-clean-mirror.sh <source-repo> <output-bare-dir> [config-dir]
#
# Optional files in <config-dir> (default: $XDG_CONFIG_HOME/agentdecompile/export-filter):
#   mailmap.txt      Passed to --mailmap
#   replacements.txt Passed to --replace-text
#   purge-paths.txt  Passed to --invert-paths --paths-from-file
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <source-repo> <output-bare-dir> [config-dir]" >&2
  exit 2
fi

SRC_REPO="$1"
OUT_DIR="$2"
CFG_DIR="${3:-${XDG_CONFIG_HOME:-$HOME/.config}/agentdecompile/export-filter}"

if ! command -v git-filter-repo >/dev/null 2>&1; then
  echo "Error: git-filter-repo is required on PATH." >&2
  exit 2
fi

rm -rf "$OUT_DIR"
git clone --mirror --no-local "$SRC_REPO" "$OUT_DIR"

# Drop internal PR/preserve refs before rewriting.
git -C "$OUT_DIR" for-each-ref --format="delete %(refname)" refs/pull refs/heads/preserve \
  | git -C "$OUT_DIR" update-ref --stdin

ARGS=(--force)
[ -f "$CFG_DIR/mailmap.txt" ] && ARGS+=(--mailmap "$CFG_DIR/mailmap.txt")
[ -f "$CFG_DIR/replacements.txt" ] && ARGS+=(--replace-text "$CFG_DIR/replacements.txt")
[ -f "$CFG_DIR/purge-paths.txt" ] && ARGS+=(--invert-paths --paths-from-file "$CFG_DIR/purge-paths.txt")

git -C "$OUT_DIR" filter-repo "${ARGS[@]}"
git -C "$OUT_DIR" fsck --full

# Verify exported default branch with check-local-hygiene.sh if present.
TMP_CHK="$(mktemp -d)"
trap 'rm -rf "$TMP_CHK"' EXIT
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 "$OUT_DIR" "$TMP_CHK/repo" >/dev/null 2>&1
if [ -x "$TMP_CHK/repo/scripts/check-local-hygiene.sh" ]; then
  "$TMP_CHK/repo/scripts/check-local-hygiene.sh"
fi

echo "Clean mirror exported and verified at: $OUT_DIR"
