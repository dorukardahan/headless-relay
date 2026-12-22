#!/usr/bin/env python3
"""Offline contract for scripts/opinion.py and the runner behind it, on macOS, Linux and Windows.

Stub CLIs only: no network, no model, no account, no shell. The stub plays a CLI that loads the rule
files of its home and of its working directory, so a leak shows up as a file it can see.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
BRIEF = "Soru: İstanbul'da ğüşiöç 🚀 \"quoted\" & 100%\nSecond line\n"
STUB = r'''
import json, os, subprocess, sys, time
from pathlib import Path
name, args, env = Path(sys.argv[0]).stem, sys.argv[1:], os.environ
log = Path(env["STUB_LOG"])
if "login" in args:
    home = Path(env.get("CODEX_HOME") or env["HOME"])
    ok = (home / "auth.json").exists() if name == "codex" else env.get("STUB_SIGNED_IN", "1") == "1"
    sys.exit(0 if ok else 1)
home = Path(env.get("HOME") or env["USERPROFILE"])
places = {"codex": [Path(env.get("CODEX_HOME") or home / ".codex")],
          "opencode": [Path(env.get("XDG_CONFIG_HOME") or home / ".config") / "opencode"],
          "agy": [home / ".gemini"]}[name] + [Path.cwd()] + list(Path.cwd().parents)
rules = [str(p / f) for p in places for f in ("AGENTS.md", "GEMINI.md", "CLAUDE.md") if (p / f).exists()]
mode = env.get("STUB_MODE", "answer")
log.write_text(json.dumps({"args": args, "cwd": os.getcwd(), "files": os.listdir("."), "rules": rules,
    "env": {k: env.get(k) for k in ("HOME", "USERPROFILE", "CODEX_HOME", "XDG_CONFIG_HOME", "OPENCODE_CONFIG", "OPENCODE_CONFIG_CONTENT")}}))
data = sys.stdin.buffer.read()
if mode == "answer":
    sys.stdout.buffer.write(data)
elif mode == "refresh":   # what Codex does: resolve the link, then replace the target
    real = os.path.realpath(os.path.join(env["CODEX_HOME"], "auth.json"))
    Path(real + ".new").write_text("token-2")
    os.replace(real + ".new", real)
    print("ok")
elif mode == "hang":
    child = subprocess.Popen([sys.executable, "-c", "import time, sys; time.sleep(60)"])
    log.with_suffix(".pid").write_text(str(child.pid))
    print("partial", flush=True)
    time.sleep(60)
elif mode.startswith("rc"):
    print("diagnostic")
    sys.exit(int(mode[2:]))
'''
passed = 0


def check(name, ok, detail=""):
    global passed
    if not ok:
        raise SystemExit(f"FAIL: {name}: {detail}")
    passed += 1


def alive(pid):
    if WINDOWS:
        return str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


class Box:
    """A user home with rule files everywhere, a repo to call from, and stub CLIs on PATH."""

    def __init__(self, base, clis=("codex", "opencode", "agy")):
        self.home, self.bin, self.repo = base / "user home", base / "bin", base / "repo"
        for d in (self.home / ".codex", self.home / ".config/opencode", self.home / ".gemini", self.bin, self.repo / ".git"):
            d.mkdir(parents=True)
        for f in (".codex/AGENTS.md", ".config/opencode/AGENTS.md", ".gemini/GEMINI.md"):
            (self.home / f).write_text("# Global rules\n")
        (self.home / ".codex/auth.json").write_text("token-1")
        (self.repo / "AGENTS.md").write_text("# Project rules\n")
        (self.repo / "brief.md").write_bytes(BRIEF.encode("utf-8"))
        self.log = base / "stub.json"
        for name in clis:
            script = self.bin / (name + (".py" if WINDOWS else ""))
            script.write_text(("" if WINDOWS else "#!%s\n" % sys.executable) + STUB, encoding="utf-8")
            script.chmod(0o700)
            if WINDOWS:
                (self.bin / (name + ".cmd")).write_text('@"%s" "%%~dp0%s.py" %%*\r\n' % (sys.executable, name))
        self.clean = self.home / ".headless-relay"

    def env(self, **extra):
        keep = {k: os.environ[k] for k in ("SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR", "WINDIR") if k in os.environ}
        path = os.pathsep.join([str(self.bin)] + ([os.path.join(os.environ["SYSTEMROOT"], "System32")] if WINDOWS else ["/usr/bin", "/bin"]))
        return {**keep, "PATH": path, "HOME": str(self.home), "USERPROFILE": str(self.home), "STUB_LOG": str(self.log),
                "HEADLESS_RELAY_HEARTBEAT": "0", **extra}

    def run(self, *args, script="opinion.py", **extra):
        self.log.unlink(missing_ok=True)
        start = time.monotonic()
        run = subprocess.run([sys.executable, "-I", str(HERE / script), *args], cwd=self.repo, env=self.env(**extra), capture_output=True, timeout=60)
        run.took = time.monotonic() - start
        run.err = run.stderr.decode("utf-8")
        run.seen = json.loads(self.log.read_text()) if self.log.exists() else None
        return run


def lanes(tmp):
    box = Box(tmp / "lanes")
    for lane in ("gpt", "glm", "gemini"):
        run = box.run(lane, "brief.md", OPENCODE_CONFIG=str(box.home / "mine.json"))
        check(f"{lane} answers", run.returncode == 0, run.err)
        check(f"{lane} brief and answer survive as UTF-8", run.stdout == BRIEF.encode("utf-8"), run.stdout)
        check(f"{lane} sees no rule file", run.seen["rules"] == [], run.seen["rules"])
        check(f"{lane} starts in an empty directory that is removed", run.seen["files"] == [] and not os.path.exists(run.seen["cwd"]), run.seen)
        check(f"{lane} brief is not on the command line", "Soru" not in " ".join(run.seen["args"]), run.seen["args"])
        args, env = run.seen["args"], run.seen["env"]
        pairs = list(zip(args, args[1:]))
        if lane == "gpt":
            check("gpt home", env["CODEX_HOME"] == str(box.clean / "codex") and env["HOME"] == str(box.home), env)
            for want in (("-s", "read-only"), ("--disable", "apps"), ("--disable", "shell_tool"), ("--disable", "unified_exec"),
                         ("-c", "project_doc_max_bytes=0"), ("-c", "skills.include_instructions=false"), ("-c", "model=gpt-6.3-astra"),
                         ("-c", "model_reasoning_effort=high")):
                check(f"gpt passes {want[1]}", want in pairs, args)
        elif lane == "glm":
            check("glm home", env["XDG_CONFIG_HOME"] == str(box.clean / "opencode") and env["OPENCODE_CONFIG"] is None, env)
            check("glm tools off", json.loads(env["OPENCODE_CONFIG_CONTENT"]) == {"permission": {"*": "deny"}}, env)
        else:
            check("gemini home", env["HOME"] == str(box.clean / "agy") and (not WINDOWS or env["USERPROFILE"] == env["HOME"]), env)
            rules = json.loads(Path(args[args.index("--settings") + 1]).read_text())["permissions"]["deny"]
            check("gemini tools off", {"read_file(*)", "write_file(*)", "command(*)", "execute_url(*)", "mcp(*)"} == set(rules), rules)
            check("gemini has its own server", "--no-server" in args, args)
    check("the user's home is untouched", sorted(p.name for p in (box.home / ".codex").iterdir() if p.name != "auth.lock") == ["AGENTS.md", "auth.json"], "")


def logins(tmp):
    box = Box(tmp / "logins")
    real, linked = box.home / ".codex/auth.json", box.clean / "codex/auth.json"
    run = box.run("gpt", "brief.md", STUB_MODE="refresh")
    check("a refreshed token lands in the real login", run.returncode == 0 and real.read_text() == "token-2", run.err)
    check("the clean home still holds a link, not a copy", linked.is_symlink() and os.path.samefile(linked, real), linked)
    other = box.home / ".codex-work"
    other.mkdir()
    (other / "auth.json").write_text("work")
    run = box.run("gpt", "brief.md", CODEX_HOME=str(other))
    home = Path(run.seen["env"]["CODEX_HOME"])
    check("another Codex setup gets its own clean home", home != box.clean / "codex" and (home / "auth.json").read_text() == "work", home)
    check("and the first one keeps its login", linked.read_text() == "token-2", "")
    linked.unlink()
    linked.write_text("own login")
    box.run("gpt", "brief.md")
    check("a login made in the clean home is left alone", not linked.is_symlink() and linked.read_text() == "own login", "")
    linked.unlink()
    real.unlink()
    run = box.run("gpt", "brief.md")
    check("gpt without a login stops with exit 5", run.returncode == 5 and run.seen is None and run.stdout == b"", (run.returncode, run.err))
    check("and names the command", "codex login" in run.err and str(box.clean / "codex") in run.err, run.err)
    run = box.run("gpt", "brief.md", CODEX_API_KEY="placeholder-not-a-key")
    check("an API key needs no login", run.returncode == 0, run.err)
    run = box.run("gemini", "brief.md", STUB_SIGNED_IN="0")
    check("gemini without a login stops with exit 5", run.returncode == 5 and run.seen is None and "agy login" in run.err, run.err)
    # A system that refuses links (Windows without Developer Mode) must not copy the credential.
    spec = importlib.util.spec_from_file_location("opinion", HERE / "opinion.py")
    opinion = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(opinion)
    allowed, os.symlink = os.symlink, lambda *a, **k: (_ for _ in ()).throw(OSError(1314, "privilege not held"))
    try:
        target = tmp / "no-link"
        check("no link right: no copy either", opinion.link(str(other / "auth.json"), str(target)) is False and not os.path.lexists(target), "")
    finally:
        os.symlink = allowed


def runner(tmp):
    box = Box(tmp / "runner", clis=("codex", "opencode"))
    run = box.run("glm", "brief.md", STUB_MODE="hang", HEADLESS_RELAY_GLM_TIMEOUT="3")
    pid = int(box.log.with_suffix(".pid").read_text())
    time.sleep(0.5)
    check("deadline returns 124 in time", run.returncode == 124 and run.took < 15 and run.stdout == b"", (run.returncode, run.took, run.err))
    check("deadline kills the grandchild", not alive(pid), pid)
    check("deadline removes the work directory", not os.path.exists(run.seen["cwd"]), run.seen["cwd"])
    for mode, want in (("rc7", 7), ("empty", 3)):
        run = box.run("gpt", "brief.md", STUB_MODE=mode)
        check(f"{mode} returns {want}", run.returncode == want and run.stdout == b"", (run.returncode, run.err))
    check("a missing CLI returns 127", box.run("gemini", "brief.md").returncode == 127, "")
    check("a missing brief is a usage error", box.run("gpt", "none.md").returncode == 2, "")
    run = box.run("glm", "brief.md", HEADLESS_RELAY_RECEIPT="receipt.json")
    receipt = box.repo / "receipt.json"
    check("a relative receipt path stays in the caller's directory", receipt.exists() and json.loads(receipt.read_text())["status"] == 0, run.err)
    (box.repo / "a-file").write_text("x")
    run = box.run("glm", "brief.md", HEADLESS_RELAY_HOME=str(box.repo / "a-file"))
    check("an unusable clean home is one line, not a traceback", run.returncode == 1 and "refusing" in run.err and "Traceback" not in run.err, run.err)
    check("a relative clean home is a usage error", box.run("glm", "brief.md", HEADLESS_RELAY_HOME="rel").returncode == 2, "")
    check("an unknown lane is a usage error", box.run("kimi", "brief.md").returncode == 2, "")
    run = box.run("--deadline", "20", "--", "codex", "-c", 'model="x"', script="relay_run.py", STUB_MODE="rc0")
    check("a quoted argument reaches a real binary, and a .cmd shim is refused",
          run.returncode == 2 and run.seen is None and "batch-file shim" in run.err if WINDOWS else run.seen["args"] == ["-c", 'model="x"'], (run.returncode, run.err))


def main():
    with tempfile.TemporaryDirectory(prefix="opinion-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp).resolve()
        for part in (lanes, logins, runner):
            part(tmp)
            print(f"OK: {part.__name__}")
    print(f"OK: {passed} checks on {sys.platform}")
    if "--mutate" in sys.argv:
        mutate()


def mutate():
    """Each safeguard, removed on its own, must fail this file."""
    text = (HERE / "opinion.py").read_text(encoding="utf-8")
    for name, old, new in (
            ("codex uses the real home", 'env = {"CODEX_HOME": home}', 'env = {"CODEX_HOME": real}'),
            ("credential copied", "        os.symlink(target, path)", "        shutil.copy(target, path)"),
            ("runs in the caller's repo", "    os.chdir(work)\n", ""),
            ("no login check", "if not signed_in([\"codex\"", "if False and not signed_in([\"codex\""),
            ("agy uses the real home", 'env = {"HOME": home}', 'env = {}'),
            ("opencode uses the real config", '"XDG_CONFIG_HOME": clean_home("opencode"), ', ""),
            ("one clean home for every Codex setup", '"codex" if real == default else', '"codex" if True else')):
        if text.count(old) != 1:
            raise SystemExit(f"FAIL: mutation anchor missing or ambiguous: {name}")
        with tempfile.TemporaryDirectory(prefix="opinion-mut-") as tmp:
            for f in ("relay_run.py", "test-opinion.py"):
                shutil.copy(HERE / f, tmp)
            (Path(tmp) / "opinion.py").write_text(text.replace(old, new), encoding="utf-8")
            run = subprocess.run([sys.executable, "-I", os.path.join(tmp, "test-opinion.py")], capture_output=True, text=True)
        if run.returncode == 0:
            raise SystemExit(f"FAIL: mutation survived: {name}")
        print(f"OK: mutation rejected: {name}")


if __name__ == "__main__":
    main()
