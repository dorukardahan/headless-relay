#!/bin/bash
# Offline regression for the Gemini (agy) read-only rules. Never calls a real model: a stub `agy`
# on PATH records its arguments. Checks that agy_answer passes AGY_RO before the caller's
# arguments, refuses flags that would undo it, and that the documented answer-only recipes keep
# --settings "$AGY_RO" and do not fall back to --mode plan.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SKILL="$ROOT/SKILL.md"
fail() { printf 'agy read-only regression: FAIL: %s\n' "$1" >&2; exit 1; }

T=$(mktemp -d "${TMPDIR:-/tmp}/agyro.XXXXXX")
trap 'rm -rf "$T"' EXIT

# Extract AGY_RO, agy_run and agy_answer exactly as documented.
awk '/^# agy_run SECS AGY-ARGS/{f=1} f{print} f && /^agy_answer\(\) \($/{g=1} g && /^\)$/{exit}' \
  "$SKILL" > "$T/helpers.sh"
grep -q '^AGY_RO=' "$T/helpers.sh" || fail "AGY_RO is not defined next to agy_run"
grep -q '^agy_answer() ($' "$T/helpers.sh" || fail "agy_answer was not extracted"
bash -n "$T/helpers.sh" || fail "helpers do not parse"

# Stub agy: record argv (one per line), then answer.
mkdir "$T/bin"
cat > "$T/bin/agy" <<'EOF'
#!/bin/sh
for a in "$@"; do printf '%s\n' "$a"; done > "$AGY_STUB_ARGS"
[ "$1" != login ] || exit "${AGY_STUB_LOGIN:-0}"
[ -n "${AGY_STUB_EMPTY:-}" ] || printf 'stub answer\n'
EOF
chmod +x "$T/bin/agy"
export PATH="$T/bin:$PATH" AGY_STUB_ARGS="$T/args"

run() { bash -c '. "$1"; shift; agy_answer "$@"' _ "$T/helpers.sh" "$@"; }

out=$(run 30 -p "question" --model m) || fail "agy_answer failed on a plain call"
[ "$out" = "stub answer" ] || fail "unexpected answer: $out"
expected=$(printf '%s\n' --settings \
  '{"permissions":{"deny":["write_file(*)","command(*)","execute_url(*)","mcp(*)"]}}' \
  -p question --model m)
[ "$(cat "$T/args")" = "$expected" ] || fail "agy argv is not --settings AGY_RO then the caller's args: $(tr '\n' ' ' < "$T/args")"

# Values of option flags are skipped, so a prompt equal to a refused flag still passes the check.
run 30 -p "--mode" >/dev/null || fail "a prompt value was mistaken for a flag"

for bad in "--settings {}" "--settings={}" "--mode plan" "--mode=auto" "--output-format json" "--output-format=json" "--"; do
  # shellcheck disable=SC2086
  if run 30 -p q $bad >/dev/null 2>&1; then fail "agy_answer accepted $bad"; fi
  # shellcheck disable=SC2086
  rc=0; run 30 -p q $bad >/dev/null 2>&1 || rc=$?
  [ "$rc" -eq 2 ] || fail "agy_answer exited $rc (want 2) for $bad"
done

rc=0; AGY_STUB_EMPTY=1 run 30 -p q >/dev/null 2>&1 || rc=$?
[ "$rc" -eq 3 ] || fail "empty answer exited $rc (want 3)"

# Documented answer-only recipes keep AGY_RO; watch_clip no longer uses --mode plan.
for f in "$SKILL" "$ROOT/references/cli-reference.md"; do
  awk '/^watch_clip\(\) \(/,/^\)$/' "$f" > "$T/watch"
  [ -s "$T/watch" ] || fail "watch_clip not found in ${f#"$ROOT"/}"
  grep -q -- '--settings "\$AGY_RO"' "$T/watch" || fail "watch_clip lacks AGY_RO in ${f#"$ROOT"/}"
  # A run that opens a file uses the clean home: with the user's own home, Gemini may open a skill in
  # ~/.agents/skills first, and the refused read ends the run empty (agy 1.6.3).
  grep -q 'HOME=\$H AGY_CLI_DISABLE_AUTO_UPDATE=true agy_run .* --no-server' "$T/watch" || fail "watch_clip does not run from agy_home in ${f#"$ROOT"/}"
  ! grep -v '^[[:space:]]*#' "$T/watch" | grep -q -- '--mode plan' || fail "watch_clip still uses --mode plan in ${f#"$ROOT"/}"
done
grep -q '^if gemini_answer /tmp/handoff.md >' "$SKILL" \
  || fail "consensus Gemini example does not use gemini_answer"
grep -q '"read_file(\*)", "write_file(\*)", "command(\*)", "execute_url(\*)", "mcp(\*)"' "$ROOT/scripts/opinion.py" \
  && grep -q '"gemini-4-neon-high"' "$ROOT/scripts/opinion.py" \
  || fail "scripts/opinion.py lost a Gemini deny rule or the Neon pin"
grep -q 'text=$(cd "$1" && HOME=$AH AGY_CLI_DISABLE_AUTO_UPDATE=true agy_run 900 -p "$P" --no-server' "$SKILL" \
  && grep -q -- '^      --model gemini-4-neon-high --add-dir "$PWD" --settings "$AGY_RO"' "$SKILL" \
  || fail "parallel agy batch lacks agy_home, AGY_RO, the Neon pin or the item-folder cd"

# agy_home: private folder, a link to the Keychains on macOS, no error on a second call.
mkdir -p "$T/user/Library/Keychains"
for _ in 1 2; do
  h=$(HOME="$T/user" HEADLESS_RELAY_HOME= bash -c '. "$1"; agy_home' _ "$T/helpers.sh") || fail "agy_home failed"
done
# Not signed in: stop before a run, because a headless agy would open a sign-in window.
rc=0; o=$(HOME="$T/user" HEADLESS_RELAY_HOME= GEMINI_API_KEY= AGY_STUB_LOGIN=1 bash -c '. "$1"; agy_home' _ "$T/helpers.sh" 2>"$T/err") || rc=$?
[ "$rc" -eq 5 ] && [ -z "$o" ] && grep -q 'agy login' "$T/err" || fail "agy_home without a login exited $rc (want 5) or printed no command"
[ "$h" = "$T/user/.headless-relay/agy" ] && [ -d "$h" ] || fail "agy_home printed $h"
if [ "$(uname)" = Darwin ]; then
  [ "$(readlink "$h/Library/Keychains")" = "$T/user/Library/Keychains" ] || fail "agy_home did not link the Keychains"
fi

# Neon is the default in every agy recipe; Hydrogen appears only in fallback notes and comments.
for f in "$SKILL" "$ROOT/references/cli-reference.md"; do
  awk '/^watch_clip\(\) \(/,/^\)$/' "$f" | grep -q -- '--model gemini-4-neon-high ' \
    || fail "watch_clip does not default to gemini-4-neon-high in ${f#"$ROOT"/}"
  awk '/^agy_image\(\) \(/,/^\)$/' "$f" | grep -q -- '--model gemini-4-neon-high ' \
    || fail "agy_image does not default to gemini-4-neon-high in ${f#"$ROOT"/}"
  # Recipes name models by id. agy 1.6.3 changed the display strings ("Gemini 4 Neon (High)" became
  # "Gemini Neon (High)") and rejects the old ones before the run; the ids stayed the same.
  awk '/agy_(run|answer)|^[ \t]+--model /{l=$0; sub(/[ \t]*#.*/, "", l); if (l ~ /--model "?Gemini /) {print FILENAME ":" FNR ": " $0; bad=1}} END{exit bad}' "$f" \
    || fail "an agy recipe names its model by display string in ${f#"$ROOT"/}"
  # any agy call or --model continuation line, comments stripped, must not name Hydrogen
  awk '/agy_(run|answer)|^[ \t]+--model /{l=$0; sub(/[ \t]*#.*/, "", l); if (l ~ /[Hh]ydrogen/) {print FILENAME ":" FNR ": " $0; bad=1}} END{exit bad}' "$f" \
    || fail "an agy recipe still defaults to Hydrogen in ${f#"$ROOT"/}"
done
grep -q 'agy_answer 300 -p "your question here" --model gemini-4-neon-high' "$SKILL" \
  || fail "the agy answer example does not use gemini-4-neon-high"

printf 'agy read-only regression: PASS\n'
