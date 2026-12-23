#!/usr/bin/env python3
"""Offline regression for the agy batch sketch in SKILL.md ("Batch jobs: parallel agy lanes").

Runs the shipped runner block with a stub agy_run (no agy, no model, no network) under every
bash it is given: /bin/bash and bash on PATH, plus HEADLESS_RELAY_TEST_SHELLS (colon-separated
paths, e.g. a bash 3.2 build). Checks:
- agy runs from inside the item folder with --add-dir "$PWD", the prompt names clip.mp4;
- an answer whose first line is not "WATCHED clip.mp4" (a refusal) or that is empty is never
  published, and is retried once;
- a stale claim (dead PID) is reclaimed, a live one is skipped, existing output is skipped;
- the inflight file holds the live lane PID (bash 3.2 has no $BASHPID);
- index.txt lists only published answers.
Negative mutations must make the test fail.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "SKILL.md"

STUB = r'''AGY_RO=/stub/agy-readonly.json
agy_home() { printf "%s\n" /stub/home; }
agy_run() { # stub: answers by $BEHAV/<item>; logs cwd, args and whether the inflight PID is alive
  t=$1; shift
  item=$(basename "$PWD")
  pid=$(cat "$BATCH/inflight/$item" 2>/dev/null || true)
  alive=dead; [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && alive=alive
  add=; mod=; set=; prompt=
  while [ $# -gt 0 ]; do
    case "$1" in
      --add-dir) add=$2; shift ;;
      --model) mod=$2; shift ;;
      --settings) set=$2; shift ;;
      -p) prompt=$2; shift ;;
    esac
    shift
  done
  case "$prompt" in *clip.mp4*) pc=named ;; *) pc=unnamed ;; esac
  printf '%s|%s|%s|%s|%s|%s|%s|%s\n' "$item" "$PWD" "$add" "$mod" "$set" "$pc" "[$pid]" "$alive" >> "$CALLS"
  b=$(cat "$BEHAV/$item" 2>/dev/null || echo ok)
  if [ ! -f clip.mp4 ] || [ "$add" != "$PWD" ]; then
    echo "I could not find the file name in the workspace."; return 0
  fi
  case "$b" in
    ok) printf 'WATCHED clip.mp4\n00:01 text: %s\n' "$(cat clip.mp4)" ;;
    bold) printf '\n**WATCHED clip.mp4**\n00:01 text: %s\n' "$(cat clip.mp4)" ;;
    refuse) echo "I could not find the file name in the workspace." ;;
    noclip) printf 'NO CLIP\nThe file could not be opened.\n' ;;
    late) printf 'Here is what I saw.\nWATCHED clip.mp4\n' ;;
    empty) ;;
    fail) return 7 ;;
  esac
}
'''


RACES = {"failed item retried by other lanes", "no re-check under the claim"}


def runner_block():
    text = SKILL.read_text(encoding="utf-8")
    m = re.search(r"```bash\n(# runner\.sh .*?)```", text, re.S)
    if not m:
        raise SystemExit("FAIL: runner.sh sketch not found in SKILL.md")
    return m.group(1)


def shells():
    found = []
    for s in ["/bin/bash", shutil.which("bash") or ""] + os.environ.get("HEADLESS_RELAY_TEST_SHELLS", "").split(":"):
        if s and os.path.exists(s) and os.path.realpath(s) not in [os.path.realpath(x) for x in found]:
            found.append(s)
    return found


def version(shell):
    return subprocess.run([shell, "-c", 'echo "$BASH_VERSION"'], capture_output=True, text=True).stdout.strip()


def run_batch(shell, block):
    # resolve(): on macOS mkdtemp() gives /var/folders/..., while the stub records $PWD as
    # /private/var/folders/... (/var is a symlink), so compare real paths.
    base = Path(tempfile.mkdtemp(prefix="agy-batch-")).resolve()
    try:
        batch = base / "batch"
        behav = base / "behav"
        batch.mkdir()
        behav.mkdir()
        (batch / "prompt.md").write_text(
            "Watch clip.mp4 in your workspace (read only that file).\n"
            "If you watched it, make the first line exactly: WATCHED clip.mp4\n")
        plan = {"01": "ok", "02": "refuse", "03": "empty", "04": "bold", "05": "ok", "06": "ok",
                "07": "ok", "08": None, "09": "noclip", "10": "late", "11": "fail"}
        for nn, b in plan.items():
            d = batch / "items" / nn
            d.mkdir(parents=True)
            if b is not None:
                (d / "clip.mp4").write_text("clip-" + nn)
                (behav / nn).write_text(b)
        # 05: stale claim by a dead PID -> reclaimed. 06: live claim -> skipped. 07: already done.
        dead = subprocess.Popen(["true"])
        dead.wait()
        live = subprocess.Popen(["sleep", "60"])
        (batch / "locks").mkdir()
        (batch / "inflight").mkdir()
        (batch / "out").mkdir()
        (batch / "locks" / "05").mkdir()
        (batch / "inflight" / "05").write_text(f"{dead.pid}\n")
        (batch / "locks" / "06").mkdir()
        (batch / "inflight" / "06").write_text(f"{live.pid}\n")
        (batch / "out" / "07.md").write_text("WATCHED clip.mp4\nearlier answer\n")
        (batch / "failed").mkdir()
        (batch / "failed" / "05").write_text("1\n")  # failed in an earlier launch: retried now
        (batch / "runner.sh").write_text(STUB + block)
        calls = base / "calls.log"
        env = {"PATH": "/usr/bin:/bin", "HOME": str(base), "BATCH": str(batch), "BEHAV": str(behav),
               "CALLS": str(calls)}
        try:
            run = subprocess.run([shell, "runner.sh"], cwd=batch, env=env, capture_output=True, text=True, timeout=60)
        finally:
            live.kill()
            live.wait()
        log = [l.split("|") for l in calls.read_text().splitlines()] if calls.exists() else []
        out = sorted(p.name for p in (batch / "out").iterdir())
        index = (batch / "index.txt").read_text().splitlines() if (batch / "index.txt").exists() else None
        published = {p.name: p.read_text() for p in (batch / "out").glob("*.md")}
        left = sorted(p.name for p in (batch / "locks").iterdir())
        return run, log, out, index, published, left, str(batch)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def check(shell, block):
    run, log, out, index, published, left, batch = run_batch(shell, block)
    errs = []
    if run.returncode != 0:
        errs.append(f"runner exit {run.returncode}: {run.stderr[-300:]!r}")
    want = ["01.md", "04.md", "05.md", "07.md"]
    if out != want:
        errs.append(f"published {out}, want {want} (refusals, NO CLIP, late marker, empty and failed answers must not be published)")
    if index != ["out/" + w for w in want]:
        errs.append(f"index.txt {index!r}")
    if "earlier answer" not in published.get("07.md", ""):
        errs.append("existing out/07.md was overwritten")
    if left != ["06"]:
        errs.append(f"locks left {left}, want only the live claim 06")
    per = {}
    for row in log:
        per.setdefault(row[0], []).append(row)
    if sorted(per) != ["01", "02", "03", "04", "05", "09", "10", "11"]:
        errs.append(f"agy called for {sorted(per)}")
    for nn, rows in per.items():
        want_calls = 1 if nn in ("01", "04", "05") else 2
        if len(rows) != want_calls:
            errs.append(f"item {nn}: {len(rows)} calls, want {want_calls}")
        for item, cwd, add, model, settings, pc, pid, alive in rows:
            if cwd != f"{batch}/items/{nn}" or add != cwd:
                errs.append(f"item {nn}: agy ran in {cwd} with --add-dir {add}, want the item folder for both")
            if model != "gemini-4-neon-high" or settings != "/stub/agy-readonly.json" or pc != "named":
                errs.append(f"item {nn}: model={model} settings={settings} prompt={pc}")
            if not re.fullmatch(r"\[[0-9]+\]", pid) or alive != "alive":
                errs.append(f"item {nn}: inflight PID {pid} {alive}; want the live lane PID")
    for nn in ("02", "09", "10"):
        if f"item {nn}: no \"WATCHED clip.mp4\" first line, not published" not in run.stderr:
            errs.append(f"item {nn}: refusal not reported on stderr")
    return errs


def main():
    block = runner_block()
    sh = shells()
    failures = []
    for s in sh:
        errs = check(s, block)
        tag = f"{s} (bash {version(s)})"
        if errs:
            failures += [f"{tag}: {e}" for e in errs]
        else:
            print(f"OK: agy batch sketch under {tag}: refusals not published, stale claim reclaimed, lane PID recorded")
    if not any(version(s).startswith("3.") for s in sh):
        print("NOTE: no bash 3.x given (set HEADLESS_RELAY_TEST_SHELLS); on macOS /bin/bash is 3.2")
    mutations = {
        "refusal published": ('    if ! watched "$text"; then', '    if false; then'),
        "add-dir from the batch root": ('text=$(cd "$1" && HOME=$AH AGY_CLI_DISABLE_AUTO_UPDATE=true agy_run 900 -p "$P" --no-server \\\n      --model gemini-4-neon-high --add-dir "$PWD"',
                                        'text=$(HOME=$AH AGY_CLI_DISABLE_AUTO_UPDATE=true agy_run 900 -p "$P" --no-server \\\n      --model gemini-4-neon-high --add-dir "$1"'),
        "marker anywhere": ("sed -n '/[^[:space:]]/{p;q;}'", "cat"),
        "no retry": ('|| try "$1" "$2" > "out/$2.md.tmp" || return $?', '|| return $?'),
        "lane PID not recorded": ('printf \'%s\\n\' "$2" > "inflight/$1"', ': > "inflight/$1"'),
        "failed item retried by other lanes": (' || [ "$(cat "failed/$1" 2>/dev/null)" = "$RUN" ]; then', '; then'),
        "no re-check under the claim": ('  if [ -s "out/$1.md" ] || [ "$(cat "failed/$1" 2>/dev/null)" = "$RUN" ]; then', '  if false; then'),
        "stale claim never reclaimed": ('if [ -z "$pid" ] || kill -0 "$pid" 2>/dev/null; then return 1; fi', 'return 1'),
    }
    for name, (old, new) in mutations.items():
        if block.count(old) != 1:
            failures.append(f"mutation anchor missing: {name}")
            continue
        # race mutations only show when lanes interleave: give each up to five runs
        tries = 5 if name in RACES else 1
        if not any(check(sh[0], block.replace(old, new)) for _ in range(tries)):
            failures.append(f"mutation survived: {name}")
        else:
            print(f"OK: mutation rejected: {name}")
    bash32 = [s for s in sh if version(s).startswith("3.")]
    if bash32:
        old = """me=$(exec sh -c 'echo "$PPID"')"""
        if not check(bash32[0], block.replace(old, "me=$BASHPID")):
            failures.append("mutation survived on bash 3.2: $BASHPID as the lane PID")
        else:
            print("OK: mutation rejected on bash 3.2: $BASHPID as the lane PID")
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
