#!/bin/sh
# Tripwire: example-model docs must not teach a session-starting Codex catalog check.
#
# Fails if:
#   1. scripts/print-model-catalog.sh is missing or no longer names the safe Codex catalog;
#   2. README does not point at that script;
#   3. a docs line mentions `codex models` without also saying it starts a session / must not be run.
#
# Does not prove pins are current. Does not start a model turn.

set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
fail=0

if [ ! -s "$ROOT/scripts/print-model-catalog.sh" ]; then
  echo "FAIL: scripts/print-model-catalog.sh is missing"
  fail=1
else
  grep -qF 'codex debug models' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer names \`codex debug models\`"
    fail=1
  }
  grep -qF 'codex models' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer warns against \`codex models\`"
    fail=1
  }
  grep -qF 'data.get("models")' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer reads the Codex models-list schema"
    fail=1
  }
  # Grok catalog must stay isolated + bounded (availability ladder step 2).
  grep -qF -- '--hermetic-home' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh Grok catalog lost hermetic-home isolation"
    fail=1
  }
  grep -qF 'run_to 20 agy models' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh Gemini catalog lost the 20s watchdog"
    fail=1
  }
  grep -qF 'run_to 20 codex debug models' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh Codex catalog lost the 20s group watchdog"
    fail=1
  }
  grep -qF 'catalog_watchdog.py' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer uses catalog_watchdog.py"
    fail=1
  }
  grep -qF 'run_grok_catalog' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh lost the isolated Grok catalog helper"
    fail=1
  }
  if grep -qE 'XAI_API_KEY="\$' "$ROOT/scripts/print-model-catalog.sh"; then
    echo "FAIL: print-model-catalog.sh still interpolates XAI_API_KEY onto a command line"
    fail=1
  fi
  grep -qF '${HOME:-}' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer guards \$HOME under set -u in the subscription branch"
    fail=1
  }
  grep -qF '$(pwd)/$_ap' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer absolutizes a relative GROK_AUTH_PATH before isolation"
    fail=1
  }
  grep -qF 'auth update disk written' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer discloses in-place Grok token refresh"
    fail=1
  }
  grep -qF 'Available models:|Default model:' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer requires Grok model-list markers"
    fail=1
  }
  grep -qF "trap '_stop_grok 130' INT" "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer exits on SIGINT after Grok cleanup"
    fail=1
  }
  grep -qF 'run_to 5 codex --version' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh Codex --version probe is unbounded"
    fail=1
  }
  grep -qF '_gh=$(cd "$_gh" && pwd)' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer absolutizes Grok temp dirs"
    fail=1
  }
  grep -qF 'python3 "$WATCHDOG" --timeout "$_secs" -- "$@"' "$ROOT/scripts/print-model-catalog.sh" || {
    echo "FAIL: print-model-catalog.sh no longer separates child args from watchdog options"
    fail=1
  }
fi

if [ ! -s "$ROOT/scripts/catalog_watchdog.py" ]; then
  echo "FAIL: scripts/catalog_watchdog.py is missing"
  fail=1
else
  grep -qF 'start_new_session=True' "$ROOT/scripts/catalog_watchdog.py" || {
    echo "FAIL: catalog_watchdog.py no longer starts a new process group"
    fail=1
  }
  grep -qF 'live_pgid != proc.pid' "$ROOT/scripts/catalog_watchdog.py" || {
    echo "FAIL: catalog_watchdog.py no longer verifies the leader still owns its pgid before killpg"
    fail=1
  }
  if grep -qF 'Leader may have exited while a background worker' "$ROOT/scripts/catalog_watchdog.py"; then
    echo "FAIL: catalog_watchdog.py still killpg's after the leader was reaped (PID-reuse)"
    fail=1
  fi
  grep -qF 'signal.SIGINT' "$ROOT/scripts/catalog_watchdog.py" || {
    echo "FAIL: catalog_watchdog.py no longer traps SIGINT"
    fail=1
  }
  grep -qF 'SIGHUP' "$ROOT/scripts/catalog_watchdog.py" || {
    echo "FAIL: catalog_watchdog.py no longer traps SIGHUP"
    fail=1
  }
  if grep -qE 'str \| None|list\[str\]|dict\[str' "$ROOT/scripts/catalog_watchdog.py"; then
    echo "FAIL: catalog_watchdog.py still uses PEP 604 / 3.9-incompatible annotations"
    fail=1
  fi
  grep -qF 'os.environ.get("XAI_API_KEY")' "$ROOT/scripts/catalog_watchdog.py" || {
    echo "FAIL: catalog_watchdog.py no longer reads the API key from the environment"
    fail=1
  }
fi

grep -qF 'scripts/print-model-catalog.sh' "$ROOT/README.md" || {
  echo "FAIL: README.md does not point at scripts/print-model-catalog.sh"
  fail=1
}

# New Grok generations are account-specific. The two copy-paste helpers must
# keep a known prior default and make 4.7 an explicit catalog-gated opt-in.
if [ "$(grep -Fc 'model=${GROK_RELAY_MODEL:-grok-4.6}' "$ROOT/SKILL.md")" -ne 2 ] ||
   [ "$(grep -Fc -- '-m "$model" --disable-web-search' "$ROOT/SKILL.md")" -ne 4 ]; then
  echo "FAIL: Grok helpers lost the account-gated model selection"
  fail=1
fi
grep -qF 'require an exact `grok-4.7` entry under `Available models:`' "$ROOT/SKILL.md" || {
  echo "FAIL: Grok 4.7 preflight no longer checks the authenticated account catalog"
  fail=1
}

# A requested Claude model id is not proof of the served model. Keep the
# documented Opus 5.5 probe bounded, noninteractive and tied to modelUsage.
for needle in '"claude", "-p"' '"--model", "claude-opus-5-5"' '"--tools", ""' '"--output-format", "json"' 'timeout=90, check=False' 'result.get("modelUsage")' '"claude-opus-5-5" not in served'; do
  grep -qF -- "$needle" "$ROOT/references/cli-reference.md" || {
    echo "FAIL: Claude Opus 5.5 probe lost a bounded served-model assertion"
    fail=1
  }
done

for f in README.md SKILL.md references/cli-reference.md; do
  # A line that mentions the bad subcommand must also be a warning, not a how-to.
  awk -v F="$f" '
    $0 ~ /codex models/ {
      if ($0 !~ /starts a session|Do \*\*not\*\* run|Do not run|do not run|not a catalog|that starts/) {
        printf "FAIL: %s:%d mentions `codex models` without warning it starts a session\n", F, NR
        rc = 1
      }
    }
    END { exit rc }
  ' "$ROOT/$f" || fail=1
done

# Check wrapped prose too. A run verified on 0.177.4 is not a minimum or a first appearance.
for f in "$ROOT/SKILL.md" "$ROOT/README.md" "$ROOT"/references/*.md; do
  awk -v file="${f#"$ROOT"/}" '
    BEGIN { RS = "" }
    {
      text = tolower($0)
      gsub(/[`*]/, "", text)
      gsub(/[[:space:]]+/, " ", text)
      if (text ~ /0\.177\.4( *\+| or (newer|later|higher)| and (newer|later|above))/ ||
          text ~ /(requires?|needs?|at least|minimum|>=) +(codex(-cli)? +)?v?0\.177\.4([^0-9]|$)/ ||
          text ~ /bundled catalog (in|since|starting (in|with)) (codex(-cli)? )?v?0\.177\.4([^0-9]|$)/ ||
          text ~ /0\.177\.4 (first )?(added|introduced|bundled) (gpt-6\.3-astra|astra|it|the bundled catalog)/) {
        print "FAIL: " file " states a Codex 0.177.4 floor or bundled-catalog debut"
        exit 1
      }
    }
  ' "$f" || fail=1
done

# GPT answer recipes set high explicitly: the bundled catalog (0.177.3 onward) lists low,
# but a refreshed account catalog listed medium on 2026-12-13. Do not infer runtime precedence.
GPT_MODEL='-c model="gpt-6.3-astra"'
GPT_EFFORT='model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"'
for want in \
  "SKILL.md|codex exec $GPT_MODEL -c $GPT_EFFORT \"your question here\"" \
  "SKILL.md|codex exec $GPT_MODEL -c $GPT_EFFORT < /tmp/handoff.md" \
  "SKILL.md|lane_run 600 --stdin /tmp/handoff.md codex exec $GPT_MODEL -c $GPT_EFFORT >" \
  "references/party-mode.md|lane_run 600 --stdin brief codex exec $GPT_MODEL -c $GPT_EFFORT" \
  "references/role-routing.md|-m gpt-6.3-astra -c $GPT_EFFORT </dev/null" \
  "SKILL.md|-c approval_policy=\"never\" $GPT_MODEL -c $GPT_EFFORT" \
  "SKILL.md|codex exec review $GPT_MODEL -c $GPT_EFFORT --uncommitted"; do
  f=${want%%|*}; s=${want#*|}
  grep -qF -- "$s" "$ROOT/$f" || {
    echo "FAIL: $f lost the explicit GPT effort in: $s"
    fail=1
  }
done
for f in SKILL.md references/cli-reference.md references/party-mode.md; do
  # Any code line that starts an answer-only `codex exec` must carry model_reasoning_effort.
  # Agentic edit runs (--sandbox workspace-write) and resume are not answer recipes; a
  # multi-line call carries the flag on a continuation line, so look ahead two lines.
  awk -v F="$f" '
    { line[NR] = $0 }
    END {
      for (n = 1; n <= NR; n++) {
        l = line[n]
        if (l !~ /^[[:space:]]*(codex exec|lane_run [0-9]+ .*codex exec)|\| codex exec /) continue
        if (l ~ /codex exec (resume|--sandbox)/) continue
        call = l
        k = n
        while (call ~ /\\$/ && k < n + 3) { k++; call = call " " line[k] }
        if (call !~ /model_reasoning_effort/) {
          printf "FAIL: %s:%d codex answer recipe without an explicit model_reasoning_effort\n", F, n
          rc = 1
        }
      }
      exit rc
    }
  ' "$ROOT/$f" || fail=1
done

# GPT-6.3 Astra is the only GPT model. Every code line that starts `codex exec` (answer,
# review, sandboxed edit or image run; not `resume`, which keeps the session's model) must pin
# it, and no other GPT model id may appear in the skill, its references or its scripts.
for f in SKILL.md references/cli-reference.md references/party-mode.md references/role-routing.md; do
  awk -v F="$f" '
    { line[NR] = $0 }
    END {
      for (n = 1; n <= NR; n++) {
        l = line[n]
        if (l !~ /^[[:space:]]*(codex exec|lane_run [0-9]+ .*codex exec|perl .*codex exec)|\| codex exec |`codex exec -s /) continue
        if (l ~ /codex exec resume/) continue
        call = l
        k = n
        while (call ~ /\\$/ && k < n + 3) { k++; call = call " " line[k] }
        if (call !~ /(model="gpt-6\.3-astra"|-m gpt-6\.3-astra)/) {
          printf "FAIL: %s:%d codex exec recipe without the gpt-6.3-astra pin\n", F, n
          rc = 1
        }
      }
      exit rc
    }
  ' "$ROOT/$f" || fail=1
done
for f in "$ROOT/SKILL.md" "$ROOT"/references/*.md "$ROOT"/scripts/*.sh "$ROOT"/scripts/*.py; do
  case "$f" in */scripts/regression-model-pins.sh) continue ;; esac
  [ -f "$f" ] || continue
  # -o lists every GPT id on a line, so a line naming 6.3 Astra next to an old id still fails.
  other_gpt=$(grep -noE 'gpt-[0-9][a-z0-9.-]*[a-z0-9]' "$f" | grep -vE ':gpt-6\.3-astra$' || true)
  if [ -n "$other_gpt" ]; then
    echo "FAIL: ${f#"$ROOT"/} names a GPT model id other than gpt-6.3-astra:"
    echo "$other_gpt"
    fail=1
  fi
done
grep -qF 'codex debug models` JSON catalog. If it is not listed, skip the GPT lane' "$ROOT/SKILL.md" || {
  echo "FAIL: GPT preflight no longer requires gpt-6.3-astra in the account catalog"
  fail=1
}

if [ "$fail" -eq 0 ]; then
  echo "OK: model-pin docs do not teach \`codex models\` as a catalog; print-model-catalog.sh is linked."
fi
exit "$fail"
