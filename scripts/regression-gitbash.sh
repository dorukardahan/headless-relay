#!/usr/bin/env bash
# Git Bash on Windows: the shipped shell helpers reach the Python runner, with stub CLIs only.
# Checks path conversion (/c/... root and brief), HEADLESS_RELAY_PYTHON, exit codes and that a
# prompt that cmd.exe would change is refused instead of sent. Also runs on macOS and Linux.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
fail() { printf 'git bash regression: FAIL: %s\n' "$1" >&2; exit 1; }
case "$(uname -s)" in MINGW*|MSYS*) windows=1; py=python ;; *) windows=; py=python3 ;; esac
export HEADLESS_RELAY_ROOT=$ROOT HEADLESS_RELAY_PYTHON=$py HEADLESS_RELAY_HEARTBEAT=0 HEADLESS_RELAY_HOME=$T/clean
"$py" - "$ROOT/SKILL.md" > "$T/helpers.sh" <<'PY'
import re, sys
text = open(sys.argv[1], encoding="utf-8").read()
blocks = [b for b in re.findall(r"```bash\n(.*?)\n```", text, re.S) if "lane_run() (" in b or "claude_relay() (" in b]
sys.stdout.reconfigure(newline="\n")
print("\n".join(blocks))
PY
mkdir "$T/bin"
cat > "$T/bin/stub.py" <<'PY'
import json, sys
data = sys.stdin.buffer.read().decode("utf-8").strip()
if "stream-json" in sys.argv:
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "claude says hi", "modelUsage": {}}))
else:
    print("answer: " + data)
PY
for name in opencode claude; do
  # npm installs both on Windows: a sh script, which Git Bash finds, and a .cmd shim, which Python runs.
  printf '#!/bin/sh\nexec %s "%s" "$@"\n' "$py" "$T/bin/stub.py" > "$T/bin/$name" && chmod +x "$T/bin/$name"
  [ -z "$windows" ] || printf '@%s "%%~dp0stub.py" %%*\r\n' "$py" > "$T/bin/$name.cmd"
done
export PATH="$T/bin:$PATH"
. "$T/helpers.sh"
mkdir "$T/repo" && cd "$T/repo"
printf 'review this\n' > brief.md
[ "$(glm_answer brief.md | tr -d '\r')" = "answer: review this" ] || fail "glm_answer (relative path)"
[ "$(glm_answer "$T/repo/brief.md" | tr -d '\r')" = "answer: review this" ] || fail "glm_answer (absolute path)"
[ "$(claude_relay -p hello)" = "claude says hi" ] || fail "claude_relay"
rc=0; lane_run 20 no-such-cli >/dev/null 2>&1 || rc=$?
[ "$rc" = 127 ] || fail "missing CLI: $rc"
if [ -n "$windows" ]; then
  rc=0; claude_relay -p 'say "hi"' >/dev/null 2>"$T/err" || rc=$?
  { [ "$rc" = 2 ] && grep -q 'batch-file shim' "$T/err"; } || fail "a quoted prompt went through a .cmd shim: $rc"
fi
echo "git bash regression: PASS"
