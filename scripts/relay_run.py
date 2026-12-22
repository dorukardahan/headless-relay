#!/usr/bin/env python3
"""Bounded lane runner for headless-relay: a real deadline, the whole process group, honest status.

Generic lane (codex, opencode, zcode, ...):
    relay_run.py --deadline SECS [--stdin FILE] -- CMD [ARGS...]
  Captures stdout and prints it only when CMD exits 0 with non-blank output.

Claude lane (claude_relay, fable_relay):
    relay_run.py --claude --deadline SECS [--budget USD | --default-budget USD] [--isolate]
                 [--stdin FILE] -- CLAUDE-ARGS...
  Runs `claude CLAUDE-ARGS --output-format stream-json --verbose`, prints a heartbeat on stderr
  while the model works, renders the caller's --output-format (text by default, json or
  stream-json) on stdout, and prints one accounting line on stderr after every run: served
  model as Claude Code reports it (the requested id; it cannot prove the provider), duration,
  output tokens, total_cost_usd and why it stopped. A non-Anthropic ANTHROPIC_BASE_URL host is
  named in a warning and as via= on the accounting line. The child inherits CLAUDE_CONFIG_DIR, so
  it runs in the caller's Claude Code setup; when that is set, config_dir= names it on the line.
  --budget adds --max-budget-usd in every case, unless the caller passed one ("0" or "none" = no
  cap). --default-budget adds it only when the child will bill metered credentials (an API key,
  a bearer token or a cloud provider), never for a subscription login; see metered_auth().
  --isolate adds --setting-sources "" and --safe-mode unless the caller chose settings sources,
  --safe-mode or --bare itself.

Environment: HEADLESS_RELAY_HEARTBEAT (seconds between heartbeat lines, default 30, 0 = off),
HEADLESS_RELAY_RECEIPT (optional path for a JSON receipt of the run), HEADLESS_RELAY_CLAUDE_BILLING
(api or subscription: overrides the metered-credential check, e.g. for an apiKeyHelper in settings),
HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC=1 (refuse, exit 2, when ANTHROPIC_BASE_URL points at a
host other than api.anthropic.com; by default the runner only warns, because LLM gateways and
proxies set ANTHROPIC_BASE_URL legitimately).

Exit status: 0 answer; 2 usage; 3 exit 0 with an empty answer; 4 stopped on the budget cap;
124 deadline (the process group was killed); 128+N on signal N; 127 command not found;
otherwise the command's own status.

The child leads its own process group and is not reaped until the group has had TERM and then
KILL, so its PID/PGID cannot be reused while it is signalled (the scripts/kimi_relay.py
pattern). Processes that move to another session or group escape. This is not a sandbox.
On Windows a job object takes the place of the process group: it is terminated at the deadline, on
an interrupt and when the runner itself dies, and it takes the child's descendants with it.
stdin is /dev/null unless --stdin names a file: a headless call never waits on an open pipe.
"""
import json
import os
import queue
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse

CAPTURE_LIMIT = 64 * 1024 * 1024
TAG = "relay-run"
WINDOWS = os.name == "nt"


class Usage(Exception):
    pass


def note(msg):
    try:
        sys.stderr.write("%s: %s\n" % (TAG, msg))
        sys.stderr.flush()
    except OSError:
        pass


def parse(argv):
    opts = {"deadline": None, "stdin": None, "budget": None, "default_budget": None, "claude": False,
            "isolate": False}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--":
            return opts, argv[i + 1:]
        if a in ("--claude", "--isolate"):
            opts[a[2:]] = True
        elif a in ("--deadline", "--stdin", "--budget", "--default-budget"):
            if i + 1 >= len(argv):
                raise Usage("%s needs a value" % a)
            opts[a[2:].replace("-", "_")] = argv[i + 1]
            i += 1
        else:
            raise Usage("unknown option %r" % a)
        i += 1
    raise Usage("missing -- before the command")


def leader_unreaped(pid):
    try:
        return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    except ChildProcessError:
        return False


def owns_group(pid):
    try:
        return os.getpgid(pid) == pid
    except ProcessLookupError:
        # macOS answers ESRCH for an exited-but-unreaped leader; it is still our child.
        return leader_unreaped(pid)


def live_group_members(pgid):
    ps = shutil.which("ps", path=os.defpath) or "/bin/ps"
    listing = subprocess.run([ps, "-A", "-o", "pid=,pgid=,stat="], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, text=True)
    return [int(f[0]) for f in (l.split() for l in listing.stdout.splitlines())
            if len(f) >= 3 and f[1] == str(pgid) and not f[2].startswith("Z")]


def signal_group(pid, signum):
    try:
        os.killpg(pid, signum)
    except ProcessLookupError:
        pass
    except PermissionError:
        # macOS answers EPERM when the only member left is our zombie leader.
        if not leader_unreaped(pid) or live_group_members(pid):
            raise


def cancel_group(proc):
    """TERM, a short grace, then KILL, all before reaping the leader."""
    if not owns_group(proc.pid):
        raise RuntimeError("child no longer owns its process group")
    signal_group(proc.pid, signal.SIGTERM)
    end = time.monotonic() + 2
    while time.monotonic() < end:
        time.sleep(0.1)
        try:
            if not live_group_members(proc.pid):
                break
        except (OSError, subprocess.SubprocessError):
            break  # cannot tell: fall through to KILL
    if not owns_group(proc.pid):
        raise RuntimeError("process-group ownership changed")
    signal_group(proc.pid, signal.SIGKILL)
    return proc.wait()


class WindowsJob:
    """A job object that holds the child and everything it starts; closing it kills them all.

    The child must be created suspended: it enters the job before it can start or finish anything.
    """

    SUSPENDED = 0x4  # CREATE_SUSPENDED

    def __init__(self):
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("process_time", wintypes.LARGE_INTEGER), ("job_time", wintypes.LARGE_INTEGER),
                        ("limit_flags", wintypes.DWORD), ("min_set", ctypes.c_size_t), ("max_set", ctypes.c_size_t),
                        ("active_processes", wintypes.DWORD), ("affinity", ctypes.c_size_t),
                        ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_ulonglong * 6), ("process_memory", ctypes.c_size_t),
                        ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateJobObjectW.restype = wintypes.HANDLE
        api.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        api.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        api.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        api.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.api, self.error = api, ctypes.get_last_error
        self.resume = ctypes.WinDLL("ntdll").NtResumeProcess
        self.resume.argtypes = [wintypes.HANDLE]
        self.handle = api.CreateJobObjectW(None, None)
        limits = Extended()
        limits.basic.limit_flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.handle or not api.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise RuntimeError("could not create a job object (Windows error %d)" % self.error())

    def adopt(self, proc):
        step = "enter the job object"
        if self.api.AssignProcessToJobObject(self.handle, int(proc._handle)):
            step = "resume"
            if self.resume(int(proc._handle)) == 0:
                return
        error = self.error()
        proc.kill()
        proc.wait()
        raise RuntimeError("the child could not %s (Windows error %d)" % (step, error))

    def cancel(self, proc):
        status = proc.poll()
        self.api.TerminateJobObject(self.handle, 1)
        return proc.wait() if status is None else status


def check_shim(exe, args):
    """cmd.exe re-reads the arguments of a .cmd/.bat shim, so some characters would change or run."""
    if exe.lower().endswith((".cmd", ".bat")) and any(c in a for a in args for c in '"%!^&|<>\r\n'):
        raise Usage("%s is a batch-file shim, and Windows would change the quotes, line breaks or symbols in these "
                    "arguments; install the CLI's native .exe, or pass the prompt with --stdin" % os.path.basename(exe))


def console():
    """Windows pipes default to a legacy code page and CRLF; an answer must leave as UTF-8."""
    if WINDOWS:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")


# Credentials that Claude Code ranks above a subscription login and that bill per token
# (https://code.claude.com/docs/en/authentication, "Authentication precedence"): a cloud provider,
# ANTHROPIC_AUTH_TOKEN, ANTHROPIC_API_KEY ("In non-interactive mode (-p), the key is always used").
# Only presence is checked; values are never read. An apiKeyHelper lives in settings files, which
# this runner does not read: set HEADLESS_RELAY_CLAUDE_BILLING=api for it.
METERED_ENV = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
               "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY")


def metered_auth():
    forced = os.environ.get("HEADLESS_RELAY_CLAUDE_BILLING", "")
    if forced not in ("", "api", "subscription"):
        raise Usage("HEADLESS_RELAY_CLAUDE_BILLING must be api or subscription")
    if forced:
        return forced == "api"
    return any(os.environ.get(name) for name in METERED_ENV)


def base_url_host():
    """Host of ANTHROPIC_BASE_URL when it is not api.anthropic.com, else None. Only the hostname
    is ever printed: a URL can carry credentials in its user part or query."""
    raw = os.environ.get("ANTHROPIC_BASE_URL", "").strip()
    if not raw:
        return None
    try:
        host = urllib.parse.urlsplit(raw if "://" in raw else "https://" + raw).hostname or ""
    except ValueError:
        host = ""
    host = host.lower().rstrip(".")
    if host == "api.anthropic.com":
        return None
    return host or "an unparseable host"


def config_dir():
    """CLAUDE_CONFIG_DIR as the child inherits it, or None for Claude Code's default setup."""
    return os.environ.get("CLAUDE_CONFIG_DIR") or None


def shown_path(path):
    """One printable line, with the home directory shortened to ~."""
    home = (os.environ.get("HOME") or "").rstrip("/")
    if home and (path == home or path.startswith(home + "/")):
        path = "~" + path[len(home):]
    return "".join(c if c.isprintable() else "?" for c in path)


def check_budget(value):
    if not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,4})?", value) or float(value) <= 0:
        raise Usage("budget must be a positive number of dollars, 0 or none")


def has_opt(args, name):
    return any(a == name or a.startswith(name + "=") for a in args)


def claude_argv(args, budget, isolate, default_budget=None):
    """Return (argv, caller output format, effective cap). Option values are not parsed:
    a prompt that is exactly an option name such as --verbose is not supported."""
    fmt, out, it = "text", [], iter(args)
    for a in it:
        if a == "--output-format":
            fmt = next(it, None)
            if fmt is None:
                raise Usage("--output-format needs a value")
        elif a.startswith("--output-format="):
            fmt = a.split("=", 1)[1]
        else:
            out.append(a)
    if fmt not in ("text", "json", "stream-json"):
        raise Usage("unsupported --output-format %r" % fmt)
    if "-p" not in out and "--print" not in out:
        raise Usage("a headless Claude call needs -p")
    for i, a in enumerate(out):
        if (a == "--input-format" and i + 1 < len(out) and out[i + 1] != "text") or \
                (a.startswith("--input-format=") and a != "--input-format=text"):
            raise Usage("--input-format other than text is not supported here")
    cap = None
    for i, a in enumerate(out):
        if a == "--max-budget-usd" and i + 1 < len(out):
            cap = out[i + 1]
        elif a.startswith("--max-budget-usd="):
            cap = a.split("=", 1)[1]
    extra = ["--output-format", "stream-json"]
    if "--verbose" not in out:
        extra.append("--verbose")
    if budget is not None and default_budget is not None:
        raise Usage("use --budget or --default-budget, not both")
    if budget is None and default_budget is not None and metered_auth():
        budget = default_budget
    if cap is None and budget not in (None, "", "0", "none"):
        check_budget(budget)
        cap = budget
        extra += ["--max-budget-usd", budget]
    if isolate and "--bare" not in out:
        if not has_opt(out, "--setting-sources"):
            extra += ["--setting-sources", ""]
        if "--safe-mode" not in out:
            extra.append("--safe-mode")
    return ["claude"] + out + extra, fmt, cap


class ClaudeStream:
    """Follows Claude's stream-json events; keeps only what the receipt and the answer need."""

    def __init__(self, passthrough):
        self.passthrough = passthrough
        self.result = None
        self.last_text = ""
        self.thinking = 0
        self.text_chars = 0
        self.events = 0
        self.last_event = time.monotonic()
        self.model = None
        self.auth = None

    def line(self, raw):
        if self.passthrough:
            sys.stdout.buffer.write(raw + b"\n")
            sys.stdout.flush()
        try:
            d = json.loads(raw)
        except ValueError:
            return
        if not isinstance(d, dict):
            return
        self.events += 1
        self.last_event = time.monotonic()
        kind, sub = d.get("type"), d.get("subtype")
        if kind == "system" and sub == "init":
            self.model = d.get("model")
            if isinstance(d.get("apiKeySource"), str):
                self.auth = d["apiKeySource"]
        elif kind == "system" and sub == "thinking_tokens":
            if isinstance(d.get("estimated_tokens"), int):
                self.thinking = d["estimated_tokens"]
        elif kind == "stream_event":
            delta = (d.get("event") or {}).get("delta") or {}
            if delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                self.text_chars += len(delta["text"])
        elif kind == "assistant":
            content = (d.get("message") or {}).get("content") or []
            texts = [c.get("text") for c in content if isinstance(c, dict) and c.get("type") == "text"
                     and isinstance(c.get("text"), str)]
            if texts:
                self.last_text = "".join(texts)
                self.text_chars = max(self.text_chars, len(self.last_text))
        elif kind == "result":
            self.result = d

    def beat(self, name, elapsed):
        return ("%s %ds elapsed; thinking ~%d tokens; answer %d chars; last event %ds ago"
                % (name, elapsed, self.thinking, self.text_chars, time.monotonic() - self.last_event))


def write_receipt(rec):
    path = os.environ.get("HEADLESS_RELAY_RECEIPT")
    if not path:
        return
    tmp = path + ".tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as fh:
            json.dump(rec, fh)
            fh.write("\n")
        os.replace(tmp, path)
    except OSError as exc:
        note("could not write the receipt: %s" % exc)


def run(opts, cmd):
    if not re.fullmatch(r"[0-9]{1,9}", opts["deadline"] or "") or int(opts["deadline"]) == 0:
        raise Usage("--deadline must be a positive whole number of seconds")
    secs = int(opts["deadline"])
    beat = os.environ.get("HEADLESS_RELAY_HEARTBEAT", "30")
    if not re.fullmatch(r"[0-9]{1,6}", beat):
        raise Usage("HEADLESS_RELAY_HEARTBEAT must be a whole number of seconds")
    beat = int(beat)
    if not cmd:
        raise Usage("no command given")
    cap = None
    if opts["claude"]:
        if opts["default_budget"] not in (None, "", "0", "none"):
            check_budget(opts["default_budget"])
        cmd, fmt, cap = claude_argv(cmd, opts["budget"], opts["isolate"], opts["default_budget"])
        stream = ClaudeStream(fmt == "stream-json")
        via = base_url_host()
        if via and os.environ.get("HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC", "0") == "1":
            note("ANTHROPIC_BASE_URL points at %s, not api.anthropic.com; refusing because "
                 "HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC=1" % via)
            return 2
        if via:
            note("warning: ANTHROPIC_BASE_URL points at %s, not api.anthropic.com. The answer comes from "
                 "whatever model that endpoint serves; served= below only echoes the requested model id "
                 "and cannot prove the provider." % via)
    else:
        if opts["budget"] is not None or opts["default_budget"] is not None or opts["isolate"]:
            raise Usage("--budget, --default-budget and --isolate need --claude")
        fmt, stream = None, None
    name = os.path.basename(cmd[0])
    if not WINDOWS and not all(hasattr(os, n) for n in ("waitid", "WNOWAIT", "WEXITED", "WNOHANG", "P_PID")):
        note("POSIX waitid(WNOWAIT) or Windows required; refusing")
        return 1
    exe = shutil.which(cmd[0])
    if exe is None:
        note("%s: command not found" % cmd[0])
        return 127
    if WINDOWS:
        check_shim(exe, cmd[1:])
    stdin = subprocess.DEVNULL
    if opts["stdin"] is not None:
        stdin = open(opts["stdin"], "rb")  # an unreadable file is a usage error (OSError -> 1)
    stopped = []
    for s in ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK"):
        if hasattr(signal, s):
            signal.signal(getattr(signal, s), lambda n, f: stopped.append(n))
    if not WINDOWS:
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)  # an inherited SIG_IGN would auto-reap the child
    start = time.monotonic()
    job = WindowsJob() if WINDOWS else None
    how = {"creationflags": WindowsJob.SUSPENDED} if WINDOWS else {"start_new_session": True}
    proc = subprocess.Popen([exe] + cmd[1:], stdin=stdin, stdout=subprocess.PIPE, **how)
    if WINDOWS:
        job.adopt(proc)
    if stdin is not subprocess.DEVNULL:
        stdin.close()
    fd = proc.stdout.fileno()
    if WINDOWS:  # select() cannot wait on a pipe there, so a thread reads it
        chunks = queue.Queue(maxsize=64)

        def reader():
            while True:
                chunk = os.read(fd, 65536)
                chunks.put(chunk)
                if not chunk:
                    return
        threading.Thread(target=reader, daemon=True).start()
    else:
        os.set_blocking(fd, False)
    captured, pending, eof, size = [], b"", False, 0
    verdict = None
    next_beat = start + beat if beat else None

    def feed(chunk):
        nonlocal pending, size
        size += len(chunk)
        if size > CAPTURE_LIMIT:
            raise RuntimeError("output exceeded %d bytes" % CAPTURE_LIMIT)
        if stream is None:
            captured.append(chunk)
            return
        pending += chunk
        *lines, pending = pending.split(b"\n")
        for raw in lines:
            if raw.strip():
                stream.line(raw)

    def drain(wait):
        nonlocal eof
        end = time.monotonic() + wait
        while not eof:
            left = end - time.monotonic()
            if WINDOWS:
                try:
                    chunk = chunks.get(timeout=max(0.001, min(left, 0.2)))
                except queue.Empty:
                    chunk = None
                if chunk == b"":
                    eof = True
                elif chunk:
                    feed(chunk)
            elif select.select([fd], [], [], max(0.0, min(left, 0.2)))[0]:
                try:
                    chunk = os.read(fd, 65536)
                except BlockingIOError:
                    chunk = None
                if chunk == b"":
                    eof = True
                elif chunk:
                    feed(chunk)
            # Check the time limit on every pass, not only when stdout is idle: a child that keeps
            # stdout readable would otherwise hold this loop past the deadline and signal checks.
            if time.monotonic() >= end:
                return

    try:
        while True:
            if stopped:
                verdict = 128 + stopped[0]
                break
            now = time.monotonic()
            if now >= start + secs:
                verdict = 124
                break
            if next_beat is not None and now >= next_beat:
                note(stream.beat(name, now - start) if stream else
                     "%s %ds elapsed; stdout %d bytes so far" % (name, now - start, size))
                next_beat += beat
            if not eof:
                drain(min(0.2, start + secs - now))
            else:
                time.sleep(0.05)
            if (proc.poll() if WINDOWS else
                    os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)) is not None:
                drain(0)  # what the child wrote before it exited
                break
    finally:
        status = job.cancel(proc) if WINDOWS else cancel_group(proc)
        drain(2)  # the group is gone, so nothing holds the pipe open any longer
        if stream is not None and pending.strip():
            stream.line(pending)
    if stopped and verdict is None:
        verdict = 128 + stopped[0]
    duration = round(time.monotonic() - start, 1)
    status = status if status >= 0 else 128 - status
    rec = {"command": name, "deadline_s": secs, "duration_s": duration}
    if stream is None:
        return finish_generic(name, verdict, status, b"".join(captured), rec)
    return finish_claude(name, verdict, status, stream, fmt, cap, rec)


def finish_generic(name, verdict, status, out, rec):
    rec.update(stdout_bytes=len(out))
    if verdict == 124:
        note("%s stopped at the %ds deadline; process group killed; no answer" % (name, rec["deadline_s"]))
        rec.update(status=124, stop="deadline")
    elif verdict is not None:
        note("%s interrupted by a signal; process group killed" % name)
        rec.update(status=verdict, stop="signal")
    elif status != 0:
        note("%s exited %d after %.1fs; its stdout (%d bytes) is not printed" % (name, status, rec["duration_s"], len(out)))
        rec.update(status=status, stop="error")
    elif not out.strip():
        note("%s exited 0 with an empty answer after %.1fs; the lane failed" % (name, rec["duration_s"]))
        rec.update(status=3, stop="empty")
    else:
        sys.stdout.buffer.write(out)
        sys.stdout.flush()
        note("%s answered in %.1fs (%d bytes)" % (name, rec["duration_s"], len(out)))
        rec.update(status=0, stop="answer")
    write_receipt(rec)
    return rec["status"]


def finish_claude(name, verdict, status, st, fmt, cap, rec):
    res = st.result if isinstance(st.result, dict) else None
    usage = (res or {}).get("usage") or {}
    served = {k: (v or {}).get("outputTokens") for k, v in ((res or {}).get("modelUsage") or {}).items()} \
        if isinstance((res or {}).get("modelUsage"), dict) else {}
    rec.update(budget_usd=cap, requested_model=st.model, served_models=served, api_key_source=st.auth,
               base_url_host=base_url_host(), config_dir=config_dir(),
               output_tokens=usage.get("output_tokens"), est_cost_usd=(res or {}).get("total_cost_usd"),
               thinking_tokens_estimate=st.thinking, answer_chars=st.text_chars,
               subtype=(res or {}).get("subtype"))

    def account(stop):
        models = ",".join("%s(%s)" % (k, v) for k, v in served.items()) or "unreported"
        via = base_url_host()
        setup = config_dir()
        note("%s served=%s%s%s duration=%.1fs output_tokens=%s est_cost_usd=%s (list-price estimate; plan usage "
             "on a subscription unless usage credits apply) stop=%s"
             % (name, models, " via=%s" % via if via else "",
                " config_dir=%s" % shown_path(setup) if setup else "", rec["duration_s"], rec["output_tokens"],
                rec["est_cost_usd"], stop))
        if cap is None and st.auth not in (None, "", "none"):
            note("%s authenticated with %s and ran without a budget cap; set HEADLESS_RELAY_CLAUDE_BILLING=api "
                 "or a HEADLESS_RELAY_*_BUDGET_USD value to cap metered runs" % (name, st.auth))

    def emit_text(text):
        if fmt == "text" and text:
            sys.stdout.write(text if text.endswith("\n") else text + "\n")
        elif fmt == "json" and res is not None:
            sys.stdout.write(json.dumps(res) + "\n")
        sys.stdout.flush()

    if verdict is not None:
        stop = "deadline" if verdict == 124 else "signal"
        if verdict == 124:
            note("%s stopped at the %ds deadline; process group killed; no answer" % (name, rec["deadline_s"]))
        else:
            note("%s interrupted by a signal; process group killed; no answer" % name)
        note("%s before the kill: thinking ~%d tokens, answer %d chars streamed; the CLI reports no cost "
             "for a killed run, but tokens generated so far can still be billed" % (name, st.thinking, st.text_chars))
        rec.update(status=verdict, stop=stop)
        write_receipt(rec)
        return verdict
    if res is None:
        rc = status if status != 0 else 3
        note("%s exited %d without a result event; no answer" % (name, status))
        rec.update(status=rc, stop="error" if status else "empty")
        write_receipt(rec)
        return rc
    if res.get("subtype") == "error_max_budget_usd":
        account("budget_cap")
        note("%s stopped on the budget cap (--max-budget-usd %s) at an estimated $%s. Claude Code checks the "
             "cap after each model turn, so a tools-off relay overshoots it instead of stopping early; "
             "%s" % (name, cap, res.get("total_cost_usd"),
                     "the last assistant text is printed" if st.last_text and fmt == "text" else "no answer text was kept"))
        emit_text(st.last_text)
        rec.update(status=4, stop="budget_cap")
        write_receipt(rec)
        return 4
    text = res.get("result") if isinstance(res.get("result"), str) else ""
    if res.get("is_error") or res.get("subtype") != "success":
        account("error")
        errors = res.get("errors")
        note("%s reported an error: subtype=%s%s" % (name, res.get("subtype"), (" errors=%s" % errors) if errors else ""))
        if fmt == "json":
            emit_text(text)
        rc = status if status != 0 else 1
        rec.update(status=rc, stop="error")
        write_receipt(rec)
        return rc
    if not text.strip():
        account("empty")
        note("%s finished with an empty answer; the lane failed" % name)
        if fmt == "json":
            emit_text(text)
        rec.update(status=3, stop="empty")
        write_receipt(rec)
        return 3
    account("success")
    emit_text(text)
    rc = status if status != 0 else 0
    rec.update(status=rc, stop="success")
    write_receipt(rec)
    return rc


def main():
    console()
    try:
        opts, cmd = parse(sys.argv[1:])
        return run(opts, cmd)
    except Usage as exc:
        note("usage: %s" % exc)
        return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        note("refusing: %s" % exc)
        raise SystemExit(1)
