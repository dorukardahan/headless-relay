#!/usr/bin/env python3
"""Offline contract for the shipped fable_relay / fable_relay_deep helpers: execute the SKILL.md
block with a `claude` stub that speaks stream-json, never a real CLI. It checks the council and
deep modes (model, effort, the ultrathink keyword, deadline, budget cap, isolation flags), the
effort environment variable, overrides, passthrough, the deadline kill and the budget-cap exit;
not the model actually served.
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
SHELLS = ["/bin/sh", "/bin/bash"]
ISO = ["--setting-sources", "", "--safe-mode"]

STUB = """#!/usr/bin/env python3
import json, os, subprocess, sys, time
from pathlib import Path
Path(os.environ["ARGV_RECEIPT"]).write_text(json.dumps({"argv": sys.argv[1:], "effort_env": os.environ.get("CLAUDE_CODE_EFFORT_LEVEL")}))
mode = os.environ.get("STUB_MODE", "ok")
if mode == "rc":
    sys.exit(int(os.environ["STUB_RC"]))
def ev(d):
    print(json.dumps(d), flush=True)
ev({"type": "system", "subtype": "init", "model": "stub"})
if mode == "hang":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    Path(os.environ["GRANDCHILD"]).write_text(str(child.pid))
    for i in range(1, 600):
        ev({"type": "system", "subtype": "thinking_tokens", "estimated_tokens": 100 * i})
        time.sleep(0.1)
ev({"type": "assistant", "message": {"content": [{"type": "text", "text": "stub answer"}]}})
if mode == "cap":
    ev({"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "result": "", "total_cost_usd": 2.5,
        "usage": {"output_tokens": 0}, "modelUsage": {"claude-fable-5-2": {"outputTokens": 9}}, "errors": ["Reached maximum budget"]})
    sys.exit(1)
ev({"type": "result", "subtype": "success", "is_error": False, "result": "stub answer", "total_cost_usd": 0.2,
    "usage": {"output_tokens": 9}, "modelUsage": {"claude-fable-5-2": {"outputTokens": 9}}})
"""


def shipped(text):
    blocks = [b for b in re.findall(r"```bash\n(.*?)\n```", text, re.S) if "fable_relay() (" in b]
    if len(blocks) != 1:
        raise AssertionError("expected exactly one shipped fable_relay block")
    return blocks[0]


def tail(model, effort, prompt, budget, iso=True, extra=()):
    cap = ["--max-budget-usd", budget] if budget else []
    return ["--model", model, "--effort", effort, "-p", prompt, *extra,
            "--output-format", "stream-json", "--verbose"] + cap + (ISO if iso else [])


KEY = {"ANTHROPIC_API_KEY": "placeholder-not-a-key"}


def cases():
    # name, prompt text (None = missing file), env, call, args, expected argv, effort env, rc, deadline, budget
    plain = "Review the plan below.\n\nStep 1."
    f = "claude-fable-5-2"
    o = "claude-opus-5-5"
    yield "council-default", plain, {}, "fable_relay", [], tail(f, "high", plain, None), "high", 0, 600, None
    yield "council-keyword-kept", "Review it. ultrathink", {}, "fable_relay", [], tail(f, "high", "Review it. ultrathink", None), "high", 0, 600, None
    yield "council-ultrathink-opt-in", plain, {"HEADLESS_RELAY_FABLE_ULTRATHINK": "1"}, "fable_relay", [], tail(f, "high", "ultrathink\n" + plain, None), "high", 0, 600, None
    yield "council-xhigh-opt-in", plain, {"HEADLESS_RELAY_FABLE_EFFORT": "xhigh"}, "fable_relay", [], tail(f, "xhigh", plain, None), "xhigh", 0, 600, None
    yield "deep-helper", plain, {}, "fable_relay_deep", [], tail(f, "max", "ultrathink\n" + plain, None), "max", 0, 1200, None
    yield "deep-env", plain, {"HEADLESS_RELAY_FABLE_EFFORT": "max"}, "fable_relay", [], tail(f, "max", "ultrathink\n" + plain, None), "max", 0, 1200, None
    yield "deep-already-first", "ultrathink\nReview it.", {}, "fable_relay_deep", [], tail(f, "max", "ultrathink\nReview it.", None), "max", 0, 1200, None
    yield "deep-prefix-word", "ultrathinking is not the keyword", {}, "fable_relay_deep", [], tail(f, "max", "ultrathink\nultrathinking is not the keyword", None), "max", 0, 1200, None
    # budget: subscription (no metered env) -> no cap; API key -> default cap; explicit value always wins
    yield "api-key-council-cap", plain, KEY, "fable_relay", [], tail(f, "high", plain, "2"), "high", 0, 600, "2"
    yield "api-key-deep-cap", plain, KEY, "fable_relay_deep", [], tail(f, "max", "ultrathink\n" + plain, "5"), "max", 0, 1200, "5"
    yield "auth-token-cap", plain, {"ANTHROPIC_AUTH_TOKEN": "placeholder"}, "fable_relay", [], tail(f, "high", plain, "2"), "high", 0, 600, "2"
    yield "bedrock-cap", plain, {"CLAUDE_CODE_USE_BEDROCK": "1"}, "fable_relay", [], tail(f, "high", plain, "2"), "high", 0, 600, "2"
    yield "billing-api-cap", plain, {"HEADLESS_RELAY_CLAUDE_BILLING": "api"}, "fable_relay", [], tail(f, "high", plain, "2"), "high", 0, 600, "2"
    yield "billing-subscription-wins", plain, {**KEY, "HEADLESS_RELAY_CLAUDE_BILLING": "subscription"}, "fable_relay", [], tail(f, "high", plain, None), "high", 0, 600, None
    yield "explicit-on-subscription", plain, {"HEADLESS_RELAY_FABLE_BUDGET_USD": "0.75"}, "fable_relay", [], tail(f, "high", plain, "0.75"), "high", 0, 600, "0.75"
    yield "explicit-with-api-key", plain, {**KEY, "HEADLESS_RELAY_FABLE_BUDGET_USD": "7"}, "fable_relay", [], tail(f, "high", plain, "7"), "high", 0, 600, "7"
    yield "explicit-none-with-api-key", plain, {**KEY, "HEADLESS_RELAY_FABLE_BUDGET_USD": "none"}, "fable_relay", [], tail(f, "high", plain, None), "high", 0, 600, None
    yield "deep-explicit", plain, {"HEADLESS_RELAY_FABLE_DEEP_TIMEOUT": "45", "HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD": "9"}, "fable_relay_deep", [], tail(f, "max", "ultrathink\n" + plain, "9"), "max", 0, 45, "9"
    yield "caller-budget-wins", plain, KEY, "fable_relay", ["--max-budget-usd", "1"], ["--model", f, "--effort", "high", "-p", plain, "--max-budget-usd", "1", "--output-format", "stream-json", "--verbose"] + ISO, "high", 0, 600, "1"
    # model-aware effort
    yield "opus-xhigh", plain, {"HEADLESS_RELAY_FABLE_MODEL": o}, "fable_relay", [], tail(o, "xhigh", plain, None), "xhigh", 0, 600, None
    yield "opus-1m-xhigh", plain, {"HEADLESS_RELAY_FABLE_MODEL": o + "[1m]"}, "fable_relay", [], tail(o + "[1m]", "xhigh", plain, None), "xhigh", 0, 600, None
    yield "opus-explicit-effort", plain, {"HEADLESS_RELAY_FABLE_MODEL": o, "HEADLESS_RELAY_FABLE_EFFORT": "high"}, "fable_relay", [], tail(o, "high", plain, None), "high", 0, 600, None
    yield "opus-deep", plain, {"HEADLESS_RELAY_FABLE_MODEL": o}, "fable_relay_deep", [], tail(o, "max", "ultrathink\n" + plain, None), "max", 0, 1200, None
    yield "passthrough", plain, {}, "fable_relay", ["--tools", "", "--strict-mcp-config"], tail(f, "high", plain, None, extra=["--tools", "", "--strict-mcp-config"]), "high", 0, 600, None
    yield "json-output", plain, {}, "fable_relay", ["--output-format", "json"], tail(f, "high", plain, None), "high", 0, 600, None
    yield "parent-effort-low", plain, {"CLAUDE_CODE_EFFORT_LEVEL": "low"}, "fable_relay", [], tail(f, "high", plain, None), "high", 0, 600, None
    yield "overrides", plain, {"HEADLESS_RELAY_FABLE_MODEL": "claude-fable-5-2[1m]", "HEADLESS_RELAY_FABLE_EFFORT": "xhigh"}, "fable_relay", [], tail("claude-fable-5-2[1m]", "xhigh", plain, None), "xhigh", 0, 600, None
    yield "timeout-env", plain, {"HEADLESS_RELAY_FABLE_TIMEOUT": "90"}, "fable_relay", [], tail(f, "high", plain, None), "high", 0, 90, None
    yield "no-isolation", plain, {"HEADLESS_RELAY_CLAUDE_ISOLATE": "0"}, "fable_relay", [], tail(f, "high", plain, None, iso=False), "high", 0, 600, None
    yield "exit-status", plain, {"STUB_MODE": "rc", "STUB_RC": "23"}, "fable_relay", [], tail(f, "high", plain, None), "high", 23, 600, None
    yield "bad-billing", plain, {"HEADLESS_RELAY_CLAUDE_BILLING": "maybe"}, "fable_relay", [], None, None, 2, None, None
    yield "missing-file", None, {}, "fable_relay", [], None, None, 2, None, None
    yield "missing-root", plain, {"HEADLESS_RELAY_ROOT": ""}, "fable_relay", [], None, None, 2, None, None


def run_helper(helper, shell, strict, env, call, args, cwd, timeout=20):
    quoted = " ".join("'" + a.replace("'", "'\\''") + "'" for a in args)
    script = ("set -eu\n" if strict else "") + helper + "\n" + call + " " + quoted + "\n"
    return subprocess.run([shell, "-c", script], env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def setup(base):
    bin_dir = base / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(sys.executable)
    (bin_dir / "claude").write_text(STUB)
    (bin_dir / "claude").chmod(0o700)
    return bin_dir


def contract(helper, quick=False):
    failures, count = [], 0
    with tempfile.TemporaryDirectory(prefix="fable-argv-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        bin_dir = setup(base)
        modes = [("/bin/bash", True)] if quick else [(s, m) for s in SHELLS for m in (False, True)]
        for name, prompt, extra_env, call, args, want_argv, want_env, want_rc, want_deadline, want_budget in cases():
            pf = base / f"{name}.md"
            if prompt is not None:
                pf.write_text(prompt + "\n")
            for shell, strict in modes:
                receipt, run_receipt = base / "argv.json", base / "run.json"
                receipt.unlink(missing_ok=True)
                run_receipt.unlink(missing_ok=True)
                env = {"HOME": str(base), "PATH": str(bin_dir) + ":/usr/bin:/bin", "ARGV_RECEIPT": str(receipt),
                       "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_HEARTBEAT": "0",
                       "HEADLESS_RELAY_RECEIPT": str(run_receipt), **extra_env}  # no inherited credentials
                run = run_helper(helper, shell, strict, env, call, [str(pf)] + args, base)
                got = json.loads(receipt.read_text()) if receipt.exists() else None
                count += 1
                tag = f"{name}/{Path(shell).name}/strict={strict}"
                if run.returncode != want_rc:
                    failures.append(f"{tag}: rc {run.returncode} != {want_rc}; stderr={run.stderr[-300:]!r}")
                elif want_argv is None:
                    if got is not None:
                        failures.append(f"{tag}: claude ran despite a usage error")
                elif got is None or got["argv"] != want_argv or got["effort_env"] != want_env:
                    failures.append(f"{tag}: expected argv={want_argv!r} env={want_env!r}; got {got!r}")
                elif want_rc == 0:
                    rec = json.loads(run_receipt.read_text()) if run_receipt.exists() else {}
                    if rec.get("deadline_s") != want_deadline or rec.get("budget_usd") != want_budget:
                        failures.append(f"{tag}: deadline/budget {rec.get('deadline_s')}/{rec.get('budget_usd')} != {want_deadline}/{want_budget}")
                    elif name == "json-output":
                        try:
                            parsed = json.loads(run.stdout)
                        except ValueError:
                            parsed = {}
                        if not isinstance(parsed, dict) or parsed.get("result") != "stub answer":
                            failures.append(f"{tag}: json output lost the result object: {run.stdout!r}")
                    elif run.stdout != "stub answer\n":
                        failures.append(f"{tag}: stdout {run.stdout!r}")
                    elif "served=claude-fable-5-2(9)" not in run.stderr or "est_cost_usd=0.2 (list-price estimate" not in run.stderr:
                        failures.append(f"{tag}: accounting line missing: {run.stderr!r}")
                    elif name == "council-keyword-kept" and "contains 'ultrathink'" not in run.stderr:
                        failures.append(f"{tag}: no warning for a council prompt that contains ultrathink")
    return count, failures


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(stat) and not stat.startswith("Z")


def runtime_checks(helper):
    """Deadline kills the whole group (124), the budget cap is reported (4), heartbeat, size warning."""
    with tempfile.TemporaryDirectory(prefix="fable-run-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        bin_dir = setup(base)
        pf = base / "p.md"
        pf.write_text("Review it.\n")
        env = {"HOME": str(base), "PATH": str(bin_dir) + ":/usr/bin:/bin", "ARGV_RECEIPT": str(base / "argv.json"),
               "HEADLESS_RELAY_ROOT": str(ROOT), "HEADLESS_RELAY_RECEIPT": str(base / "run.json")}
        for shell in SHELLS:
            gc = base / "grandchild"
            gc.unlink(missing_ok=True)
            start = time.monotonic()
            run = run_helper(helper, shell, True, {**env, "STUB_MODE": "hang", "GRANDCHILD": str(gc),
                                                   "HEADLESS_RELAY_FABLE_TIMEOUT": "2", "HEADLESS_RELAY_HEARTBEAT": "1"},
                             "fable_relay", [str(pf)], base, timeout=30)
            took = time.monotonic() - start
            assert run.returncode == 124, (shell, run.returncode, run.stderr)
            assert took < 8, f"deadline took {took:.1f}s"
            assert run.stdout == "", run.stdout
            assert "stopped at the 2s deadline" in run.stderr and "thinking ~" in run.stderr, run.stderr
            pid = int(gc.read_text())
            time.sleep(0.3)
            assert not alive(pid), f"grandchild {pid} survived the deadline"
            rec = json.loads((base / "run.json").read_text())
            assert rec["stop"] == "deadline" and rec["status"] == 124 and rec["est_cost_usd"] is None, rec
            print(f"OK: deadline {Path(shell).name}: exit 124 in {took:.1f}s, grandchild killed, heartbeat shown")
            run = run_helper(helper, shell, True, {**env, **KEY, "STUB_MODE": "cap", "HEADLESS_RELAY_HEARTBEAT": "0"},
                             "fable_relay", [str(pf)], base)
            assert run.returncode == 4, (run.returncode, run.stderr)
            assert run.stdout == "stub answer\n", run.stdout
            assert "stopped on the budget cap (--max-budget-usd 2)" in run.stderr and "stop=budget_cap" in run.stderr, run.stderr
            assert json.loads((base / "run.json").read_text())["stop"] == "budget_cap"
            print(f"OK: budget cap {Path(shell).name}: exit 4, answer kept, cap named on stderr")
            # ANTHROPIC_BASE_URL: warn and name only the host for a non-Anthropic endpoint; never print
            # the rest of the URL; refuse only on opt-in; stay quiet for api.anthropic.com.
            third = "https://user:not-a-secret@llm-gateway.example.test:8443/api/anthropic?key=abc"
            run = run_helper(helper, shell, True, {**env, "ANTHROPIC_BASE_URL": third, "HEADLESS_RELAY_HEARTBEAT": "0"},
                             "fable_relay", [str(pf)], base)
            assert run.returncode == 0 and run.stdout == "stub answer\n", (run.returncode, run.stderr)
            assert run.stderr.count("ANTHROPIC_BASE_URL points at llm-gateway.example.test, not api.anthropic.com") == 1, run.stderr
            assert "cannot prove the provider" in run.stderr and "via=llm-gateway.example.test" in run.stderr, run.stderr
            assert "not-a-secret" not in run.stderr and "key=abc" not in run.stderr and "/api/anthropic" not in run.stderr, run.stderr
            assert json.loads((base / "run.json").read_text())["base_url_host"] == "llm-gateway.example.test"
            for ok_url in ("https://api.anthropic.com", "https://API.anthropic.com./v1"):
                run = run_helper(helper, shell, True, {**env, "ANTHROPIC_BASE_URL": ok_url, "HEADLESS_RELAY_HEARTBEAT": "0",
                                 "HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC": "1"}, "fable_relay", [str(pf)], base)
                assert run.returncode == 0 and "ANTHROPIC_BASE_URL" not in run.stderr and "via=" not in run.stderr, run.stderr
            (base / "argv.json").unlink(missing_ok=True)
            run = run_helper(helper, shell, True, {**env, "ANTHROPIC_BASE_URL": third, "HEADLESS_RELAY_HEARTBEAT": "0",
                             "HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC": "1"}, "fable_relay", [str(pf)], base)
            assert run.returncode == 2 and run.stdout == "" and "refusing" in run.stderr, (run.returncode, run.stderr)
            assert not (base / "argv.json").exists(), "claude ran although the endpoint was refused"
            print(f"OK: base URL {Path(shell).name}: host named once, URL not leaked, refusal only on opt-in")
        big = base / "big.md"
        big.write_text("x" * 6000 + "\n")
        run = run_helper(helper, "/bin/bash", True, {**env, "HEADLESS_RELAY_HEARTBEAT": "0"}, "fable_relay_deep", [str(big)], base)
        assert run.returncode == 0 and "narrow follow-ups under about 5 KB" in run.stderr, run.stderr
        print("OK: deep mode warns on a prompt over 5 KB")


def main():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    helper = shipped(text)
    count, failures = contract(helper)
    if failures:
        print(f"FAIL: {len(failures)}/{count} fable_relay cases")
        for f in failures[:8]:
            print(f)
        return 1
    print(f"OK: {count} fable_relay cases (sh/bash, plain and set -eu)")
    runtime_checks(helper)
    mutations = {
        "council default max": ("*) e=${HEADLESS_RELAY_FABLE_EFFORT:-high} ;;", "*) e=${HEADLESS_RELAY_FABLE_EFFORT:-max} ;;"),
        "opus not xhigh": ("*opus*) e=${HEADLESS_RELAY_FABLE_EFFORT:-xhigh} ;;", "*opus*) e=${HEADLESS_RELAY_FABLE_EFFORT:-high} ;;"),
        "opus effort not overridable": ("*opus*) e=${HEADLESS_RELAY_FABLE_EFFORT:-xhigh} ;;", "*opus*) e=xhigh ;;"),
        "cap on subscription": ("    bo=--default-budget bv=2\n", "    bo=--budget bv=2\n"),
        "no default cap with api key": ("    bo=--default-budget bv=2\n", "    bo=--budget bv=none\n"),
        "explicit budget ignored": ('then bo=--budget bv=$HEADLESS_RELAY_FABLE_BUDGET_USD; fi', 'then :; fi'),
        "no ultrathink in deep mode": ('      *) p="ultrathink\n$p" ;;', "      *) ;;"),
        "ultrathink always": ('if [ "$e" = max ] || [ "${HEADLESS_RELAY_FABLE_ULTRATHINK:-0}" = 1 ]; then', "if true; then"),
        "no effort env": ("  export CLAUDE_CODE_EFFORT_LEVEL\n", "  unset CLAUDE_CODE_EFFORT_LEVEL\n"),
        "no effort flag": (' --effort "$e"', ""),
        "wrong default model": ("claude-fable-5-2}", "claude-fable-5-1}"),
        "args dropped": ('-p "$p" "$@"', '-p "$p"'),
        "no deadline": ('--deadline "$t"', "--deadline 999999"),
        "no isolation": ("  iso=--isolate\n", "  iso=\n"),
    }
    for name, (old, new) in mutations.items():
        if helper.count(old) != 1:
            raise AssertionError(f"mutation anchor missing or ambiguous: {name}")
        _, broken = contract(helper.replace(old, new), quick=True)
        if not broken:
            raise AssertionError(f"mutation survived: {name}")
        print(f"OK: mutation rejected: {name}")
    ref = (ROOT / "references/reprompter-relay.md").read_text(encoding="utf-8")
    if "Fable 5.2" not in ref or "fable_relay_deep" not in ref or "Answer in English" not in ref:
        raise AssertionError("reprompter-relay.md lost the Fable 5.2 rules (deep mode, pinned answer language)")
    print("OK: reprompter rules for the Fable 5.2 lane are documented")
    return 0


if __name__ == "__main__":
    sys.exit(main())
