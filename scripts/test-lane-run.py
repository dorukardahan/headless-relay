#!/usr/bin/env python3
"""Offline contract for the shipped lane_run and glm_answer helpers (and so scripts/relay_run.py):
execute the SKILL.md block with stub CLIs, never a real one. It checks the deadline (124, the
whole process group killed), the empty-output rule (exit 0 with blank output is 3), status
passthrough, --stdin, and the single GLM fallback from opencode to zcode.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
SHELLS = ["/bin/sh", "/bin/bash"]

# One stub serves every name: its behaviour comes from <NAME>_MODE, and it logs each call.
STUB = """#!/usr/bin/env python3
import os, subprocess, sys, time
name = os.path.basename(sys.argv[0]).upper()
with open(os.environ["CALL_LOG"], "a") as log:
    log.write(name.lower() + " " + " ".join(sys.argv[1:]) + "\\n")
cwd, up, git = os.getcwd(), os.getcwd(), False
while True:
    git = git or os.path.exists(os.path.join(up, ".git"))
    if os.path.dirname(up) == up:
        break
    up = os.path.dirname(up)
with open(os.environ["CALL_LOG"] + ".cwd", "a") as log:
    log.write("%s %s %d %d\\n" % (name.lower(), cwd, len(os.listdir(cwd)), git))
mode = os.environ.get(name + "_MODE", "answer")
data = sys.stdin.read()
if mode == "answer":
    print(name.lower() + " answer: " + (data.strip() or sys.argv[-1]))
elif mode == "empty":
    print("   ")
elif mode == "hang":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    open(os.environ["GRANDCHILD"], "w").write(str(child.pid))
    print("partial", flush=True)
    time.sleep(60)
elif mode.startswith("rc"):
    print("diagnostic output")
    sys.exit(int(mode[2:]))
"""


def shipped(text):
    blocks = [b for b in re.findall(r"```bash\n(.*?)\n```", text, re.S) if "lane_run() (" in b]
    if len(blocks) != 1 or "glm_answer() (" not in blocks[0]:
        raise AssertionError("expected exactly one shipped lane_run/glm_answer block")
    return blocks[0]


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(stat) and not stat.startswith("Z")


class Harness:
    def __init__(self, helper, base, names=("opencode", "zcode", "codex")):
        self.helper, self.base = helper, base
        self.bin = base / "bin"
        self.bin.mkdir(exist_ok=True)
        for tool in ("python3",):
            if not (self.bin / tool).exists():
                (self.bin / tool).symlink_to(sys.executable)
        for name in ("opencode", "zcode", "codex"):
            target = self.bin / name
            target.unlink(missing_ok=True)
            if name in names:
                target.write_text(STUB)
                target.chmod(0o700)
        self.prompt = base / "brief.md"
        self.prompt.write_text("review this\n")

    def run(self, shell, call, env=None, timeout=30):
        log = self.base / "calls.log"
        log.unlink(missing_ok=True)
        Path(str(log) + ".cwd").unlink(missing_ok=True)
        full = {"HOME": str(self.base), "PATH": str(self.bin) + ":/usr/bin:/bin", "CALL_LOG": str(log),
                "GRANDCHILD": str(self.base / "grandchild"), "HEADLESS_RELAY_ROOT": str(ROOT),
                "HEADLESS_RELAY_HEARTBEAT": "0", **(env or {})}
        start = time.monotonic()
        run = subprocess.run([shell, "-c", "set -eu\n" + self.helper + "\n" + call], env=full, cwd=self.base,
                             capture_output=True, text=True, timeout=timeout)
        calls = log.read_text().splitlines() if log.exists() else []
        cwd_log = Path(str(log) + ".cwd")
        self.cwds = [l.split(" ") for l in cwd_log.read_text().splitlines()] if cwd_log.exists() else []
        return run, calls, time.monotonic() - start


def contract(helper, quick=False):
    failures = []
    shells = SHELLS[1:] if quick else SHELLS
    with tempfile.TemporaryDirectory(prefix="lane-run-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp).resolve()   # the zcode stub records os.getcwd(), a real path (macOS /var -> /private/var)
        h = Harness(helper, base)
        g = 'glm_answer "$PWD/brief.md"'
        checks = [
            # name, call, env, rc, stdout check, calls check
            ("answer", "lane_run 10 codex exec hello", {}, 0, lambda o: o == "codex answer: hello\n", lambda c: c == ["codex exec hello"]),
            ("stdin", 'lane_run 10 --stdin "$PWD/brief.md" codex exec', {}, 0, lambda o: o == "codex answer: review this\n", None),
            ("empty-is-failure", "lane_run 10 codex exec", {"CODEX_MODE": "empty"}, 3, lambda o: o == "", None),
            ("status-kept", "lane_run 10 codex exec", {"CODEX_MODE": "rc7"}, 7, lambda o: o == "", None),
            ("missing-command", "lane_run 10 no-such-cli", {}, 127, lambda o: o == "", None),
            ("bad-deadline", "lane_run soon codex exec", {}, 2, lambda o: o == "", lambda c: c == []),
            ("glm-opencode", g, {}, 0, lambda o: o.startswith("opencode answer: review this"), lambda c: len(c) == 1 and c[0].startswith("opencode run")),
            ("glm-empty-fallback", g, {"OPENCODE_MODE": "empty"}, 0, lambda o: o == "zcode answer: review this\n",
             lambda c: len(c) == 2 and c[0].startswith("opencode run") and c[1] == "zcode --mode plan --prompt review this"),
            ("glm-error-fallback", g, {"OPENCODE_MODE": "rc1"}, 0, lambda o: o.startswith("zcode answer"), lambda c: len(c) == 2),
            ("glm-deadline-fallback", g, {"OPENCODE_MODE": "hang", "HEADLESS_RELAY_GLM_TIMEOUT": "2"}, 0,
             lambda o: o.startswith("zcode answer"), lambda c: len(c) == 2),
            ("glm-fallback-once", g, {"OPENCODE_MODE": "empty", "ZCODE_MODE": "empty"}, 3, lambda o: o == "", lambda c: len(c) == 2),
            ("glm-fallback-error", g, {"OPENCODE_MODE": "empty", "ZCODE_MODE": "rc9"}, 9, lambda o: o == "", lambda c: len(c) == 2),
            ("glm-missing-file", 'glm_answer "$PWD/none.md"', {}, 2, lambda o: o == "", lambda c: c == []),
        ]
        for shell in shells:
            for name, call, env, want_rc, out_ok, calls_ok in checks:
                run, calls, _ = h.run(shell, call, env)
                tag = f"{name}/{Path(shell).name}"
                if run.returncode != want_rc or not out_ok(run.stdout) or (calls_ok and not calls_ok(calls)):
                    failures.append(f"{tag}: rc={run.returncode} (want {want_rc}) stdout={run.stdout!r} calls={calls!r} stderr={run.stderr[-300:]!r}")
                elif name == "empty-is-failure" and "empty answer" not in run.stderr:
                    failures.append(f"{tag}: no empty-answer diagnostic: {run.stderr!r}")
                elif name.startswith("glm-") and "fallback" in name and "falling back once to zcode" not in run.stderr:
                    failures.append(f"{tag}: fallback not announced: {run.stderr!r}")
                elif name.startswith("glm-") and "fallback" in name and "GLM-5.3" not in run.stderr:
                    failures.append(f"{tag}: fallback does not name the model ZCode serves: {run.stderr!r}")
                elif name.startswith("glm-") and "fallback" in name:
                    z = [w for w in h.cwds if w[0] == "zcode"]
                    if len(z) != 1 or z[0][1] == str(base) or z[0][2] != "0" or z[0][3] != "0" or os.path.exists(z[0][1]):
                        failures.append(f"{tag}: zcode must run in a fresh empty non-git temp dir that is removed afterwards; got {z!r}")
        # Without opencode, glm_answer goes straight to zcode.
        h2 = Harness(helper, base / "zonly", names=("zcode",)) if (base / "zonly").mkdir() is None else None
        run, calls, _ = h2.run("/bin/bash", 'glm_answer "$PWD/brief.md"')
        if run.returncode != 0 or calls != ["zcode --mode plan --prompt review this"] or "opencode not found" not in run.stderr:
            failures.append(f"zcode-only: rc={run.returncode} calls={calls!r} stderr={run.stderr!r}")
    return failures


def deadline_checks(helper):
    with tempfile.TemporaryDirectory(prefix="lane-deadline-", dir=os.environ.get("TMPDIR")) as tmp:
        base = Path(tmp)
        h = Harness(helper, base)
        for shell in SHELLS:
            run, _, took = h.run(shell, "lane_run 2 codex exec", {"CODEX_MODE": "hang"})
            assert run.returncode == 124, (run.returncode, run.stderr)
            assert took < 8, f"deadline took {took:.1f}s"
            assert run.stdout == "", f"a timed-out lane printed {run.stdout!r}"
            assert "stopped at the 2s deadline" in run.stderr, run.stderr
            pid = int((base / "grandchild").read_text())
            time.sleep(0.3)
            assert not alive(pid), f"grandchild {pid} survived the deadline"
            print(f"OK: lane_run deadline {Path(shell).name}: exit 124 in {took:.1f}s, process group killed")


def main():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    helper = shipped(text)
    failures = contract(helper)
    if failures:
        print(f"FAIL: {len(failures)} lane_run/glm_answer cases")
        for f in failures[:8]:
            print(f)
        return 1
    print("OK: lane_run/glm_answer cases (answer, stdin, empty, status, fallback once; sh and bash)")
    deadline_checks(helper)
    mutations = {
        "no fallback": ('(cd "$d" && lane_run "$t" zcode --mode plan --prompt "$p") || rc=$?', 'rc=3'),
        "fallback never tried after empty": ('    rc=$?\n', '    rc=$?\n    exit "$rc"\n'),
        "stdin dropped": ('--deadline "$t" --stdin "$s" -- "$@"', '--deadline "$t" -- "$@"'),
        "zcode in yolo mode": ('zcode --mode plan --prompt "$p"', 'zcode --prompt "$p"'),
        "zcode in the caller's directory": ('(cd "$d" && lane_run "$t" zcode', '(lane_run "$t" zcode'),
        "temp dir kept": ('  rm -rf "$d"\n', ''),
    }
    for name, (old, new) in mutations.items():
        if helper.count(old) != 1:
            raise AssertionError(f"mutation anchor missing or ambiguous: {name}")
        if not contract(helper.replace(old, new), quick=True):
            raise AssertionError(f"mutation survived: {name}")
        print(f"OK: mutation rejected: {name}")
    # The runner itself: blank output with exit 0 must not pass.
    src = (ROOT / "scripts/relay_run.py").read_text(encoding="utf-8")
    if "elif not out.strip():" not in src:
        raise AssertionError("relay_run.py lost the empty-output rule")
    party = (ROOT / "references/party-mode.md").read_text(encoding="utf-8")
    for needle in ("Exit 0 with empty output is a failure", "zcode --prompt", "no answer", "Lane deadlines", "slowest lanes first"):
        if needle not in party:
            raise AssertionError(f"party-mode.md lost: {needle}")
    print("OK: party-mode.md documents deadlines, start order, empty output, GLM fallback, no-answer reporting")
    return 0


if __name__ == "__main__":
    sys.exit(main())
