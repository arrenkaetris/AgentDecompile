#!/usr/bin/env bash
# Local repository hygiene gate (tracked files + outgoing commits).
# Blocks accidental pushes containing local agent state files or user-configured
# private regex patterns from $AGENTDECOMPILE_HYGIENE_PATTERNS (or
# ~/.config/agentdecompile/hygiene-patterns.txt).
#
# Usage:
#   scripts/check-local-hygiene.sh                  # Scan tracked files + HEAD
#   scripts/check-local-hygiene.sh --pre-push       # Pre-push hook (reads stdin refs)
#   scripts/check-local-hygiene.sh --install-hook   # Install .git/hooks/pre-push
set -euo pipefail

if ! ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
  ROOT="$(cd "$(dirname "$0")/.." && pwd)"
fi
cd "$ROOT"

if [ "${1:-}" = "--install-hook" ]; then
  GIT_COMMON_DIR="$(git rev-parse --git-common-dir)"
  HOOK_PATH="$GIT_COMMON_DIR/hooks/pre-push"
  if [ -e "$HOOK_PATH" ]; then
    echo "Pre-push hook already exists at $HOOK_PATH; leaving untouched."
    exit 0
  fi
  mkdir -p "$(dirname "$HOOK_PATH")"
  cat > "$HOOK_PATH" <<'HOOK'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$ROOT/scripts/check-local-hygiene.sh" ]; then
  exec "$ROOT/scripts/check-local-hygiene.sh" --pre-push
fi
HOOK
  chmod +x "$HOOK_PATH"
  echo "Installed pre-push hygiene hook at $HOOK_PATH"
  exit 0
fi

MODE="tree"
if [ "${1:-}" = "--pre-push" ]; then
  MODE="pre-push"
fi

PATTERN_FILE="${AGENTDECOMPILE_HYGIENE_PATTERNS:-${XDG_CONFIG_HOME:-$HOME/.config}/agentdecompile/hygiene-patterns.txt}"
CONTENT_REGEX=""
if [ -f "$PATTERN_FILE" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in
      ""|\#*) continue ;;
    esac
    if [ -z "$CONTENT_REGEX" ]; then
      CONTENT_REGEX="$line"
    else
      CONTENT_REGEX="${CONTENT_REGEX}|${line}"
    fi
  done < "$PATTERN_FILE"
  if [ -n "$CONTENT_REGEX" ]; then
    CONTENT_REGEX="(${CONTENT_REGEX})"
  fi
fi

FORBIDDEN_PATHS_REGEX='^(\.cursor/hooks/state/|\.tmp-debug-resource/|\.tmp-get-function-verify/|ralphy-spec/state\.db$|memory/HANDOFF\.md$|\.github/FUNDING\.yml$|\.codex/config\.toml$)'

FAIL=0

# 1. Check tracked paths
while IFS= read -r path; do
  if [[ "$path" =~ $FORBIDDEN_PATHS_REGEX ]]; then
    echo "HYGIENE ERROR: forbidden local/state path tracked: $path" >&2
    FAIL=1
  fi
done < <(git ls-files)

# 2. Check tracked file contents against optional local pattern file
if [ -n "$CONTENT_REGEX" ]; then
  if git grep -I -n -i -E "$CONTENT_REGEX" -- . >/dev/null 2>&1; then
    echo "HYGIENE ERROR: configured private pattern detected in tracked files:" >&2
    git grep -I -n -i -E "$CONTENT_REGEX" -- . | head -n 20 >&2
    FAIL=1
  fi
fi

# 3. Check commit metadata/messages
check_commit_range() {
  [ -n "$CONTENT_REGEX" ] || return 0
  local log_out
  log_out="$(git log "$@" --format="%H %an <%ae> %cn <%ce> %B")"
  if printf '%s\n' "$log_out" | grep -i -E "$CONTENT_REGEX" >/dev/null 2>&1; then
    echo "HYGIENE ERROR: configured private pattern found in commit headers/messages ($*)" >&2
    FAIL=1
  fi
}

if [ "$MODE" = "pre-push" ]; then
  ZERO="0000000000000000000000000000000000000000"
  while read -r _local_ref local_sha _remote_ref remote_sha; do
    [ -z "${local_sha:-}" ] && continue
    [ "$local_sha" = "$ZERO" ] && continue
    if [ "$remote_sha" = "$ZERO" ]; then
      check_commit_range "$local_sha" --not --remotes
    else
      check_commit_range "${remote_sha}..${local_sha}"
    fi
  done
else
  check_commit_range -n 20 HEAD
fi

exit "$FAIL"
