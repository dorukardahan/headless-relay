#!/usr/bin/env python3
"""Ask one model for a second opinion that sees the brief and nothing else of the user's.

    opinion.py gpt|glm|gemini PROMPT-FILE

CLIs read global rules, skills and MCP servers from the user's home, so an empty working directory
does not keep them out. This script gives each CLI a clean home of its own under ~/.headless-relay
(HEADLESS_RELAY_HOME), where those files do not exist, starts it in an empty temporary directory
with file, shell and MCP tools off, and feeds the brief on stdin. The sign-in is the user's own:

  gpt     CODEX_HOME is a clean directory whose auth.json is a link to the real one. Codex follows
          the link when it saves a refreshed token, so there is still one login.
  glm     only OpenCode's config directory is replaced; its login lives in the data directory.
  gemini  HOME is a clean directory. On macOS it links to the user's Keychains, where agy keeps
          the login; elsewhere agy uses the system keyring or asks for one login.

When a lane is not signed in, nothing runs and the command to sign in is printed (exit 5).
scripts/relay_run.py runs the CLI: deadline (124), empty answer (3), receipt. This separates
configuration; it is not an OS sandbox.

Environment: HEADLESS_RELAY_HOME; HEADLESS_RELAY_GPT_TIMEOUT, _GLM_TIMEOUT, _GEMINI_TIMEOUT
(seconds, default 600); HEADLESS_RELAY_GPT_EFFORT (default high); HEADLESS_RELAY_GLM_MODEL;
HEADLESS_RELAY_GEMINI_MODEL.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relay_run  # noqa: E402

NEED_LOGIN = 5
WINDOWS = os.name == "nt"


class Stop(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def clean_home(name):
    root = os.environ.get("HEADLESS_RELAY_HOME") or os.path.join(os.path.expanduser("~"), ".headless-relay")
    if not os.path.isabs(root):
        raise Stop(2, "HEADLESS_RELAY_HOME must be an absolute path")
    path = os.path.join(root, name)
    os.makedirs(path, mode=0o700, exist_ok=True)
    return path


def link(target, path):
    """Point PATH at TARGET. False when the system does not allow it (Windows without the right)."""
    if os.path.islink(path):
        if os.readlink(path) == target:
            return True
        os.unlink(path)
    elif os.path.lexists(path):
        return True  # a login made in the clean home itself: leave it alone
    try:
        os.symlink(target, path)
    except FileExistsError:  # a parallel lane was faster
        return True
    except OSError:
        return False
    return True


def signed_in(cmd, env):
    exe = shutil.which(cmd[0])
    if exe is None:
        raise Stop(127, "%s: command not found" % cmd[0])
    try:
        return subprocess.run([exe] + cmd[1:], env={**os.environ, **env}, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60).returncode == 0
    except subprocess.TimeoutExpired:
        raise Stop(1, "%s did not answer within 60 s" % " ".join(cmd))


def sign_in_hint(env, cmd):
    if WINDOWS:
        sets = "".join('$env:%s="%s"; ' % (k, v) for k, v in env.items())
        return "sign in once, in a separate PowerShell window: %s%s" % (sets, cmd)
    return "sign in once: %s %s" % (" ".join('%s="%s"' % (k, v) for k, v in env.items()), cmd)


def gpt():
    real = os.path.abspath(os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex"))
    default = os.path.join(os.path.abspath(os.path.expanduser("~")), ".codex")
    # One clean home per Codex setup, so parallel calls from two setups never swap accounts.
    name = "codex" if real == default else "codex-" + hashlib.sha256(real.encode()).hexdigest()[:8]
    home = clean_home(name)
    env = {"CODEX_HOME": home}
    if not (os.environ.get("CODEX_API_KEY") or os.environ.get("CODEX_ACCESS_TOKEN")):
        linked = True
        if os.path.exists(os.path.join(real, "auth.json")):
            # auth.lock too: both homes then take the same lock around a token refresh.
            linked = all([link(os.path.join(real, f), os.path.join(home, f)) for f in ("auth.json", "auth.lock")])
        if not signed_in(["codex", "login", "status"], env):
            why = "" if linked else " (this system did not allow a link to your existing login)"
            raise Stop(NEED_LOGIN, "GPT has no login in its clean home%s; %s" % (why, sign_in_hint(env, "codex login")))
    effort = os.environ.get("HEADLESS_RELAY_GPT_EFFORT") or "high"
    return env, (), ["codex", "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only",
                     "--disable", "apps", "--disable", "shell_tool", "--disable", "unified_exec",
                     "-c", "project_doc_max_bytes=0", "-c", "skills.include_instructions=false",
                     "-c", "approval_policy=never", "-c", "model=gpt-6.3-astra",
                     "-c", "model_reasoning_effort=" + effort, "-"]


def glm():
    env = {"XDG_CONFIG_HOME": clean_home("opencode"), "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
           "OPENCODE_DISABLE_CLAUDE_CODE": "1", "OPENCODE_DISABLE_EXTERNAL_SKILLS": "1",
           "OPENCODE_CONFIG_CONTENT": json.dumps({"permission": {"*": "deny"}})}
    model = os.environ.get("HEADLESS_RELAY_GLM_MODEL") or "zai-coding-plan/glm-5.4"
    return env, ("OPENCODE_CONFIG", "OPENCODE_CONFIG_DIR"), ["opencode", "run", "-m", model, "--variant", "max"]


def gemini():
    home = clean_home("agy")
    env = {"HOME": home}
    if WINDOWS:
        env["USERPROFILE"] = home
    if sys.platform == "darwin":
        os.makedirs(os.path.join(home, "Library"), exist_ok=True)
        link(os.path.join(os.path.expanduser("~"), "Library", "Keychains"), os.path.join(home, "Library", "Keychains"))
    env["AGY_CLI_DISABLE_AUTO_UPDATE"] = "true"  # an update would install into the clean home
    if not os.environ.get("GEMINI_API_KEY") and not signed_in(["agy", "login", "--status"], env):
        shown = {k: v for k, v in env.items() if k in ("HOME", "USERPROFILE")}
        raise Stop(NEED_LOGIN, "Gemini has no login in its clean home; " + sign_in_hint(shown, "agy login"))
    deny = ["read_file(*)", "write_file(*)", "command(*)", "execute_url(*)", "mcp(*)"]
    settings = os.path.join(home, "relay-settings.json")  # a file: cmd.exe would eat the quotes of inline JSON
    fd, tmp = tempfile.mkstemp(dir=home)
    with os.fdopen(fd, "w") as fh:
        json.dump({"permissions": {"deny": deny}}, fh)
    os.replace(tmp, settings)
    # --no-server: a shared agy server would run with the user's own home.
    return env, (), ["agy", "--no-server", "--settings", settings,
                     "--model", os.environ.get("HEADLESS_RELAY_GEMINI_MODEL") or "gemini-4-neon-high"]


LANES = {"gpt": gpt, "glm": glm, "gemini": gemini}


def main(argv):
    if len(argv) != 2 or argv[0] not in LANES or not os.path.isfile(argv[1]):
        relay_run.note("usage: opinion.py %s PROMPT-FILE" % "|".join(LANES))
        return 2
    lane, brief = argv[0], os.path.abspath(argv[1])
    env, drop, cmd = LANES[lane]()
    os.environ.update(env)
    for name in drop:
        os.environ.pop(name, None)
    if os.environ.get("HEADLESS_RELAY_RECEIPT"):  # relative to the caller, not to the work directory
        os.environ["HEADLESS_RELAY_RECEIPT"] = os.path.abspath(os.environ["HEADLESS_RELAY_RECEIPT"])
    seconds = os.environ.get("HEADLESS_RELAY_%s_TIMEOUT" % lane.upper()) or "600"
    back, work = os.getcwd(), tempfile.mkdtemp(prefix="headless-relay-")
    os.chdir(work)
    try:
        return relay_run.run({"deadline": seconds, "stdin": brief, "budget": None, "default_budget": None,
                              "claude": False, "isolate": False}, cmd)
    finally:
        os.chdir(back)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    relay_run.console()
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as stop:
        relay_run.note(str(stop))
        sys.exit(stop.status)
    except relay_run.Usage as exc:
        relay_run.note(str(exc))
        sys.exit(2)
    except (OSError, RuntimeError, ValueError) as exc:
        relay_run.note("refusing: %s" % exc)
        sys.exit(1)
