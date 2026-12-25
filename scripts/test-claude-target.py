#!/usr/bin/env python3
"""Offline argv contract: execute the shipped Claude block, never a real CLI.

This verifies delegation/argument preservation, the deadline and budget-cap arguments added by
scripts/relay_run.py and its accounting line, NOT vendor settings precedence,
model availability, entitlement, or the model actually served.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
BOUNDS = ["--output-format", "stream-json", "--verbose"]  # subscription login: no default cap
# A stream-json speaking stub: records argv/env, then either exits STUB_RC without a result event,
# sleeps (STUB_SLEEP), floods stdout (STUB_FLOOD = path of `yes`) or answers with one result event.
STUB = """#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
Path(os.environ['ARGV_RECEIPT']).write_text(json.dumps({'argv':sys.argv[1:], 'native_model':os.environ.get('ANTHROPIC_MODEL'), 'config_dir':os.environ.get('CLAUDE_CONFIG_DIR'), 'effort_env':os.environ.get('CLAUDE_CODE_EFFORT_LEVEL')}))
if os.environ.get('STUB_RC'):
    sys.exit(int(os.environ['STUB_RC']))
if os.environ.get('STUB_FLOOD'):  # keep stdout readable all the time with valid stream-json events
    os.execv(os.environ['STUB_FLOOD'], ['yes', json.dumps({'type': 'system', 'subtype': 'thinking_tokens', 'estimated_tokens': 5})])
if os.environ.get('STUB_SLEEP'):
    time.sleep(float(os.environ['STUB_SLEEP']))
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'result': 'stub answer', 'total_cost_usd': 0.01,
                  'usage': {'output_tokens': 2}, 'modelUsage': {'stub-model': {'outputTokens': 2}}}), flush=True)
"""


def shipped(text):
    blocks = re.findall(r"```bash\n(.*?)\n```", text, re.S)
    helpers = [b for b in blocks if "HEADLESS_RELAY_CLAUDE_MODEL" in b]
    if len(helpers) != 1:
        raise AssertionError("expected exactly one shipped Claude selection block")
    calls = re.findall(r'^(?:claude|claude_relay) -p "your question here"[^\n]*', text, re.M)
    if len(calls) != 1:
        raise AssertionError("expected exactly one shipped baseline call")
    return helpers[0], calls[0]


def contract(text, quick=False):
    """quick=True runs a small slice (mutation checks); the full matrix runs once."""
    helper, call = shipped(text)
    failures = []
    count = 0
    # Each profile/settings state must be left to Claude, not reimplemented here.
    states = {
        "user": {"home": '{"model":"user-full[1m]"}'},
        "project": {"home": '{"model":"user"}', "project": '{"model":"project[1m]"}'},
        "local": {"home": '{"model":"user"}', "project": '{"model":"project"}', "local": '{"model":"local[1m]"}'},
        "native-env": {"home": '{"model":"user"}', "env_model": "env-full[1m]"},
        "profile-full": {"home": '{"model":"foreign-home"}', "profile": '{"model":"profile[1m]"}'},
        "profile-empty": {"home": '{"model":"foreign-home"}', "profile": "{}"},
        "profile-missing": {"home": '{"model":"foreign-home"}', "profile": None},
        "profile-malformed": {"home": '{"model":"foreign-home"}', "profile": "{bad-json"},
        "empty-model": {"home": '{"model":""}'},
        "malformed-user": {"home": "{bad-json"},
        "no-settings": {},
    }
    with tempfile.TemporaryDirectory(prefix="claude-argv-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        bin_dir = base / "bin"
        bin_dir.mkdir()
        # Resolve the active interpreter via PATH; a spaced path is invalid in a shebang.
        (bin_dir / "python3").symlink_to(sys.executable)
        stub = bin_dir / "claude"
        stub.write_text(STUB)
        stub.chmod(0o700)
        # No jq is on PATH. A poison jq in separate runs detects parser dependence.
        poison = base / "poison"
        poison.mkdir()
        (poison / "jq").write_text("#!/bin/sh\nprintf 'unexpected settings parser\\n' >&2\nexit 91\n")
        (poison / "jq").chmod(0o700)
        shells = ["/bin/sh", "/bin/bash"]
        for name, state in states.items():
            if quick and name not in ("user", "no-settings"):
                continue
            case = base / name
            home, project, profile = case / "home", case / "project", case / "profile"
            for folder in (home / ".claude", project / ".claude", profile):
                folder.mkdir(parents=True)
            for key, target in (("home", home / ".claude/settings.json"), ("project", project / ".claude/settings.json"), ("local", project / ".claude/settings.local.json"), ("profile", profile / "settings.json")):
                if state.get(key) is not None:
                    target.write_text(state[key])
            overrides = [None, "", "account-full[1m]", "opaque id [1m] ' \" $HOME; *\nsecond-line"]
            if quick:
                overrides = [None, "account-full[1m]", "opaque id [1m] two words"]
            for shell in (shells[1:] if quick else shells):
                for strict in ((True,) if quick else (False, True)):
                    for parser in ((False,) if quick else (False, True)):
                        for override in overrides:
                            env = {"HOME": str(home), "PATH": str(bin_dir) + (":" + str(poison) if parser else ""), "ARGV_RECEIPT": str(case / "argv.json"),
                                   "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0", "HEADLESS_RELAY_RECEIPT": str(case / "run.json")}
                            if "profile" in state:
                                env["CLAUDE_CONFIG_DIR"] = str(profile)
                            if "env_model" in state:
                                env["ANTHROPIC_MODEL"] = state["env_model"]
                            if override is not None:
                                env["HEADLESS_RELAY_CLAUDE_MODEL"] = override
                            receipt = Path(env["ARGV_RECEIPT"])
                            receipt.unlink(missing_ok=True)
                            run = subprocess.run([shell, "-c", ("set -eu\n" if strict else "") + helper + "\n" + call], env=env, cwd=project, capture_output=True, text=True, timeout=30)
                            expected = ["-p", "your question here"] + (["--model", override] if override else []) + BOUNDS
                            actual = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {}
                            rec = json.loads((case / "run.json").read_text(encoding="utf-8")) if (case / "run.json").exists() else {}
                            count += 1
                            stray = [l for l in run.stderr.splitlines() if not l.startswith("relay-run: ")]
                            if run.returncode or stray or run.stdout != "stub answer\n" or "est_cost_usd=0.01 (list-price estimate" not in run.stderr or rec.get("deadline_s") != 600 or rec.get("budget_usd") is not None or actual.get("effort_env") is not None or actual.get("argv") != expected or actual.get("native_model") != env.get("ANTHROPIC_MODEL") or actual.get("config_dir") != env.get("CLAUDE_CONFIG_DIR"):
                                failures.append(f"{name}/{Path(shell).name}/strict={strict}/parser={parser}/override={override!r}: rc={run.returncode}, expected={expected!r}, actual={actual!r}, stderr={run.stderr!r}")
        # Preserve caller arguments, resume selection, and native failure status.
        home = base / "no-settings/home"
        project = base / "no-settings/project"
        if "claude_relay()" in helper:
            for shell in shells:
                for override in (None, "exact-full[1m]"):
                    env = {"HOME": str(home), "PATH": str(bin_dir), "ARGV_RECEIPT": str(base / "resume.json"), "STUB_RC": "23",
                           "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0"}
                    if override:
                        env["HEADLESS_RELAY_CLAUDE_MODEL"] = override
                    command = 'claude_relay -p "follow up" --resume "session-id" --output-format json'
                    run = subprocess.run([shell, "-c", "set -eu\n" + helper + "\n" + command], env=env, cwd=project, capture_output=True, text=True, timeout=30)
                    actual = json.loads(Path(env["ARGV_RECEIPT"]).read_text(encoding="utf-8"))["argv"]
                    expected = ["-p", "follow up", "--resume", "session-id"] + (["--model", override] if override else []) + BOUNDS
                    count += 1
                    if actual != expected or run.returncode != 23:
                        failures.append(f"resume/{Path(shell).name}: expected argv={expected!r} rc=23; got argv={actual!r} rc={run.returncode}")
        # Budget and effort semantics (bash, set -eu): subscription -> no cap; metered -> $5; explicit wins.
        # Effort: native -> none; Opus override -> xhigh; HEADLESS_RELAY_CLAUDE_EFFORT wins; caller --effort wins.
        key = {"ANTHROPIC_API_KEY": "placeholder-not-a-key"}
        opus = "claude-opus-5-6"
        tail = ["--output-format", "stream-json", "--verbose"]
        semantics = [
            ("native-subscription", {}, [], ["-p", "q"] + tail, None),
            ("native-api-key", key, [], ["-p", "q"] + tail + ["--max-budget-usd", "5"], None),
            ("native-bearer", {"ANTHROPIC_AUTH_TOKEN": "placeholder"}, [], ["-p", "q"] + tail + ["--max-budget-usd", "5"], None),
            ("native-vertex", {"CLAUDE_CODE_USE_VERTEX": "1"}, [], ["-p", "q"] + tail + ["--max-budget-usd", "5"], None),
            ("billing-api", {"HEADLESS_RELAY_CLAUDE_BILLING": "api"}, [], ["-p", "q"] + tail + ["--max-budget-usd", "5"], None),
            ("explicit-subscription", {"HEADLESS_RELAY_CLAUDE_BUDGET_USD": "3"}, [], ["-p", "q"] + tail + ["--max-budget-usd", "3"], None),
            ("explicit-api-key", {**key, "HEADLESS_RELAY_CLAUDE_BUDGET_USD": "8.5"}, [], ["-p", "q"] + tail + ["--max-budget-usd", "8.5"], None),
            ("explicit-none-api-key", {**key, "HEADLESS_RELAY_CLAUDE_BUDGET_USD": "none"}, [], ["-p", "q"] + tail, None),
            ("caller-cap", key, ["--max-budget-usd", "1"], ["-p", "q", "--max-budget-usd", "1"] + tail, None),
            ("opus-xhigh", {"HEADLESS_RELAY_CLAUDE_MODEL": opus}, [], ["-p", "q", "--model", opus, "--effort", "xhigh"] + tail, "xhigh"),
            ("opus-5-5-xhigh", {"HEADLESS_RELAY_CLAUDE_MODEL": "claude-opus-5-5"}, [], ["-p", "q", "--model", "claude-opus-5-5", "--effort", "xhigh"] + tail, "xhigh"),
            ("opus-alias-xhigh", {"HEADLESS_RELAY_CLAUDE_MODEL": "opus[1m]"}, [], ["-p", "q", "--model", "opus[1m]", "--effort", "xhigh"] + tail, "xhigh"),
            ("opus-explicit", {"HEADLESS_RELAY_CLAUDE_MODEL": opus, "HEADLESS_RELAY_CLAUDE_EFFORT": "high"}, [], ["-p", "q", "--model", opus, "--effort", "high"] + tail, "high"),
            ("native-explicit", {"HEADLESS_RELAY_CLAUDE_EFFORT": "medium"}, [], ["-p", "q", "--effort", "medium"] + tail, "medium"),
            ("opus-caller-effort", {"HEADLESS_RELAY_CLAUDE_MODEL": opus}, ["--effort", "low"], ["-p", "q", "--effort", "low", "--model", opus] + tail, None),
            ("isolate-opt-in", {"HEADLESS_RELAY_CLAUDE_ISOLATE": "1"}, [], ["-p", "q"] + tail + ["--setting-sources", "", "--safe-mode"], None),
            ("isolate-off", {"HEADLESS_RELAY_CLAUDE_ISOLATE": "0"}, [], ["-p", "q"] + tail, None),
            ("sonnet-no-effort", {"HEADLESS_RELAY_CLAUDE_MODEL": "claude-sonnet-5-6"}, [], ["-p", "q", "--model", "claude-sonnet-5-6"] + tail, None),
            ("parent-effort-native", {"CLAUDE_CODE_EFFORT_LEVEL": "low"}, [], ["-p", "q"] + tail, "low"),
            ("parent-effort-caller-flag", {"CLAUDE_CODE_EFFORT_LEVEL": "low"}, ["--effort", "max"], ["-p", "q", "--effort", "max"] + tail, None),
            ("parent-effort-opus-caller-flag", {"CLAUDE_CODE_EFFORT_LEVEL": "low", "HEADLESS_RELAY_CLAUDE_MODEL": opus}, ["--effort=high"], ["-p", "q", "--effort=high", "--model", opus] + tail, None),
            ("parent-effort-opus", {"CLAUDE_CODE_EFFORT_LEVEL": "low", "HEADLESS_RELAY_CLAUDE_MODEL": opus}, [], ["-p", "q", "--model", opus, "--effort", "xhigh"] + tail, "xhigh"),
        ]
        for name, extra, args, expected, effort_env in semantics:
            receipt = base / "sem.json"
            receipt.unlink(missing_ok=True)
            env = {"HOME": str(home), "PATH": str(bin_dir), "ARGV_RECEIPT": str(receipt),
                   "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0", **extra}
            quoted = " ".join("'" + a + "'" for a in args)
            run = subprocess.run(["/bin/bash", "-c", "set -eu\n" + helper + "\nclaude_relay -p q " + quoted], env=env, cwd=project, capture_output=True, text=True, timeout=30)
            actual = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {}
            count += 1
            if run.returncode or actual.get("argv") != expected or actual.get("effort_env") != effort_env:
                failures.append(f"semantics/{name}: rc={run.returncode} expected={expected!r} effort_env={effort_env!r}; got {actual!r} stderr={run.stderr[-200:]!r}")
        # A non-Anthropic ANTHROPIC_BASE_URL: one warning naming the host only; refusal only on opt-in.
        for url, require, want_rc, want_warn in (
                ("https://gw.example.test/anthropic?token=t0", "0", 0, True),
                ("https://api.anthropic.com/", "1", 0, False),
                ("gw.example.test:8080", "1", 2, False)):
            receipt = base / "sem.json"
            receipt.unlink(missing_ok=True)
            env = {"HOME": str(home), "PATH": str(bin_dir), "ARGV_RECEIPT": str(receipt), "HEADLESS_RELAY_ROOT": str(ROOT),
                   "HEADLESS_RELAY_HEARTBEAT": "0", "ANTHROPIC_BASE_URL": url, "HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC": require}
            run = subprocess.run(["/bin/bash", "-c", "set -eu\n" + helper + "\nclaude_relay -p q"], env=env, cwd=project,
                                 capture_output=True, text=True, timeout=30)
            count += 1
            warned = run.stderr.count("ANTHROPIC_BASE_URL points at gw.example.test, not api.anthropic.com") == 1 \
                and "via=gw.example.test" in run.stderr
            if run.returncode != want_rc or warned != want_warn or "token=t0" in run.stderr \
                    or (want_rc == 2) != (not receipt.exists()) or (want_rc == 2 and "refusing" not in run.stderr):
                failures.append(f"base-url/{url}/{require}: rc={run.returncode} stderr={run.stderr[-300:]!r}")
    return count, failures


# How people with several setups commonly wrap the CLI: plain `claude` always means the default setup.
WRAPPER = 'claude() { ( unset CLAUDE_CONFIG_DIR; command claude "$@" ); }\n'


def same_setup(text):
    """The child must run in the caller's Claude Code setup, even when the shell wraps `claude`."""
    helpers = [b for b in re.findall(r"```bash\n(.*?)\n```", text, re.S) if "claude_relay() (" in b or "fable_relay() (" in b]
    if len(helpers) != 2:
        raise AssertionError("expected the shipped claude_relay and fable_relay blocks")
    failures, count = [], 0
    with tempfile.TemporaryDirectory(prefix="claude-setup-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        (base / "bin").mkdir()
        (base / "bin/python3").symlink_to(sys.executable)
        (base / "bin/cat").symlink_to(shutil.which("cat", path="/usr/bin:/bin"))
        (base / "bin/claude").write_text(STUB)
        (base / "bin/claude").chmod(0o700)
        (base / "p.md").write_text("Review it.\n")
        inside, outside = str(base / ".claude-2"), "/opt/claude setups/five"
        pick = '( export CLAUDE_CONFIG_DIR="$OTHER"; %s )'
        for shell in [s for s in ("/bin/sh", "/bin/bash", "/bin/zsh") if os.path.exists(s)]:
            # Control: the wrapper really does move a bare call out of the caller's setup.
            cases = [("bare call", "claude -p q", inside, None, None)]
            for call in ("claude_relay -p q", 'fable_relay "$HOME/p.md"'):
                name = call.split()[0]
                cases += [(name + " in a setup under home", call, inside, inside, "config_dir=~/.claude-2 "),
                          (name + " in a setup elsewhere", call, outside, outside, "config_dir=%s " % outside),
                          (name + " in the default setup", call, None, None, None),
                          (name + " with a chosen setup", pick % call, inside, outside, "config_dir=%s " % outside)]
            for name, call, parent, want, shown in cases:
                receipt, record = base / "argv.json", base / "run.json"
                receipt.unlink(missing_ok=True)
                record.unlink(missing_ok=True)
                env = {"HOME": str(base), "PATH": str(base / "bin"), "ARGV_RECEIPT": str(receipt), "OTHER": outside,
                       "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0", "HEADLESS_RELAY_RECEIPT": str(record)}
                if parent:
                    env["CLAUDE_CONFIG_DIR"] = parent
                run = subprocess.run([shell, "-c", "set -eu\n" + WRAPPER + "\n".join(helpers) + "\n" + call], env=env, cwd=base,
                                     capture_output=True, text=True, timeout=30)
                got = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {"config_dir": "did not run"}
                count += 1
                ok = run.returncode == 0 and got["config_dir"] == want
                if name != "bare call":
                    rec = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {"config_dir": "no receipt"}
                    ok = ok and rec["config_dir"] == want and (shown in run.stderr if shown else "config_dir=" not in run.stderr)
                if not ok:
                    failures.append(f"{name}/{Path(shell).name}: rc={run.returncode} want={want!r} got={got['config_dir']!r} stderr={run.stderr[-300:]!r}")
    return count, failures


def main():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    count, failures = contract(text)
    if failures:
        print(f"FAIL: {len(failures)}/{count} Claude argv cases")
        for failure in failures[:6]:
            print(failure)
        return 1
    print(f"OK: {count} shipped Claude argv cases; native selection delegated, opaque override preserved")
    count, failures = same_setup(text)
    if failures:
        print(f"FAIL: {len(failures)}/{count} same-setup cases")
        for failure in failures[:6]:
            print(failure)
        return 1
    print(f"OK: {count} same-setup cases; a shell function named claude cannot move the child to another setup")
    for start in ("claude_relay() (\n", "fable_relay() (\n"):
        if text.count(start) != 1:
            raise AssertionError("mutation anchor missing or ambiguous: " + start.strip())
        if not same_setup(text.replace(start, start + "  unset CLAUDE_CONFIG_DIR\n"))[1]:
            raise AssertionError("mutation survived: setup dropped in " + start.strip())
    print("OK: mutation rejected: setup dropped in claude_relay / fable_relay")
    helper, _ = shipped(text)
    with tempfile.TemporaryDirectory(prefix="claude-deadline-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        (base / "bin").mkdir()
        (base / "bin/python3").symlink_to(sys.executable)
        (base / "bin/claude").write_text(STUB)
        (base / "bin/claude").chmod(0o700)
        for shell in ("/bin/sh", "/bin/bash"):
            env = {"HOME": str(base), "PATH": str(base / "bin"), "ARGV_RECEIPT": str(base / "a.json"), "STUB_SLEEP": "30",
                   "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0", "HEADLESS_RELAY_CLAUDE_TIMEOUT": "1"}
            started = time.monotonic()
            run = subprocess.run([shell, "-c", "set -eu\n" + helper + '\nclaude_relay -p "q"'], env=env, cwd=base, capture_output=True, text=True, timeout=20)
            took = time.monotonic() - started
            if run.returncode != 124 or took > 6 or run.stdout or "stopped at the 1s deadline" not in run.stderr:
                raise AssertionError(f"claude_relay deadline/{shell}: rc={run.returncode} took={took:.1f}s stderr={run.stderr!r}")
    print("OK: claude_relay deadline returns 124 and prints no answer (sh/bash)")
    # A lane that keeps stdout readable must still stop at the deadline (not run on to the capture
    # limit). stream-json passthrough plus one CPU makes the stub refill the pipe faster than the
    # runner reads it, as on a busy host; before the fix this ran 9-13 s and often returned 1.
    yes = shutil.which("yes", path="/usr/bin:/bin")
    if yes is None:
        raise AssertionError("yes not found in /usr/bin or /bin")
    with tempfile.TemporaryDirectory(prefix="claude-flood-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        (base / "bin").mkdir()
        (base / "bin/python3").symlink_to(sys.executable)
        (base / "bin/claude").write_text(STUB)
        (base / "bin/claude").chmod(0o700)
        pin = None
        if hasattr(os, "sched_setaffinity"):
            cpu = min(os.sched_getaffinity(0))
            pin = lambda: os.sched_setaffinity(0, {cpu})
        env = {"HOME": str(base), "PATH": str(base / "bin"), "ARGV_RECEIPT": str(base / "a.json"), "STUB_FLOOD": yes,
               "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0", "HEADLESS_RELAY_CLAUDE_TIMEOUT": "1"}
        started = time.monotonic()
        run = subprocess.run(["/bin/sh", "-c", "set -eu\n" + helper + '\nclaude_relay -p "q" --output-format stream-json --verbose'], env=env,
                             cwd=base, capture_output=True, text=True, timeout=60, preexec_fn=pin)
        took = time.monotonic() - started
        if run.returncode != 124 or took > 4 or "stopped at the 1s deadline" not in run.stderr:
            raise AssertionError(f"claude_relay deadline with busy stdout: rc={run.returncode} took={took:.1f}s stderr={run.stderr[-300:]!r}")
    print(f"OK: claude_relay deadline holds while stdout stays busy (124 in {took:.1f}s)")
    # Semantic mutations must fail against the same actual-block harness.
    mutations = {
        "forced default": ('"$bo" "$bv" $iso -- "$@"', '"$bo" "$bv" $iso -- "$@" --model always-wrong'),
        "cap on subscription": ('  bo=--default-budget bv=5\n  if [ -n "${HEADLESS_RELAY_CLAUDE_BUDGET_USD', '  bo=--budget bv=5\n  if [ -n "${HEADLESS_RELAY_CLAUDE_BUDGET_USD'),
        "no default cap with api key": ('  bo=--default-budget bv=5\n  if [ -n "${HEADLESS_RELAY_CLAUDE_BUDGET_USD', '  bo=--budget bv=none\n  if [ -n "${HEADLESS_RELAY_CLAUDE_BUDGET_USD'),
        "explicit budget ignored": ('then bo=--budget bv=$HEADLESS_RELAY_CLAUDE_BUDGET_USD; fi', 'then :; fi'),
        "opus not xhigh": ('*opus*) e=xhigh ;;', '*opus*) e=high ;;'),
        "effort on native selection": ('  e=${HEADLESS_RELAY_CLAUDE_EFFORT:-}\n', '  e=${HEADLESS_RELAY_CLAUDE_EFFORT:-medium}\n'),
        "caller effort ignored": ('--effort|--effort=*) e=; unset CLAUDE_CODE_EFFORT_LEVEL ;;', '--effort|--effort=*) unset CLAUDE_CODE_EFFORT_LEVEL ;;'),
        "parent effort env beats caller flag": ('--effort|--effort=*) e=; unset CLAUDE_CODE_EFFORT_LEVEL ;;', '--effort|--effort=*) e= ;;'),
        "no deadline": ('--deadline "${HEADLESS_RELAY_CLAUDE_TIMEOUT:-600}"', '--deadline 999999'),
        "lost override": ('--model "$HEADLESS_RELAY_CLAUDE_MODEL"', '--model always-wrong'),
        "split override": ('--model "$HEADLESS_RELAY_CLAUDE_MODEL"', '--model $HEADLESS_RELAY_CLAUDE_MODEL'),
    }
    for name, (old, new) in mutations.items():
        if text.count(old) != 1:
            raise AssertionError(f"mutation anchor missing or ambiguous: {name}")
        _, broken = contract(text.replace(old, new), quick=True)
        if not broken:
            raise AssertionError(f"mutation survived: {name}")
        print(f"OK: mutation rejected: {name}")
    # Generic examples use the tested helper; the deliberate capability probe stays explicit.
    ref = (ROOT / "references/cli-reference.md").read_text(encoding="utf-8")
    for name, doc in (("SKILL.md", text), ("references/cli-reference.md", ref)):
        if re.search(r'^\s*(?:result=\$\(|sid=\$\()?claude -p ', doc, re.M):
            raise AssertionError(f"untested generic raw Claude call in {name}")
    routing = (ROOT / "references/role-routing.md").read_text(encoding="utf-8")
    if "| `claude` | Anthropic | `claude_relay " not in routing or re.search(r"\| `claude (?:-p|--print) ", routing):
        raise AssertionError("role-routing.md must route the Claude lane through claude_relay")
    if '"--model", "claude-opus-5-6"' not in ref or '"modelUsage"' not in ref:
        raise AssertionError("deliberate served-model capability probe was lost")
    print("OK: generic examples use tested helper; explicit capability probe retained")
    return 0


if __name__ == "__main__":
    sys.exit(main())
