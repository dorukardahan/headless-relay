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
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
BOUNDS = ["--output-format", "stream-json", "--verbose", "--max-budget-usd", "5"]
# A stream-json speaking stub: records argv/env, then either exits STUB_RC without a result event,
# sleeps (STUB_SLEEP) or answers with one result event.
STUB = """#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
Path(os.environ['ARGV_RECEIPT']).write_text(json.dumps({'argv':sys.argv[1:], 'native_model':os.environ.get('ANTHROPIC_MODEL'), 'config_dir':os.environ.get('CLAUDE_CONFIG_DIR')}))
if os.environ.get('STUB_RC'):
    sys.exit(int(os.environ['STUB_RC']))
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
                            if run.returncode or stray or run.stdout != "stub answer\n" or "cost_usd=0.01" not in run.stderr or rec.get("deadline_s") != 600 or rec.get("budget_usd") != "5" or actual.get("argv") != expected or actual.get("native_model") != env.get("ANTHROPIC_MODEL") or actual.get("config_dir") != env.get("CLAUDE_CONFIG_DIR"):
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
    # Semantic mutations must fail against the same actual-block harness.
    mutations = {
        "forced default": ('--budget "${HEADLESS_RELAY_CLAUDE_BUDGET_USD:-5}" -- "$@"', '--budget "${HEADLESS_RELAY_CLAUDE_BUDGET_USD:-5}" -- "$@" --model always-wrong'),
        "no budget cap": ('--budget "${HEADLESS_RELAY_CLAUDE_BUDGET_USD:-5}"', '--budget none'),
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
    if '"--model", "claude-opus-5-5"' not in ref or '"modelUsage"' not in ref:
        raise AssertionError("deliberate served-model capability probe was lost")
    print("OK: generic examples use tested helper; explicit capability probe retained")
    return 0


if __name__ == "__main__":
    sys.exit(main())
