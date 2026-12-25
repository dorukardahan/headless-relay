---
name: headless-relay
description: Headless handoff guide for running other AI models from inside an agent session (any Agent Skills runtime - Claude Code, Codex, Grok Build, Cursor, OpenClaw, Hermes). Covers GPT (codex exec), GLM (opencode run or zcode --prompt), Kimi K3.1 Pro (default), K3.1 Pro Highspeed and K3 (native kimi -p), Grok (grok -p), Gemini (Antigravity agy -p), and Claude (claude -p or a subagent) - inline vs file prompts, parallel multi-model consensus, Party/Council Mode across every safely available built-in and custom lane, JSON output, session resume, image/video generation, video understanding (watching a clip), provider-terms compliance. Use for "ask codex", "ask GLM", "ask Kimi", "ask grok", "ask gemini", "ask Claude", "ask Fable", "second opinion", "cross-model review", "consensus", "party mode", "council mode", "ask everyone", "run all available models", "her şeyi dene", "hepsine sor", "compare models", "generate an image", "watch this video", "run headless", "ask another model".
license: MIT. Complete terms in LICENSE.txt
metadata: {"version": "3.8.2"}
---

# headless-relay

This skill provides instructions for delegating a task to another AI model without leaving the
current agent session. The user says "ask Codex", "get GLM's opinion", "run this by Kimi"; the
orchestrating agent (Claude Code, Codex CLI, or another harness) writes the prompt, runs the
target model's headless CLI through its shell tool, reads the model's stdout, and summarizes
the answer back. Follow these patterns exactly.

## The six targets

| Target | CLI | Headless entry point | Auth / plan |
|--------|-----|----------------------|-------------|
| GPT | `codex` (OpenAI Codex CLI) | `codex exec` | ChatGPT plan or OpenAI API key (`codex login`) |
| GLM | `opencode`, or `zcode` (ships inside the ZCode desktop app) | `opencode run` / `zcode --prompt` | Z.ai Coding Plan (API key or ZCode app login) |
| Kimi K3.1 Pro (default) / K3.1 Pro Highspeed / K3 | `kimi` (Kimi Code CLI) | `kimi -p` | Kimi membership through native device-code OAuth (`kimi login`) |
| Grok | `grok` (xAI Grok Build) | `grok -p` — via the `grok_relay` helper (empty `HOME` + clean temp `GROK_HOME` so it can't read your other tools' config or grok's own global rules; see the next section) | SuperGrok (`grok login`) or `XAI_API_KEY` |
| Gemini | `agy` (Google Antigravity CLI; the standalone Gemini CLI is not a drop-in lane, see [references/cli-reference.md](references/cli-reference.md)) | `agy -p` / `--print` | Google account via the Antigravity app/CLI |
| Claude | `claude` (Claude Code) | `claude_relay` / `fable_relay` (run `claude -p` in the caller's setup), or the harness's native subagent | Anthropic auth of the current session |

## Kimi text relay — isolate the working directory

Kimi print mode is agentic: it starts in the current directory, uses `auto` permissions, and
cannot be combined with `--plan`. A text-only review therefore runs from a fresh empty non-git
directory with an empty skills directory. This reduces accidental project access; it is neither
full context isolation nor an OS sandbox. **Opt-in required before the first call:** tell the
user that global instructions (`$KIMI_CODE_HOME/AGENTS.md` and `~/.agents/AGENTS.md`), global MCP
servers and hooks, inherited environment/endpoint overrides, and native session/log retention
remain active. Hooks can execute commands; MCP can spawn processes or send context elsewhere.
Real-home session history may retain prompts after the temporary cwd is deleted. Review those
settings with the user and obtain explicit consent to this agentic exposure; if unsuitable,
skip Kimi. Never read credential files as part of this review. Give native Kimi a real repository
cwd only for an explicitly requested agentic task.

Keep the whole skill directory, including `scripts/kimi_relay.py`, installed. Set
`HEADLESS_RELAY_ROOT` to its absolute directory (not the caller's repository), for example
`export HEADLESS_RELAY_ROOT="$HOME/.agents/skills/headless-relay"`. No implicit cwd lookup.
Requires Python 3 on a POSIX host exposing `os.waitid` with `WNOWAIT`; unsupported hosts refuse.

Define this helper once and use it for every text-review Kimi call. The helper shell leaves the
real Kimi home untouched: it never reads, copies, moves, or rewrites Kimi's OAuth files. The
first-party CLI itself necessarily reads and may refresh its own OAuth store. The helper also
bounds Kimi's background-task wait (default 600 seconds; override with a positive integer
`HEADLESS_RELAY_KIMI_TIMEOUT_SECONDS`). A separate watchdog cancels the owned process group on
timeout, INT/TERM/HUP, and normal/nonzero CLI exit: TERM, 0.2-second grace, then KILL, all before
reaping the leader so its PID/PGID cannot be reused. Timeout returns 124; signals return 128+signal;
other CLI exits propagate. Group grace and temporary-directory cleanup add overhead to the deadline. Processes
that detach into another session/group escape this cancellation; SIGKILL of the supervisor also
bypasses cleanup. This is not a security boundary. Physical ancestor checks reject `.git` markers
and bare repositories independently of Git environment variables; paths are absolute before cd.
The CLI binary and relative/empty PATH entries are resolved against the caller cwd before launch,
including PATH-based interpreter lookup; this normalized PATH is passed only to the child.

```bash
# Usage: kimi_relay PROMPT [NATIVE-MODEL-ALIAS] [text|stream-json]
kimi_relay() (
  # Inline arguments stay small before exec; use kimi_relay_file for handoff files.
  for arg in "$@"; do
    [ "${#arg}" -le 8192 ] || { echo "kimi-relay: inline argument too large; use bounded file adapter" >&2; exit 2; }
  done
  # Set HEADLESS_RELAY_ROOT to the absolute installed headless-relay directory first.
  case "${HEADLESS_RELAY_ROOT:-}" in /*) ;; *) echo "kimi-relay: absolute HEADLESS_RELAY_ROOT required" >&2; exit 2;; esac
  [ -f "$HEADLESS_RELAY_ROOT/scripts/kimi_relay.py" ] || { echo "kimi-relay: supervisor missing" >&2; exit 1; }
  exec python3 "$HEADLESS_RELAY_ROOT/scripts/kimi_relay.py" --inline "$@"
)

# Usage: kimi_relay_file FILE [NATIVE-MODEL-ALIAS] [text|stream-json]
kimi_relay_file() (
  for arg in "$@"; do
    [ "${#arg}" -le 8192 ] || { echo "kimi-relay: file adapter argument too large" >&2; exit 2; }
  done
  case "${HEADLESS_RELAY_ROOT:-}" in /*) ;; *) echo "kimi-relay: absolute HEADLESS_RELAY_ROOT required" >&2; exit 2;; esac
  [ -f "$HEADLESS_RELAY_ROOT/scripts/kimi_relay.py" ] || { echo "kimi-relay: supervisor missing" >&2; exit 1; }
  exec python3 "$HEADLESS_RELAY_ROOT/scripts/kimi_relay.py" --file "$@"
)
```

The file adapter reads only a regular UTF-8 file, bounds the read before any prompt argv,
and rejects NUL or more than 32 KiB with status 2; it never truncates. Native Kimi still needs
a prompt argv, so larger diffs are unsupported by this adapter, not implicitly summarized.
Report `input_too_large` and ask for an explicitly smaller allowed brief or use another lane.
The inline helper also rejects arguments longer than 8192 shell characters before exec.
Both routes check the remaining OS argv/environment budget before invoking native Kimi.

Never invoke `kimi_relay` from cron, a scheduler, or an unattended batch. Native subscription
OAuth is for direct user-triggered turns; use metered Kimi Platform credentials for automation.

## Grok: read this before relaying

Grok Build had a real data-egress problem, and it has since changed. Both halves matter.

**What happened.** Earlier *shipped* versions of `grok`, run inside a git repository, uploaded your
**entire tracked repo — full commit history and every tracked file, including a tracked `.env`** —
to xAI cloud storage as a git bundle, independent of which files the model read, not stopped by any
prompt or flag. Confirmed by xAI's own Grok account on X and by independent mitmproxy wire capture
(a never-read canary file was recovered from the upload). Details: [SECURITY.md](SECURITY.md).

**What changed (2026-07-15).** xAI open-sourced Grok Build (Apache-2.0,
`github.com/xai-org/grok-build`), deleted previously-retained coding data, and set retention off by
default. A source audit of that release (commit `c68e39f`) found:
- **The whole-repo bundle path is gone from the source** — no `git bundle` / `codebase_upload` /
  whole-repo archive anywhere; the trace pipeline serializes only the model's own turn I/O, and it
  defaults **off** (telemetry defaults off; the per-turn `config_files.json` upload is hard-disabled).
- **Your local `~/.grok/config.toml` beats xAI's remote settings** (proven by the resolver plus a
  repo test): a server-pushed flag cannot re-enable an upload you turned off locally.

**Why the relay keeps its controls.** A targeted recheck on 2026-10-13 found that
Claude/Cursor compatibility scans remain on by default in the official settings
reference and source snapshot `2bdd1d6a6369de0e8c68132ea4539e9abd9e14a8`.
The defaults now live in `xai-grok-config/src/compat.rs`; Codex non-session cells
are reserved rather than discovery surfaces. Grok's own global instructions still
load from `GROK_HOME`. The helper keeps an **empty synthetic `HOME`**, a clean
temporary `GROK_HOME`, disabled compatibility cells and a hermetic child environment
to reduce unintended context. These controls are not a full OS filesystem sandbox.

The current installer downloads from x.ai with a public GCS fallback, not the old
private release-repository channel. This recheck did not establish installed-binary
parity with the source; that is an evidence limit shared with other CLI targets,
not proof of present-day whole-repo uploads. The July findings above are historical;
see [SECURITY.md](SECURITY.md) for dated sources and scope.

The hosted Grok lane is a **cloud model**: supplied prompt/context goes to xAI.
The helpers do not make it local or guarantee provider retention. They launch from
an empty non-git working directory, but do not guarantee zero repository access:
subscription auth grants read/write on the credential's whole parent directory,
including any source files beside it. Use a dedicated credential directory outside
all repository trees, containing only auth material; the helper does not enforce
that recommendation for every ancestor or directory member. Relay only the explicitly
allowed brief.

**Two helper functions — define once, use for every Grok call.** Each is a subshell (`name() ( … )`)
with `set +eux` (never inherits the caller's errexit/nounset, and disables xtrace so a key can't be
traced to stderr) plus cleanup `trap`s. They run `grok` under a **hermetic child environment** —
`env -i` with an explicit allowlist, so only `PATH` (minimal), `HOME`, `GROK_HOME`, `TMPDIR`, `TERM`,
the telemetry-off master switches, and exactly ONE auth variable reach grok. Every other variable is
dropped: your unrelated secrets AND grok's own behaviour-changing overrides (endpoint / proxy /
gateway redirects, `GROK_AUTH_PROVIDER_COMMAND`, `GROK_LOG_FILE`, `GROK_MANAGED_CONFIG*`,
`GROK_*_ENABLED` compat toggles, …). Three **separate** clean temp dirs back it: an **empty synthetic
`HOME`** (no `~/.claude` / `~/.cursor` / `~/.codex` scan), a **clean temporary `GROK_HOME`** (no
`~/.grok/AGENTS.md` / skills / hooks / MCP scan), and an **empty non-git working dir** — the wrapper
verifies that dir sits outside any git worktree (it does not trust `TMPDIR`) or aborts. Auth is
out-of-band: **`GROK_AUTH_PATH` → your real `auth.json`** (subscription login refreshed in place,
nothing copied) *or* **`XAI_API_KEY`** (passed to grok as its key; the wrapper reads no auth file and passes no auth path in this branch). Each call also carries a **real
watchdog timeout** and reaps grok's process tree (child + grandchildren) on timeout / `INT` /
`TERM` / `HUP` / error. **Scope: personal / consumer subscription OAuth and API key. Team/enterprise
managed policy is NOT carried (see [SECURITY.md](SECURITY.md)).**

```bash
# grok_relay — TEXT relay to xAI Grok. Isolation: HERMETIC child env (env -i allowlist: only PATH,
# HOME, GROK_HOME, TMPDIR, TERM, telemetry-off, workspace-data-collection-off, and ONE auth var reach
# grok — every other var, including all endpoint/proxy/auth-provider/log/compat overrides and your
# unrelated secrets, is dropped) + empty synthetic HOME (no ~/.claude/~/.cursor/~/.codex scan) + clean
# temp GROK_HOME (no ~/.grok/AGENTS.md/skills/hooks/MCP scan) + empty non-git CWD (physical path
# verified outside any git worktree) + auth via GROK_AUTH_PATH->your real auth.json (refreshed in
# place; never read by the wrapper) OR XAI_API_KEY (passed to grok as its key; the wrapper reads no auth
# file and passes no auth PATH in this branch) + ALL tools denied + a real
# watchdog timeout. The wrapper's control state (the answer file) lives in a SEPARATE base that grok is
# never given a path under. Answer -> stdout.  Usage: grok_relay "your question"
# [GROK_RELAY_TIMEOUT=secs, default 300; GROK_RELAY_MODEL=verified catalog id]
grok_relay() (
  { set +eux; } 2>/dev/null                                  # subshell-local: no errexit/nounset/xtrace (xtrace off => no key on stderr)
  model=${GROK_RELAY_MODEL:-grok-4.6}                         # 4.7 is opt-in after exact account-catalog verification
  case "$model" in grok-4.5|grok-4.6|grok-4.7) ;; *) echo "grok_relay: unsupported model id" >&2; exit 2 ;; esac
  _kids(){ for __k in $(ps -A -o pid=,ppid= 2>/dev/null | awk -v p="$1" '$2==p{print $1}'); do _kids "$__k"; echo "$__k"; done; }
  _killn(){ while IFS= read -r __q; do [ -n "$__q" ] && kill "-$1" "$__q" 2>/dev/null; done; }
  _tree(){ [ -n "${1:-}" ] || return 0; __L=$({ echo "$1"; _kids "$1"; }); printf '%s\n' "$__L" | _killn TERM; sleep 0.3; printf '%s\n' "$__L" | _killn KILL; }
  _ingit(){ __d=$(cd "$1" 2>/dev/null && pwd -P) || __d=$1; while [ -n "$__d" ] && [ "$__d" != / ]; do [ -e "$__d/.git" ] && return 0; __d=$(dirname "$__d"); done; return 1; }
  _reappg(){ [ "${pgok:-0}" = 1 ] && [ -n "${1:-}" ] && { kill -TERM "-$1" 2>/dev/null; sleep 0.2; kill -KILL "-$1" 2>/dev/null; }; return 0; }  # reap grok's process GROUP (sh/bash; no-op on zsh/dash)
  [ -n "${1:-}" ] || { echo "grok_relay: usage: grok_relay \"your question\"" >&2; exit 2; }
  grokbin=$(command -v grok 2>/dev/null || true)
  [ -n "$grokbin" ] || { echo "grok_relay: grok not found on PATH" >&2; exit 127; }
  key="${XAI_API_KEY:-${GROK_CODE_XAI_API_KEY:-}}"           # non-empty => API-key branch
  if [ -z "$key" ]; then                                     # subscription: grok precedence GROK_AUTH_PATH > $GROK_HOME/auth.json > $HOME/.grok/auth.json
    ap="${GROK_AUTH_PATH:-${GROK_HOME:-$HOME/.grok}/auth.json}"
    case "$ap" in /*) ;; *) [ "$(pwd)" -ef . ] || { echo "grok_relay: the working directory's name contains a newline — refusing to absolutise a relative auth path against it (command substitution would strip that newline and silently name a SIBLING directory's credential)" >&2; exit 1; }; ap="$(pwd)/$ap" ;; esac          # absolutise before any cd
    { [ -f "$ap" ] && [ -r "$ap" ]; } || { echo "grok_relay: no readable auth FILE at $ap — run 'grok login', or set XAI_API_KEY" >&2; exit 1; }   # -f, not just -r: a GROK_AUTH_PATH that names a directory (a typo dropping /auth.json) satisfies -r and both identity checks below, and would grant that directory's PARENT
  fi
  to=${GROK_RELAY_TIMEOUT:-300}; case "$to" in ''|*[!0-9]*) to=300 ;; esac; [ "$to" -gt 0 ] || to=300
  base=$(mktemp -d "${TMPDIR:-/tmp}/grok-ctl.XXXXXX") || { echo "grok_relay: mktemp failed" >&2; exit 1; }   # CONTROL (answer file); grok never told this path
  child=""; wd=""; pgok=0
  trap 'rm -rf "$base" "${sbx:-}" 2>/dev/null' EXIT          # armed BEFORE sandbox exists: nothing can leak
  trap 'trap - INT TERM HUP EXIT; [ -n "$child" ] && { _tree "$child"; _reappg "$child"; }; [ -n "$wd" ] && _tree "$wd"; rm -rf "$base" "${sbx:-}" 2>/dev/null; exit 130' INT TERM HUP
  sbx=$(mktemp -d "${TMPDIR:-/tmp}/grok-sbx.XXXXXX") || { echo "grok_relay: mktemp failed" >&2; exit 1; }     # SANDBOX given to grok
  hm="$sbx/home"; gkh="$sbx/grok"; iso="$sbx/cwd"; tmp="$sbx/tmp"
  mkdir -p "$hm" "$gkh" "$iso" "$tmp" || { echo "grok_relay: mkdir failed" >&2; exit 1; }
  _ingit "$iso" && { echo "grok_relay: working dir is inside a git worktree (TMPDIR points into a repo?) — aborting" >&2; exit 1; }
  printf '%s' '[features]
telemetry = false
[telemetry]
trace_upload = false
[folder_trust]
enabled = false
[cli]
auto_update = false
use_leader = false
[harness]
disable_codebase_upload = true
[compat.claude]
skills = false
rules = false
agents = false
mcps = false
hooks = false
sessions = false
[compat.cursor]
skills = false
rules = false
agents = false
mcps = false
hooks = false
sessions = false
[compat.codex]
skills = false
rules = false
agents = false
mcps = false
hooks = false
sessions = false
' > "$gkh/config.toml" || { echo "grok_relay: could not write config" >&2; exit 1; }
  [ -s "$gkh/config.toml" ] || { echo "grok_relay: config incomplete" >&2; exit 1; }
  if [ -z "$key" ]; then                                     # subscription on grok 1.0.x: the seatbelt is KERNEL-enforced, so plain `strict` denies reading $ap outside the sandbox. Grant ONLY the auth DIRECTORY: grok persists a refreshed token with temp+rename (needs directory write), and a rotating refresh token that cannot be persisted silently kills the login — read_only is NOT a safe substitute (see SECURITY.md). An unappliable CUSTOM profile makes grok refuse to start (fail closed, verified on 1.0.3); a built-in profile only warns and runs unenforced, so the API-key branch's plain strict is best-effort.
    [ "$(printf '%s' "$ap" | wc -l | tr -d ' ')" = 0 ] || { echo "grok_relay: newline in auth path" >&2; exit 1; }   # BEFORE resolving: command substitution strips trailing newlines, so a newline-named dir would otherwise silently resolve to its newline-free sibling
    apd=$(cd "$(dirname "$ap")" 2>/dev/null && pwd -P) || { echo "grok_relay: auth directory not readable: $(dirname "$ap")" >&2; exit 1; }   # PHYSICAL path: a symlinked or ../-laden auth dir cannot smuggle a broader grant past the bounds below
    [ "$apd/${ap##*/}" -ef "$ap" ] || { echo "grok_relay: auth dir '$apd' does not hold $ap — refusing to grant a directory that is not the credential's own" >&2; exit 1; }   # IDENTITY, not mere readability: -ef compares inode+device, so a decoy of the same name in a newline-free sibling (reached when the RESOLVED path loses a trailing newline) cannot satisfy it
    [ "$apd" -ef "$(dirname "$ap")" ] || { echo "grok_relay: resolved auth dir '$apd' is not the directory $ap lives in — refusing (a trailing newline was stripped from the resolved path, so this names a sibling)" >&2; exit 1; }   # DIRECTORY identity: the strongest form of the invariant. -ef accepts hard links and follows symlinks, so a same-inode alias of the credential planted in the newline-free sibling can satisfy the FILE check below — comparing the directories themselves cannot be spoofed that way.
    __hp=$(cd "$HOME" 2>/dev/null && pwd -P) || __hp="$HOME"
    [ "$apd" = "/" ] && { echo "grok_relay: refusing to grant / as the auth dir" >&2; exit 1; }   # belt-and-suspenders: the home bound below already rejects / (its %/ pattern becomes /*), and THAT bound is mutation-pinned
    case "$__hp/" in "${apd%/}"/*) echo "grok_relay: auth dir '$apd' contains your home directory — too broad to grant; point GROK_AUTH_PATH at a dedicated dir (see SECURITY.md)" >&2; exit 1 ;; esac   # rejects $HOME, EVERY ancestor of it (/Users, /home, ...), and / itself (%/ makes the pattern /*)
    { [ -e "$apd/.git" ] || { [ -d "$apd/objects" ] && [ -d "$apd/refs" ] && [ -e "$apd/HEAD" ]; }; } && { echo "grok_relay: auth dir '$apd' is a git repository (worktree or bare) — refusing to grant it" >&2; exit 1; }
    case "$apd" in *[[:cntrl:]]*) echo "grok_relay: resolved auth dir holds a control character — refusing (it would land in the TOML unescaped; the newline pre-check above only sees the RAW path, so a symlink into a directory whose NAME contains an LF resolves with that LF mid-string)" >&2; exit 1 ;; esac
    case "$apd" in *'"'*|*'\'*) echo "grok_relay: TOML-unsafe character in auth dir" >&2; exit 1 ;; esac
    case "$apd" in *'*'*|*'?'*|*'['*) echo "grok_relay: auth dir '$apd' holds a sandbox metacharacter (* ? [) — grok reads a TRAILING /* or /** as the PARENT directory (so a dir named * would silently widen the grant one level, past the bounds above) and skips any other glob entry; refusing" >&2; exit 1 ;; esac
    __tb=$(printf '\t'); case "$apd" in ' '*|*' '|"$__tb"*|*"$__tb") echo "grok_relay: auth dir has leading/trailing whitespace — grok skips such an entry, leaving the credential ungranted; refusing" >&2; exit 1 ;; esac
    printf '[profiles.relayauth]\nextends = "strict"\nread_write = ["%s"]\n' "$apd" > "$gkh/sandbox.toml" || { echo "grok_relay: could not write sandbox profile" >&2; exit 1; }
    [ -s "$gkh/sandbox.toml" ] || { echo "grok_relay: sandbox profile incomplete" >&2; exit 1; }
  fi
  if ( set -m ) 2>/dev/null; then set -m 2>/dev/null; fi   # enable monitor mode where allowed so the grok job gets its OWN process group (sh/bash); pgok is set below ONLY after verifying grok is that group's leader   # per-job process groups (sh/bash) so grok's descendants are reapable even after it exits; zsh/dash: no-op (documented limit)
  if [ -n "$key" ]; then                                     # API key: no auth file read; env -i drops GROK_DISABLE_API_KEY_AUTH etc.
    ( cd "$iso" && exec env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$hm" GROK_HOME="$gkh" TMPDIR="$tmp" TERM=dumb \
        GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_WORKSPACE_DATA_COLLECTION_DISABLED=true XAI_API_KEY="$key" \
        "$grokbin" -p "$1" -m "$model" --disable-web-search --sandbox strict --deny '*' ) > "$base/out" 2>/dev/null &
  else                                                       # subscription: only GROK_AUTH_PATH reaches grok (GROK_AUTH inline etc. dropped by env -i)
    ( cd "$iso" && exec env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$hm" GROK_HOME="$gkh" TMPDIR="$tmp" TERM=dumb \
        GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_WORKSPACE_DATA_COLLECTION_DISABLED=true GROK_AUTH_PATH="$ap" \
        "$grokbin" -p "$1" -m "$model" --disable-web-search --sandbox relayauth --deny '*' ) > "$base/out" 2>/dev/null &
  fi
  child=$!
  __pg=$(ps -o pgid= -p "$child" 2>/dev/null | tr -d ' '); [ -n "$__pg" ] && [ "$__pg" = "$child" ] && pgok=1   # negative-kill ONLY if grok is VERIFIED to be its own process-group leader; false on dash (job control off) / zsh (set -m rejected) -> pgok stays 0
  # Watchdog with NO grok-writable coordination files: grok is never given a path under $base, and even
  # if it enumerated temp, liveness is grok's own (kill -0, unspoofable) and the timeout verdict is the
  # watchdog's EXIT CODE (77), which grok cannot touch.
  ( __n=0; __max=$((to * 5)); [ "$__max" -gt 0 ] || __max=1
    while [ "$__n" -lt "$__max" ]; do kill -0 "$child" 2>/dev/null || exit 0; sleep 0.2; __n=$((__n + 1)); done
    _tree "$child"; _reappg "$child"; exit 77 ) &
  wd=$!
  while kill -0 "$child" 2>/dev/null; do sleep 0.2; done
  wait "$child" 2>/dev/null; rc=$?; child=""                 # take grok's exit code, then IMMEDIATELY forget the PID: NO negative process-group kill post-wait (pgid could be reused), and no _tree ever on a stale PID
  wait "$wd" 2>/dev/null; wdrc=$?; wd=""
  if [ "$wdrc" = 77 ]; then echo "grok_relay: timed out after ${to}s" >&2; exit 124; fi
  [ "$rc" = 0 ] || { echo "grok_relay: grok exited $rc" >&2; exit "$rc"; }
  # Read the answer from $base/out (grok was never given $base). Defence-in-depth vs a temp-enumerating
  # binary: require a regular, non-symlink file so a swapped symlink/FIFO can't redirect the read or hang.
  { [ -f "$base/out" ] && [ ! -L "$base/out" ]; } || { echo "grok_relay: answer file missing or tampered" >&2; exit 1; }
  cat "$base/out"
  exit 0
)
```

And the media helper — same hermetic isolation + auth branches + watchdog, but it **allow-lists only
the four media tools** (a text relay's `--deny '*'` would block `image_gen`). Grok writes media under
the temp `GROK_HOME` session dir; the helper then publishes **only this call's** artifacts to your
output dir by copying each into a temp there and **hard-linking** it into place — the ONE atomic,
no-clobber, no-follow publish primitive. If the output-dir filesystem has no hard-link support the
helper **fails closed** (no `mv`, no reserve-then-fill — a reopen-by-path could follow a swapped
symlink; put the output dir on a hard-link-capable fs). It also **fails closed before publishing** if
any artifact name contains a newline, and refuses any file not physically inside the sandbox — so a
newline-named artifact can't smuggle in an unrelated file. Safe under concurrent cooperative calls. On
any failure / timeout / signal it rolls back only this call's own files and **never removes the output
dir** (a rolled-back call that created it leaves it in place — usually empty (see the local `.grokpub`
signal-window note in SECURITY.md) — so it can't win a reverse-timing race against
a concurrent call about to publish there). grok never runs in the output dir. Grok is the only
lane with video:

```bash
# grok_media — image/video. Same HERMETIC isolation + auth + watchdog as grok_relay, but allow-lists
# only the four media tools (a text relay's --deny '*' would block image_gen) and strips the always-on
# MCP meta-tools. grok runs in the empty non-git CWD (never OUTPUT-DIR); grok writes media under the
# temp GROK_HOME session dir; the helper then publishes ONLY this call's artifacts to OUTPUT-DIR by
# copying each into a temp in the output dir and hard-linking it into place — the ONE atomic, no-clobber,
# NO-FOLLOW publish primitive. If the OUTPUT-DIR filesystem has no hard-link support the helper FAILS
# CLOSED (no reserve-then-fill, no mv): a name is never published unsafely. It also FAILS CLOSED before
# publishing if any artifact name contains a newline, and refuses any file not physically inside the
# sandbox. On any failure / timeout / signal it rolls back ONLY this call's own files (completed +
# in-flight) and NEVER removes the output directory (a rolled-back call that created it leaves it in place
# — usually empty; see the local .grokpub signal-window note in SECURITY.md — rather than win a
# reverse-timing race against a concurrent call about to publish there). The manifest
# lives in a separate control base grok is not given a path to (raises the bar against a temp-enumerating
# binary; not a jail; see SECURITY.md). grok's descendants are reaped ONLY while grok is still alive
# (signal / timeout, via a ps-walk on all shells, plus a VERIFIED process-group kill on sh/bash). After
# grok's own normal/nonzero exit the helper does NOT chase a detached descendant (no post-wait negative
# kill — the pgid could be reused); that cleanup is out of scope and needs an OS sandbox.
# Usage: grok_media /abs/brief.md /abs/out-dir   [GROK_MEDIA_TIMEOUT=secs, default 600; GROK_RELAY_MODEL=verified catalog id]
grok_media() (
  { set +eux; } 2>/dev/null
  model=${GROK_RELAY_MODEL:-grok-4.6}                         # same explicit, catalog-gated opt-in as grok_relay
  case "$model" in grok-4.5|grok-4.6|grok-4.7) ;; *) echo "grok_media: unsupported model id" >&2; exit 2 ;; esac
  _kids(){ for __k in $(ps -A -o pid=,ppid= 2>/dev/null | awk -v p="$1" '$2==p{print $1}'); do _kids "$__k"; echo "$__k"; done; }
  _killn(){ while IFS= read -r __q; do [ -n "$__q" ] && kill "-$1" "$__q" 2>/dev/null; done; }
  _tree(){ [ -n "${1:-}" ] || return 0; __L=$({ echo "$1"; _kids "$1"; }); printf '%s\n' "$__L" | _killn TERM; sleep 0.3; printf '%s\n' "$__L" | _killn KILL; }
  _ingit(){ __d=$(cd "$1" 2>/dev/null && pwd -P) || __d=$1; while [ -n "$__d" ] && [ "$__d" != / ]; do [ -e "$__d/.git" ] && return 0; __d=$(dirname "$__d"); done; return 1; }
  _reappg(){ [ "${pgok:-0}" = 1 ] && [ -n "${1:-}" ] && { kill -TERM "-$1" 2>/dev/null; sleep 0.2; kill -KILL "-$1" 2>/dev/null; }; return 0; }  # reap grok's process GROUP (sh/bash; no-op on zsh/dash)
  # Roll back ONLY this call's OWN files: completed ($published) + the in-flight one ($pending, set ONLY
  # after we create it, so it can never name a pre-existing/concurrent file) + the temp. NEVER remove the
  # output directory: a concurrent cooperative call may have created it or be about to publish into it, so
  # a rolled-back call that created the dir leaves it in place (usually empty) rather than risk a
  # reverse-timing rmdir that breaks the other call.
  _rollback(){
    printf '%s' "$published" | while IFS= read -r __p; do [ -n "$__p" ] && rm -f "$__p" 2>/dev/null; done
    # in-flight: remove $pending ONLY if it is the file WE just created — proven by sharing our live
    # temp's inode (a hard link; `-ef`). A pre-existing/concurrent file at that name has a DIFFERENT inode
    # and is left untouched. ($curtmp is kept alive until $dest is recorded in $published, so this check
    # is valid across the window between the ln and the record.)
    [ -n "${pending:-}" ] && [ -n "${curtmp:-}" ] && [ "$pending" -ef "$curtmp" ] 2>/dev/null && rm -f "$pending" 2>/dev/null
    [ -n "${curtmp:-}" ] && rm -f "$curtmp" 2>/dev/null
    return 0
  }
  { [ -n "${1:-}" ] && [ -n "${2:-}" ]; } || { echo "grok_media: usage: grok_media BRIEF-FILE OUTPUT-DIR" >&2; exit 2; }
  brief="$1"; out="$2"
  __nl=$(printf '\nx'); __nl=${__nl%x}                       # a single literal LF (command substitution can't carry one directly)
  case "$brief$out" in *"$__nl"*) echo "grok_media: a path argument contains a newline — refusing before any file is created (fail-closed)" >&2; exit 2 ;; esac  # a newline in OUTPUT-DIR would split one path into two rollback targets in the newline-delimited $published list
  [ -r "$brief" ] || { echo "grok_media: brief not readable: $brief" >&2; exit 2; }
  briefdata=$(cat "$brief") || { echo "grok_media: cannot read brief: $brief" >&2; exit 2; }
  [ -n "$briefdata" ] || { echo "grok_media: brief is empty: $brief" >&2; exit 2; }
  case "$out" in /*) ;; *) out="$(pwd)/$out" ;; esac         # absolutise output before any cd
  out_pre=1; [ -d "$out" ] || out_pre=0                      # did the output dir exist before this call?
  mkdir -p "$out" || { echo "grok_media: cannot create output dir: $out" >&2; exit 2; }
  grokbin=$(command -v grok 2>/dev/null || true)
  [ -n "$grokbin" ] || { echo "grok_media: grok not found on PATH" >&2; exit 127; }
  key="${XAI_API_KEY:-${GROK_CODE_XAI_API_KEY:-}}"
  if [ -z "$key" ]; then
    ap="${GROK_AUTH_PATH:-${GROK_HOME:-$HOME/.grok}/auth.json}"
    case "$ap" in /*) ;; *) [ "$(pwd)" -ef . ] || { echo "grok_media: the working directory's name contains a newline — refusing to absolutise a relative auth path against it (command substitution would strip that newline and silently name a SIBLING directory's credential)" >&2; exit 1; }; ap="$(pwd)/$ap" ;; esac          # absolutise before any cd
    { [ -f "$ap" ] && [ -r "$ap" ]; } || { echo "grok_media: no readable auth FILE at $ap — run 'grok login', or set XAI_API_KEY" >&2; exit 1; }   # -f, not just -r: a GROK_AUTH_PATH that names a directory (a typo dropping /auth.json) satisfies -r and both identity checks below, and would grant that directory's PARENT
  fi
  to=${GROK_MEDIA_TIMEOUT:-600}; case "$to" in ''|*[!0-9]*) to=600 ;; esac; [ "$to" -gt 0 ] || to=600
  base=$(mktemp -d "${TMPDIR:-/tmp}/grok-ctl.XXXXXX") || { echo "grok_media: mktemp failed" >&2; exit 1; }    # CONTROL (manifest); grok never told this path
  child=""; wd=""; published=""; curtmp=""; pending=""; pgok=0
  trap 'rm -rf "$base" "${sbx:-}" 2>/dev/null' EXIT
  trap 'trap - INT TERM HUP EXIT; [ -n "$child" ] && { _tree "$child"; _reappg "$child"; }; [ -n "$wd" ] && _tree "$wd"; _rollback; rm -rf "$base" "${sbx:-}" 2>/dev/null; exit 130' INT TERM HUP
  sbx=$(mktemp -d "${TMPDIR:-/tmp}/grok-sbx.XXXXXX") || { echo "grok_media: mktemp failed" >&2; exit 1; }
  hm="$sbx/home"; gkh="$sbx/grok"; iso="$sbx/cwd"; tmp="$sbx/tmp"
  mkdir -p "$hm" "$gkh" "$iso" "$tmp" || { echo "grok_media: mkdir failed" >&2; exit 1; }
  _ingit "$iso" && { echo "grok_media: working dir is inside a git worktree (TMPDIR points into a repo?) — aborting" >&2; exit 1; }
  printf '%s' '[features]
telemetry = false
[telemetry]
trace_upload = false
[folder_trust]
enabled = false
[cli]
auto_update = false
use_leader = false
[harness]
disable_codebase_upload = true
[compat.claude]
skills = false
rules = false
agents = false
mcps = false
hooks = false
sessions = false
[compat.cursor]
skills = false
rules = false
agents = false
mcps = false
hooks = false
sessions = false
[compat.codex]
skills = false
rules = false
agents = false
mcps = false
hooks = false
sessions = false
' > "$gkh/config.toml" || { echo "grok_media: could not write config" >&2; exit 1; }
  [ -s "$gkh/config.toml" ] || { echo "grok_media: config incomplete" >&2; exit 1; }
  if [ -z "$key" ]; then                                     # subscription on grok 1.0.x: the seatbelt is KERNEL-enforced, so plain `strict` denies reading $ap outside the sandbox. Grant ONLY the auth DIRECTORY: grok persists a refreshed token with temp+rename (needs directory write), and a rotating refresh token that cannot be persisted silently kills the login — read_only is NOT a safe substitute (see SECURITY.md). An unappliable CUSTOM profile makes grok refuse to start (fail closed, verified on 1.0.3); a built-in profile only warns and runs unenforced, so the API-key branch's plain strict is best-effort.
    [ "$(printf '%s' "$ap" | wc -l | tr -d ' ')" = 0 ] || { echo "grok_media: newline in auth path" >&2; exit 1; }   # BEFORE resolving: command substitution strips trailing newlines, so a newline-named dir would otherwise silently resolve to its newline-free sibling
    apd=$(cd "$(dirname "$ap")" 2>/dev/null && pwd -P) || { echo "grok_media: auth directory not readable: $(dirname "$ap")" >&2; exit 1; }   # PHYSICAL path: a symlinked or ../-laden auth dir cannot smuggle a broader grant past the bounds below
    [ "$apd/${ap##*/}" -ef "$ap" ] || { echo "grok_media: auth dir '$apd' does not hold $ap — refusing to grant a directory that is not the credential's own" >&2; exit 1; }   # IDENTITY, not mere readability: -ef compares inode+device, so a decoy of the same name in a newline-free sibling (reached when the RESOLVED path loses a trailing newline) cannot satisfy it
    [ "$apd" -ef "$(dirname "$ap")" ] || { echo "grok_media: resolved auth dir '$apd' is not the directory $ap lives in — refusing (a trailing newline was stripped from the resolved path, so this names a sibling)" >&2; exit 1; }   # DIRECTORY identity: the strongest form of the invariant. -ef accepts hard links and follows symlinks, so a same-inode alias of the credential planted in the newline-free sibling can satisfy the FILE check below — comparing the directories themselves cannot be spoofed that way.
    __hp=$(cd "$HOME" 2>/dev/null && pwd -P) || __hp="$HOME"
    [ "$apd" = "/" ] && { echo "grok_media: refusing to grant / as the auth dir" >&2; exit 1; }   # belt-and-suspenders: the home bound below already rejects / (its %/ pattern becomes /*), and THAT bound is mutation-pinned
    case "$__hp/" in "${apd%/}"/*) echo "grok_media: auth dir '$apd' contains your home directory — too broad to grant; point GROK_AUTH_PATH at a dedicated dir (see SECURITY.md)" >&2; exit 1 ;; esac   # rejects $HOME, EVERY ancestor of it (/Users, /home, ...), and / itself (%/ makes the pattern /*)
    { [ -e "$apd/.git" ] || { [ -d "$apd/objects" ] && [ -d "$apd/refs" ] && [ -e "$apd/HEAD" ]; }; } && { echo "grok_media: auth dir '$apd' is a git repository (worktree or bare) — refusing to grant it" >&2; exit 1; }
    case "$apd" in *[[:cntrl:]]*) echo "grok_media: resolved auth dir holds a control character — refusing (it would land in the TOML unescaped; the newline pre-check above only sees the RAW path, so a symlink into a directory whose NAME contains an LF resolves with that LF mid-string)" >&2; exit 1 ;; esac
    case "$apd" in *'"'*|*'\'*) echo "grok_media: TOML-unsafe character in auth dir" >&2; exit 1 ;; esac
    case "$apd" in *'*'*|*'?'*|*'['*) echo "grok_media: auth dir '$apd' holds a sandbox metacharacter (* ? [) — grok reads a TRAILING /* or /** as the PARENT directory (so a dir named * would silently widen the grant one level, past the bounds above) and skips any other glob entry; refusing" >&2; exit 1 ;; esac
    __tb=$(printf '\t'); case "$apd" in ' '*|*' '|"$__tb"*|*"$__tb") echo "grok_media: auth dir has leading/trailing whitespace — grok skips such an entry, leaving the credential ungranted; refusing" >&2; exit 1 ;; esac
    printf '[profiles.relayauth]\nextends = "strict"\nread_write = ["%s"]\n' "$apd" > "$gkh/sandbox.toml" || { echo "grok_media: could not write sandbox profile" >&2; exit 1; }
    [ -s "$gkh/sandbox.toml" ] || { echo "grok_media: sandbox profile incomplete" >&2; exit 1; }
  fi
  if ( set -m ) 2>/dev/null; then set -m 2>/dev/null; fi   # enable monitor mode where allowed so the grok job gets its OWN process group (sh/bash); pgok is set below ONLY after verifying grok is that group's leader   # per-job process groups? sh/bash: yes (grok becomes a group leader, so its descendants are reapable even after it exits/reparents); zsh/dash: no (documented limit)
  mt="image_gen,image_edit,image_to_video,reference_to_video"
  if [ -n "$key" ]; then
    ( cd "$iso" && exec env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$hm" GROK_HOME="$gkh" TMPDIR="$tmp" TERM=dumb \
        GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_WORKSPACE_DATA_COLLECTION_DISABLED=true XAI_API_KEY="$key" \
        "$grokbin" -p "$briefdata" -m "$model" --disable-web-search --sandbox strict --tools "$mt" --disallowed-tools search_tool,use_tool ) >/dev/null 2>&1 &
  else
    ( cd "$iso" && exec env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$hm" GROK_HOME="$gkh" TMPDIR="$tmp" TERM=dumb \
        GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_WORKSPACE_DATA_COLLECTION_DISABLED=true GROK_AUTH_PATH="$ap" \
        "$grokbin" -p "$briefdata" -m "$model" --disable-web-search --sandbox relayauth --tools "$mt" --disallowed-tools search_tool,use_tool ) >/dev/null 2>&1 &
  fi
  child=$!
  __pg=$(ps -o pgid= -p "$child" 2>/dev/null | tr -d ' '); [ -n "$__pg" ] && [ "$__pg" = "$child" ] && pgok=1   # negative-kill ONLY if grok is VERIFIED to be its own process-group leader; false on dash (job control off) / zsh (set -m rejected) -> pgok stays 0, so no unverified process-group kill
  ( __n=0; __max=$((to * 5)); [ "$__max" -gt 0 ] || __max=1
    while [ "$__n" -lt "$__max" ]; do kill -0 "$child" 2>/dev/null || exit 0; sleep 0.2; __n=$((__n + 1)); done
    _tree "$child"; _reappg "$child"; exit 77 ) &
  wd=$!
  while kill -0 "$child" 2>/dev/null; do sleep 0.2; done
  wait "$child" 2>/dev/null; rc=$?; child=""                 # take grok's exit code, then IMMEDIATELY forget the PID: NO negative process-group kill post-wait (pgid could be reused), and no _tree ever on a stale PID
  wait "$wd" 2>/dev/null; wdrc=$?; wd=""
  [ "$wdrc" = 77 ] && { echo "grok_media: timed out after ${to}s" >&2; rc=124; }
  # Enumerate this call's artifacts. FIRST fail CLOSED if any artifact name contains a newline: a
  # newline-delimited manifest would otherwise let such a name smuggle a second path (e.g. a caller-CWD
  # file) into the publish loop. Use a NUL-delimited find and count embedded newlines; if any, refuse to
  # publish (nothing written yet). Manifest lives in $base (grok never given that path); the pre-existing
  # one is removed first so a planted symlink can't redirect the write (pre-planting defeated; a same-UID
  # enumerator that wins the rm/create race is out of scope — needs an OS sandbox; see SECURITY.md).
  rm -f "$base/manifest" "$base/manifest0" 2>/dev/null
  find "$hm" "$gkh" "$iso" "$tmp" -type f \( -name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.webp' -o -name '*.mp4' -o -name '*.mov' \) -print0 > "$base/manifest0" 2>/dev/null
  if [ "$(tr -dc '\n' < "$base/manifest0" 2>/dev/null | wc -c | tr -d ' ')" != 0 ]; then
    echo "grok_media: refusing to publish — an artifact name contains a newline (fail-closed)" >&2
    _rollback; exit 3
  fi
  tr '\0' '\n' < "$base/manifest0" > "$base/manifest" 2>/dev/null   # no embedded newlines remain -> safe to read line-by-line
  sbxreal=$(cd "$sbx" 2>/dev/null && pwd -P) || sbxreal="$sbx"   # physical sandbox root for containment
  fail=0
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    [ ! -L "$f" ] || continue                                  # never a symlink
    [ -f "$f" ] || continue                                    # regular files only (skips FIFO/dir + newline-split fragments)
    fdir=$(cd "$(dirname "$f")" 2>/dev/null && pwd -P) || continue
    case "$fdir/" in "$sbxreal"/*) ;; *) continue ;; esac      # MUST be physically inside the sandbox: a newline-split manifest
                                                               # fragment resolving to the caller's CWD (or anywhere else) is
                                                               # refused, so no unrelated file is ever copied into OUTPUT-DIR
    curtmp=$(mktemp "$out/.grokpub.XXXXXX" 2>/dev/null) || { fail=1; break; }   # temp IN $out (same fs as dest)
    cat "$f" > "$curtmp" 2>/dev/null || { fail=1; break; }     # copy full content; dest not yet visible
    b=${f##*/}; dest="$out/$b"; n=1
    while :; do
      pending="$dest"                                          # record intended dest BEFORE the ln (closes the ln-success->record window); rollback verifies OWNERSHIP by inode, so a failed ln on a pre-existing name is safe
      if ln "$curtmp" "$dest" 2>/dev/null; then break; fi       # ATOMIC + no-clobber + no-follow; on success $dest and $curtmp share an inode
      pending=""                                               # ln failed -> we did NOT create $dest
      if [ -e "$dest" ] || [ -L "$dest" ]; then                 # name taken (incl. a symlink) -> next free name
        case "$b" in *.*) dest="$out/${b%.*}-$n.${b##*.}" ;; *) dest="$out/$b-$n" ;; esac
        n=$((n + 1)); [ "$n" -gt 9999 ] && { fail=1; break; }; continue
      fi
      # ln failed with the name FREE -> the OUTPUT-DIR filesystem has no hard-link support. POSIX shell
      # has no atomic, no-clobber, NO-FOLLOW way to publish without a hard link (reserve-then-fill re-opens
      # the path and can follow a swapped symlink; mv clobbers), so FAIL CLOSED — never publish unsafely.
      # Put OUTPUT-DIR on a hard-link-capable fs (APFS/ext/xfs/tmpfs...).   [NO-HARDLINK-FAILCLOSED]
      fail=1; break
    done
    [ "$fail" = 1 ] && { [ -n "$curtmp" ] && rm -f "$curtmp" 2>/dev/null; curtmp=""; break; }
    published="$published$dest
"                                                            # record dest BEFORE dropping curtmp, so rollback always covers it (via $published or the -ef in-flight check)
    [ -n "$curtmp" ] && rm -f "$curtmp" 2>/dev/null; curtmp=""  # drop the temp link (dest keeps the inode)
    pending=""                                                 # dest now recorded in $published
  done < "$base/manifest"
  if [ "$fail" = 1 ] || [ "$rc" != 0 ] || [ -z "$published" ]; then
    _rollback
    if [ "$rc" = 124 ]; then exit 124; fi                      # timeout keeps its OWN distinct code (message already printed)
    if [ "$fail" = 1 ]; then echo "grok_media: could not publish into $out — rolled back this call's output" >&2
    elif [ "$rc" != 0 ]; then echo "grok_media: grok exited $rc — rolled back this call's output" >&2
    else echo "grok_media: grok produced no media artifact" >&2; fi
    exit 3
  fi
  printf '%s' "$published"
  exit 0
)
```

Why it's built this way:

- **Hermetic child environment (`env -i` allowlist).** grok is launched with `env -i` plus an explicit
  allowlist — only `PATH` (a minimal `/usr/bin:/bin:/usr/sbin:/sbin`), `HOME`, `GROK_HOME`, `TMPDIR`,
  `TERM`, the telemetry-off master switches, and exactly ONE auth var are passed. Everything else in
  your shell is dropped before grok sees it: your unrelated secrets (`AWS_*`, `GITHUB_TOKEN`, other
  providers' keys) AND grok's own behaviour-changing overrides — endpoint/gateway/proxy redirects
  (`XAI_API_BASE_URL`, `GROK_XAI_API_BASE_URL`, `GROK_GATEWAY_URL`, `GROK_CLI_CHAT_PROXY_BASE_URL`),
  the auth-provider **command** `GROK_AUTH_PROVIDER_COMMAND` (which grok would otherwise *execute* to
  fetch credentials), `GROK_LOG_FILE`, `GROK_MANAGED_CONFIG*`, `GROK_AGENT_ENV*`, and the
  `GROK_<VENDOR>_*_ENABLED` compat toggles. It is an allowlist, not a blocklist: new grok env knobs are
  dropped by default, so the wrapper never has to enumerate all ~150 `GROK_*` / `XAI_*` vars the source
  reads (a blocklist would silently miss any it forgot).
- **Empty synthetic `HOME`** blocks the Claude/Cursor/Codex compat scan. Those scanners resolve
  `~/.claude` / `~/.cursor` / `~/.codex` from `$HOME` (source-verified in the open-sourced tree), so an
  empty `HOME` means there is nothing there to scan or send. Verify on your own machine (empty `HOME` +
  empty temp `GROK_HOME`, auth via `GROK_AUTH_PATH`): `HOME="$(mktemp -d)" GROK_HOME="$(mktemp -d)"
  GROK_AUTH_PATH=~/.grok/auth.json grok inspect` should list zero `.claude` / `.cursor` / `.codex`
  instruction / skill / MCP / hook entries.
- **Clean temporary `GROK_HOME`** (a temp dir, NOT your real `~/.grok`) blocks grok's OWN globals.
  grok's native `~/.grok/AGENTS.md` / skills / hooks / MCP load from `$GROK_HOME` (source-verified:
  the loader always scans `grok_home()`), so pointing `GROK_HOME` at an empty temp stops them loading
  into the turn — the improvement over the earlier design, which used the real `~/.grok` and therefore
  still loaded `~/.grok/AGENTS.md`. The minimal `config.toml` written into that temp also pins
  `[features] telemetry = false`, `[telemetry] trace_upload = false`, every `[compat.claude]` /
  `[compat.cursor]` / `[compat.codex]` cell `false`, and `[folder_trust] enabled = false` (so a
  headless `-p` run in the fresh dir isn't gated) — all source-recognised keys (`xai-grok-config` /
  `xai-grok-telemetry` / `xai-grok-tools`). It also writes `[harness] disable_codebase_upload = true`,
  which is **NOT** in the audited source: the config loader parses to a lenient `toml::Value`
  (`loader.rs`), so an unknown key is accepted-then-ignored (`serde_ignored`) — it does nothing on this
  source and cannot void the other keys. It is kept ONLY as **binary-observed defense-in-depth**; the
  real codebase-upload defence is the empty non-git CWD below, not this key. grok's precedence is
  `env > config` (`flags.rs`; `TelemetryConfig::apply_env_overrides`), so a config pin alone is not
  authoritative — but under the hermetic `env -i` there are no inherited telemetry/upload/endpoint vars
  left to outrank it, and the three master switches are additionally forced off explicitly.
- **Auth without the wrapper touching your credential store.** Subscription login → `GROK_AUTH_PATH`
  points at your REAL `auth.json`, resolved with grok's own precedence
  (`GROK_AUTH_PATH` → `${GROK_HOME:-$HOME/.grok}/auth.json`; source: `auth/manager.rs:296` +
  `paths.rs` `grok_home()`) and absolutised before any `cd`; grok reads and refreshes it in place, and
  the wrapper never reads, parses, copies, hashes, or syncs it. API key → `XAI_API_KEY` (or legacy
  `GROK_CODE_XAI_API_KEY`); no auth file is touched. The two branches are mutually clean by
  construction: under `env -i` the subscription branch passes ONLY `GROK_AUTH_PATH` (so higher-priority
  inline `GROK_AUTH`, plus `XAI_API_KEY` / `XAI_ROOT` / `XAI_USER`, are all absent), and the API-key
  branch passes ONLY `XAI_API_KEY` (so `GROK_AUTH_PATH` / `GROK_AUTH` / `GROK_DISABLE_API_KEY_AUTH` are
  all absent). Missing/unreadable subscription auth fails closed (no grok call). `set +eux` disables
  xtrace inside the subshell, so a `set -x` caller can never trace the key onto stderr.
- **Empty non-git working dir + tool restriction** is belt-and-suspenders against the unverifiable
  binary: a text relay needs no tools, so `grok_relay` denies all (`--deny '*'`), and even if the
  shipped binary diverged from the audited source there is no repo in the working dir to bundle. The
  dir is its own clean temp (separate from `HOME` and `GROK_HOME`), and the wrapper **verifies it sits
  outside any git worktree** by walking up for a `.git` — it does **not** trust `TMPDIR`: if `TMPDIR`
  points into a repo, the call aborts rather than run grok inside your tree. `grok_media` swaps
  `--deny '*'` for a media-only `--tools` allow-list, plus `--disallowed-tools search_tool,use_tool` to
  strip the always-on MCP meta-tools (binary-observed on 0.2.101: `image_gen` still runs under those
  flags). grok runs in the empty temp CWD, never your output dir; `grok_media` writes media under the
  temp `GROK_HOME` session dir (source: `paths.rs` `sessions_cwd_dir` = `grok_home()/sessions/…`), then
  publishes only this call's artifacts by copying each into a temp in the output dir and **hard-linking**
  it into place — the ONE atomic, no-clobber, no-follow publish primitive. A no-hardlink filesystem
  **fails closed** (no `mv`, no reserve-then-fill — a reopen-by-path could follow a swapped symlink). It
  also fails closed before publishing on any newline-in-name, and refuses any file not physically inside
  the sandbox (a newline-split manifest fragment pointing outside is refused). The answer file (relay)
  and the media manifest live in a **separate control base** grok is never handed a path to, read/written
  only after a regular-file/no-symlink check and an `rm`-of-any-pre-existing — which neutralises a
  symlink/FIFO planted ahead of the operation and raises the bar against a temp-enumerating binary, but
  is **not a jail**: a same-UID binary that wins the check/open race needs an OS sandbox to stop (see
  SECURITY.md). On any failure / timeout / signal the publish rolls back ONLY this call's own files
  (completed + in-flight) and **never removes the output dir** (a rolled-back call that created it leaves
  it in place — usually empty; see the local `.grokpub` signal-window note in SECURITY.md — avoiding a
  reverse-timing race with a concurrent call about to publish there).
- **Subshell + real watchdog + process-tree cleanup.** Each helper is a subshell `name() ( … )` with
  `set +eux` so it never inherits the caller's `errexit` / `nounset` / `xtrace`; everything lives under
  one `mktemp -d` base with the `EXIT` trap armed **before** any sub-dir is created (a mid-setup
  failure won't leave a temp dir behind). grok runs under a **real watchdog timeout** (`GROK_RELAY_TIMEOUT`,
  default 300s; `GROK_MEDIA_TIMEOUT`, default 600s); on timeout or on `INT` / `TERM` / `HUP` the helper
  reaps grok's **process tree** (child + any grandchildren, via a `ps`-walk) and removes the base
  — no orphaned process, no leftover temp dir. (A `Ctrl-C` in the foreground also reaches grok directly
  through the terminal's process group.)
- Set **`XAI_API_KEY`** (metered) to skip the subscription login entirely — then no auth file is read
  at all. Full background and the source-audit detail are in [SECURITY.md](SECURITY.md).

## Preflight: is the model available?

Before attempting a model, confirm its CLI is installed AND authenticated. Skip any model that
fails the check — never brute-force a missing binary, retry with different flags, or silently
substitute a different model to fill the gap.

| Model | Binary check | Auth / plan check |
|-------|--------------|-------------------|
| Kimi K3.1 Pro (default) / K3.1 Pro Highspeed / K3 | `command -v kimi` AND `kimi --version` prints a bare version such as `2.1.1`. The archived Python `kimi-cli` prints `kimi, version 1.x` and cannot run this lane | `kimi doctor` validates configuration but not OAuth. Let the requested call fail once if the session is absent, then ask the user to run `kimi login`; never inspect or copy Kimi's token files |
| GPT (Codex) | `command -v codex` | fails fast with an auth error when logged out (`codex login`). The only GPT model in this skill is `gpt-6.3-astra`: every recipe pins it with `-c model="gpt-6.3-astra"`. Require that exact slug in this account's `codex debug models` JSON catalog. If it is not listed, skip the GPT lane; do not substitute an older GPT id. Bundled since the 0.177.3 release; older CLIs can get it from the refreshed account catalog (seen on 0.177.1). Do not run `codex models` — on 0.144 that starts an interactive prompt. |
| GLM via OpenCode | `command -v opencode` AND `opencode --version` prints a version (an old CLI binary can be killed silently by macOS; the desktop app does not update it — see [references/cli-reference.md](references/cli-reference.md)) | `opencode auth list` shows a Z.AI credential |
| GLM via ZCode | `command -v zcode` (add a PATH wrapper if only the app is installed) | `~/.zcode/cli/config.json` exists or `ZCODE_API_KEY` is set. `zcode login` is currently broken, and app 3.14.5 needs a small symlink shim before any call works (error `无法定位 CLI ZCode Built-in Provider Config`, "cannot locate the built-in provider config") — see [references/cli-reference.md](references/cli-reference.md) |
| Grok | `command -v grok` | Run `grok models` (catalog fetch, no model turn). A model list proves the CLI authenticated, even with a stale "not authenticated" header, but it does **not** prove `grok-4.7` access: require an exact `grok-4.7` entry under `Available models:` before setting `GROK_RELAY_MODEL=grok-4.7` for either helper. Otherwise retain the 4.6 default only if the list has `grok-4.6`, or set `GROK_RELAY_MODEL=grok-4.5` if only 4.5 is listed. If none is listed, skip the Grok lane; never guess a pin. With no model list, follow [the auth ladder](references/cli-reference.md). |
| Gemini via Antigravity | `command -v agy`; `agy --version` (print-mode behavior changed in 1.3.x, in 1.5.7 headless runs began to start in Auto mode, which edits files, and in 1.5.16 runs began to load `~/.agents/skills`; agy updates itself, so record the version with results) | `agy models` lists the model menu when logged in. The menu differs per plan and changes often: per 9to5Google (2026-11-23) Gemini 4 Carbon came to paid AI Pro, Hydrogen is promised to all users, and Gemini 4 Argon and Gemini 3.8 Flash leave Antigravity on 2026-11-30. Check it on the account you use; the default model comes from the user's Antigravity config |
| Claude | `command -v claude`; `claude --version` | `claude-opus-5-6` and `claude-sonnet-5-6` require Claude Code 2.1.354+, `claude-fable-5-2` 2.1.321+, `claude-haiku-5-5` 2.1.293+, `claude-sonnet-5-5` 2.1.284+ and `claude-opus-5-5` 2.1.280+ (2.1.260 returns HTTP 400). Confirm signed-in status on the intended profile and the actual `modelUsage` id after a bounded run. Keep the compliance gate below. |

Rules:
- Example model ids in this skill are copy-paste pins, not a live menu. On this machine, run
  `sh scripts/print-model-catalog.sh` (catalog-only: `codex debug models`, `agy models`,
  `grok models`). Do not run `codex models` — on 0.144 that starts a session.
- `grok_relay` and `grok_media` default to `grok-4.6` for existing accounts. Set
  `GROK_RELAY_MODEL=grok-4.7` only after this login's `Available models:` block lists that
  exact id. If it lists 4.5 but not 4.6/4.7, use `GROK_RELAY_MODEL=grok-4.5`.
  An unsupported id fails before launching Grok; model presence is checked by the operator
  against the authenticated catalog, not inferred from the published launch date.
- Missing binary or failed auth means that model is unavailable. Report it plainly ("Grok CLI not
  installed / not logged in — skipping") and continue with the models that ARE available.
- If the user asked for ONLY an unavailable model, stop and ask how to proceed (install it, or
  use an available one). Do not quietly answer with a different model.
- No subscription / plan makes the run error quickly — surface that error, do not keep retrying.
- GLM has two first-class setups — use whichever the user already has: OpenCode (standalone
  terminal agent) or the ZCode desktop app's bundled `zcode` command. `zcode` ships INSIDE the
  app; there is no separately installable ZCode CLI, and the npm packages named `zcode` /
  `zcode-cli` are unrelated third-party stubs — never install them.
- **Kimi OAuth and OpenCode/Z.AI auth are separate credential stores.** `kimi login` signs the
  native Kimi CLI into a Kimi account; `opencode auth login` manages OpenCode providers for the
  GLM lane. Never copy tokens between them, and never log out of one CLI to switch the other.
- With no Kimi model named, use `HEADLESS_RELAY_KIMI_MODEL` if nonempty, otherwise
  `kimi-code/k3.1-pro`. Highspeed is opt-in. An explicit native alias takes precedence.
  An explicit "K3" / "Kimi K3" means `kimi-code/k3`, never K3.1 Pro. K3 and K3 256K retire
  from the Kimi Code Plan on **2026-12-18 20:00 UTC+8** (12:00 UTC). From then on, stop
  before calling either retired model, even via an override. Tell the user it is retired
  and offer K3.1 Pro instead; do not switch without consent.
  The K3.1 aliases come from the [model page](https://www.kimi.com/code/docs/en/kimi-code/models.html)
  and [kimi-code source](https://github.com/MoonshotAI/kimi-code/blob/2c23a7cce15492b98874c4aa4d1d850dec0cfee1/packages/oauth/src/managed-kimi-code.ts#L214-L216)
  and are not yet live-verified. A wrong alias can silently run K2.8 Preview without thinking.
  This override never changes GLM: retain the independent OpenCode Coding Plan model selection.
- **Headless Kimi preflight**, including generic requests and Party Mode: run this Bash check
  as one pipeline. Never display, log or save the raw JSON: `providers` can contain credentials.

```bash
(
  set -o pipefail &&
  kimi_aliases=$(kimi provider list --json 2>/dev/null | python3 -I -c 'import json,sys; print(json.dumps(list(json.load(sys.stdin)["models"].keys())))' 2>/dev/null) &&
  printf '%s\n' "$kimi_aliases"
)
```

Run the lane only on success with the exact selected alias in the JSON array of `models` keys.
Otherwise skip Kimi and report “alias missing” or “alias check failed”; never substitute another
alias. Humans can use `/model` interactively. This [source-derived check](https://github.com/MoonshotAI/kimi-code/blob/2c23a7cce15492b98874c4aa4d1d850dec0cfee1/apps/kimi-code/src/cli/sub/provider.ts#L123-L135)
is not live-verified. It shows only what is configured for the account, not entitlement or which
model served a request. Neither `kimi -p` JSONL nor the helper reports the served model.

## Custom targets

Users can connect additional one-shot model CLIs — local models (Ollama, LM
Studio, Apple MLX) or other providers — by declaring them in
`~/.agents/relay-targets.json`. Read
[references/custom-targets.md](references/custom-targets.md) the first time a
session needs the target list: each entry carries its own binary/auth preflight
and an invoke template, and joins every flow in this skill (offers, consensus
bursts) as a first-class lane. The preflight and compliance rules above apply to
custom targets unchanged. **If a custom target wraps a CLI that runs an agent in the
caller's working directory, treat it like any cloud agent — it can transmit whatever
it reads, so relay only the prompt, never point it at the repo.** The registry is
user-authored configuration: only read it — never create, edit, or repair it on the
user's behalf.

## Compliance gate: check the orchestrator and the target

This skill is portable — it may run inside Claude Code, Codex CLI, or an OpenClaw / Nous
Research (Hermes) agent whose main model is anything. Before any handoff, two independent checks.

### Check 1 — do not hand off to the model you already are

Reaching a *different* provider's model is what needs a headless CLI. Reaching the SAME provider
(for fresh context or to delegate a subtask) should use the orchestrator's native subagent:
cheaper, no subprocess, and it stays inside the harness's own session accounting.

| Orchestrator | Same-provider model | Other-provider model |
|--------------|---------------------|----------------------|
| Claude Code | Agent tool subagent; inherit only when the parent already runs the target variant | headless CLI |
| Codex CLI | Codex native subagents (`[agents]` config; ask "spawn one agent per…") | headless CLI |
| OpenClaw / Hermes / other | the harness's own subagent / task mechanism | headless CLI |

So a Codex-driven session that wants GPT should spawn a Codex subagent, not nest `codex exec`.
It reaches Claude/GLM/Grok only through a headless CLI — subject to Check 2.

### Check 2 — the target model's provider terms bind you

Reaching another provider's model is governed by THAT provider's terms, and being a non-native
harness (Codex, OpenClaw, Hermes) is exactly the trigger.

| Target | Constraints from a non-native harness |
|--------|----------------------------------------|
| Claude | Graded gate. HARD bans: reusing subscription OAuth in a non-Anthropic client (blocked April 2026 — foreign clients need a metered API key), reverse-engineering the harness/auth, and competing-model development (Commercial Terms D.4). TOLERATED today: shelling out to the genuine first-party `claude -p` with the user's own login at occasional second-opinion volume — Anthropic's pool split that would meter this was paused June 2026; keep volume low, avoid always-on pipelines on a Pro/Max plan. Fable 5 hands frontier-LLM-dev tasks to Opus 4.8 (visible fallback). Detail: [references/anthropic-terms.md](references/anthropic-terms.md) |
| GPT (Codex) | ChatGPT-plan OAuth from third-party harnesses is officially permitted (May 2026, OpenClaw explicitly endorsed). Plan credentials reach OpenAI models only. Using Output to develop competing models is banned (ToU, Jan 2026). |
| Grok | xAI Acceptable Use Policy + Enterprise ToS prohibit using the Service or Output to develop competing models, and ban scraping, reselling, or distilling Output. |
| Gemini (Antigravity) | Gemini API Additional Terms (updated March 2026) prohibit using the Services to develop models that compete with them, and ban reverse engineering / extracting / replicating components including model weights. Note the agy model menu also serves Claude and GPT-OSS models under Google's platform terms. |
| GLM | Coding Plan is limited to officially supported tools — Claude Code, OpenCode, OpenClaw, and Hermes Agent are all on the current list. Open-weight (MIT), no sharp competing-model clause, but quota / fair-use enforcement is aggressive. |
| Kimi K3.1 Pro (default) / K3.1 Pro Highspeed / K3 | Kimi Code explicitly supports Kimi CLI, OpenCode, OpenClaw, and other agent frameworks, but subscription use must remain personal and interactive. Conservatively limit this lane to user-triggered relays; cron jobs, batch/data-annotation pipelines, account/API resale, reverse proxies, and client-identity spoofing are not allowed. Use the metered Kimi Platform for automation. |

Two rules hold regardless of orchestrator. First, check the target provider's stance on
subscription auth from non-native harnesses: Anthropic blocks foreign CLIENTS on subscription
creds (metered API key for those) while currently tolerating occasional calls into the genuine
`claude -p` binary; OpenAI explicitly permits plan OAuth in third-party harnesses; Z.ai ties
the plan to its supported-tools list. Second, never use any model to build or train a
competing model or to reverse-engineer a harness. A Nous Research / Hermes agent working on
Hermes models is therefore barred from the Claude AND Grok branches for that work; GLM
(open-weight, and Hermes Agent is officially supported) is the most permissive target.

## Copy-paste baseline commands

For Codex, GLM, Gemini, and Claude these are minimal forms — the model reasons over the prompt
text you give it. Codex's default sandbox is read-only with no network; GLM/Gemini/Claude run
agentic but were wire-verified not to upload your repo. **Grok goes through the `grok_relay` helper
(empty `HOME` + clean temp `GROK_HOME` so it can't read your other tools' config or grok's own global
rules; see the Grok section). It is still a cloud model — never present it as "read-only" or "local".**

Kimi was not part of that wire-test. Its `-p` mode is agentic, not read-only; use the
`kimi_relay` helper after explicit opt-in to the global exposure described above.

Define `claude_relay` once before using the generic Claude print-mode examples. With no non-empty
`HEADLESS_RELAY_CLAUDE_MODEL` override, it sends no `--model`: native Claude resolves its own
settings, project/local settings, environment, active config profile, and resumed session.
The helper does not read settings or require `jq`. A non-empty override is passed as exactly one
argument; it deliberately overrides native selection. Model ids are opaque strings:
The printable `[1m]` suffix is a model variant, not ANSI bold. ANSI control sequences start with
an ESC byte; never remove printable bracket suffixes from a model id.

Every Claude and Fable call runs under `scripts/relay_run.py`, so keep the whole skill directory
installed and set `HEADLESS_RELAY_ROOT` to its absolute path, as for the Kimi lane. The runner:

- **Deadline.** The call gets a real deadline (`HEADLESS_RELAY_CLAUDE_TIMEOUT`, default 600 s).
  Claude leads its own process group; at the deadline, or on INT/TERM/HUP, the whole group gets
  TERM, then KILL, before the leader is reaped (the `kimi_relay.py` pattern). A deadline returns
  124 and prints no answer; a signal returns 128+N.
- **Budget cap, by billing.** Claude Code "computes the dollar figure locally from token counts
  at list price" ([costs](https://code.claude.com/docs/en/costs), "Using the `/usage` command"),
  and `--max-budget-usd` is checked against that estimate: on 2.1.325 a subscription run stopped
  on a $0.0012 cap. On a subscription the figure is not a bill: "Claude Pro, Max, and Ultra
  subscribers have usage included in their subscription, so the session cost figure isn't
  relevant for billing purposes" (same page). So:
  - **Subscription login: no default cap.** A dollar cap would only stop useful runs early.
  - **Metered credentials: a default cap** (Claude $5, Fable council $2, Fable deep $5). The
    runner treats the child as metered when any of these is set (presence only; values are never
    read): `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`,
    `CLAUDE_CODE_USE_VERTEX`, `CLAUDE_CODE_USE_FOUNDRY`. They rank above a subscription login in
    Claude Code's [authentication precedence](https://code.claude.com/docs/en/authentication#authentication-precedence),
    and for the API key "In non-interactive mode (`-p`), the key is always used when present."
    An `apiKeyHelper` lives in settings files, which the runner does not read: set
    `HEADLESS_RELAY_CLAUDE_BILLING=api` for it (`subscription` forces the other way). When a run
    without a cap reports a credential source other than `none` in its `init` event, the runner
    warns on stderr.
  - **An explicit value always wins.** `HEADLESS_RELAY_CLAUDE_BUDGET_USD`,
    `HEADLESS_RELAY_FABLE_BUDGET_USD` and `HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD` apply in both
    cases; `0` or `none` means no cap. A `--max-budget-usd` the caller passes also wins.

  Claude Code checks the cap **after each model turn**: a multi-turn agentic run stops between
  turns, but a tools-off relay is one turn, so it finishes, overshoots the cap and only then
  reports `error_max_budget_usd` (and `--output-format json` returns an empty `result`). Verified
  on Claude Code 2.1.325: a $0.0012 cap ended at an estimated $0.0056 with no text in the JSON
  result. The runner then prints the last assistant text from the stream, says on stderr that the
  run **stopped on the budget cap**, and returns 4. For a tools-off call that text is the whole
  answer; with tools it can be an intermediate turn. The deadline is the real bound for a one-turn
  relay.
- **Progress.** It runs Claude with `--output-format stream-json --verbose` and prints a
  heartbeat on stderr every `HEADLESS_RELAY_HEARTBEAT` seconds (default 30, `0` = off): seconds
  elapsed, Claude's running thinking-token estimate (the `system`/`thinking_tokens` events),
  answer characters so far, and seconds since the last event. A growing thinking count is a
  lane that is thinking; no event for minutes is a lane that is stuck.
- **Output.** It prints what the caller asked for with `--output-format`: the final text by
  default, the final `result` object for `json` (the same object `--output-format json`
  prints), or every event for `stream-json`. Exit 0 with an empty answer is a failure (3).
- **Accounting.** After every run one stderr line gives the served model (from `modelUsage`,
  with its output tokens), duration, output tokens, `est_cost_usd=… (list-price estimate; plan
  usage on a subscription unless usage credits apply)` from `total_cost_usd`, and why the run
  stopped. Set `HEADLESS_RELAY_RECEIPT=/path/file.json` to also get those fields as JSON. A run
  killed at the deadline has no result event, so the CLI reports no estimate for it; the receipt
  keeps the thinking estimate and streamed characters.
- **stdin** is `/dev/null`, so a headless call never waits on an open pipe; put context in the
  prompt (command substitution of a file, as in the examples).
- **Setup (config directory).** Claude Code keeps one login, settings, CLAUDE.md, memory and
  session history per config directory; `CLAUDE_CONFIG_DIR` selects it. The child runs in the
  **same setup as the session that called it**: it inherits the variable, and the runner starts
  the `claude` binary itself, so a shell function or alias named `claude` cannot switch it. A bare
  `claude -p` typed in the agent's shell has no such protection: people with several setups often
  wrap `claude` in a function that resets `CLAUDE_CONFIG_DIR`, and the call then runs on another
  account with other rules. Use the helpers; for a one-off outside them write `command claude`.
  When the variable is set, the accounting line shows `config_dir=<path>` (home as `~`) and the
  receipt has `config_dir`; neither names a directory for the default setup. To pick a setup on
  purpose, for example from a harness that is not Claude Code, set it in a subshell:
  `(export CLAUDE_CONFIG_DIR="$HOME/.claude-2"; claude_relay -p "...")`, or `unset` it there for
  the default setup. `fable_relay` uses the caller's setup for login and limits too, but its
  isolation still skips CLAUDE.md, settings and memory; `HEADLESS_RELAY_CLAUDE_ISOLATE=0` loads them.
- **Endpoint.** The child inherits the caller's environment, including `ANTHROPIC_BASE_URL` and
  any token, and isolation does not change that (it drops settings files, not environment
  variables). A Claude Code profile that points at another provider exports these to every shell
  it starts. When `ANTHROPIC_BASE_URL` is set and its host is not `api.anthropic.com`, the runner
  prints one stderr warning naming the host (only the host: a URL can carry credentials) and adds
  `via=<host>` to the accounting line and `base_url_host` to the receipt. One run against a real
  gateway (2026-12-04, Claude Code 2.1.335, macOS, `fable_relay` through Z.ai's
  Anthropic-compatible endpoint): the warning named only `api.z.ai`, and the accounting line
  showed `via=api.z.ai`.
  **`served=` cannot prove the provider:** it lists the model ids in Claude Code's `modelUsage`,
  which echo the requested id. Checked on macOS, Claude Code 2.1.335: `claude -p --model
  claude-fable-5-2` with `ANTHROPIC_BASE_URL` set to an Anthropic-compatible third-party
  endpoint (Z.ai's) was answered by that endpoint, and the answer said it was GLM, while
  `modelUsage` listed `claude-fable-5-2`. **The model's own answer is no proof either:** in the
  2026-12-04 run behind a third-party endpoint the answer claimed to be Claude Fable 5.2, trained
  by Anthropic. Only the host (the warning, `via=`, `base_url_host`) shows where the request
  went. Set `HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC=1` to refuse such a run instead (exit 2,
  nothing started; one run on 2026-12-04, Claude Code 2.1.335, macOS, with a URL carrying
  `user:password@` and `?token=`: exit 2 before any model call, and only the host was printed,
  also by the warning without the refusal). Refusal is opt-in because LLM gateways, corporate
  proxies and audit relays set `ANTHROPIC_BASE_URL` legitimately; a default refusal would break
  those setups, while the warning makes the case visible. A council that labels a lane "Fable"
  should set it, or unset `ANTHROPIC_BASE_URL` for that lane.

**Effort.** With native model selection `claude_relay` sends no effort, so Claude's own settings
decide: an exported `CLAUDE_CODE_EFFORT_LEVEL`, then the level saved for that model. With neither,
Opus 5.6 runs at `medium`; a level saved for Opus 5.5 does not carry over. With an Opus `HEADLESS_RELAY_CLAUDE_MODEL`
(an id containing `opus`, so `claude-opus-5-6` too) it sends `xhigh`, because a second opinion is
worth more depth than an interactive turn (see "Effort per lane" below). `HEADLESS_RELAY_CLAUDE_EFFORT`
always wins, also with native selection; an `--effort` the caller passes on that call wins over
both. `CLAUDE_CODE_EFFORT_LEVEL` outranks `--effort`, so when the helper picks an effort it also
exports that level, and when the caller passes `--effort` the helper unsets the variable for
that call; a parent shell's exported value therefore wins only when neither the helper nor the
caller chose a level (native selection with no override).

```bash
# claude_relay: every generic Claude call. Native model selection unless HEADLESS_RELAY_CLAUDE_MODEL
# is set; an Opus override defaults to xhigh effort (HEADLESS_RELAY_CLAUDE_EFFORT wins). Bounded:
# HEADLESS_RELAY_CLAUDE_TIMEOUT (s, default 600). Budget: no default cap on a subscription login,
# $5 with metered credentials; HEADLESS_RELAY_CLAUDE_BUDGET_USD always applies (0/none = off).
# Loads the setup's CLAUDE.md, settings and memory; HEADLESS_RELAY_CLAUDE_ISOLATE=1 leaves them out.
# Exit 124 = deadline, 4 = stopped on the budget cap, 3 = empty answer.
claude_relay() (
  case "${HEADLESS_RELAY_ROOT:-}" in /*) ;; *) echo "claude_relay: absolute HEADLESS_RELAY_ROOT required" >&2; exit 2;; esac
  [ -f "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" ] || { echo "claude_relay: scripts/relay_run.py missing" >&2; exit 1; }
  e=${HEADLESS_RELAY_CLAUDE_EFFORT:-}
  if [ -n "${HEADLESS_RELAY_CLAUDE_MODEL:-}" ]; then
    set -- "$@" --model "$HEADLESS_RELAY_CLAUDE_MODEL"
    if [ -z "$e" ]; then
      case "$HEADLESS_RELAY_CLAUDE_MODEL" in *opus*) e=xhigh ;; esac
    fi
  fi
  for a in "$@"; do
    case "$a" in
      # the caller's own --effort wins: drop the helper's level and a parent shell's
      # CLAUDE_CODE_EFFORT_LEVEL, which would otherwise outrank the flag
      --effort|--effort=*) e=; unset CLAUDE_CODE_EFFORT_LEVEL ;;
    esac
  done
  if [ -n "$e" ]; then
    set -- "$@" --effort "$e"
    CLAUDE_CODE_EFFORT_LEVEL=$e
    export CLAUDE_CODE_EFFORT_LEVEL
  fi
  bo=--default-budget bv=5
  if [ -n "${HEADLESS_RELAY_CLAUDE_BUDGET_USD:-}" ]; then bo=--budget bv=$HEADLESS_RELAY_CLAUDE_BUDGET_USD; fi
  iso=
  if [ "${HEADLESS_RELAY_CLAUDE_ISOLATE:-0}" = 1 ]; then iso=--isolate; fi
  exec "${HEADLESS_RELAY_PYTHON:-python3}" "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" --claude \
    --deadline "${HEADLESS_RELAY_CLAUDE_TIMEOUT:-600}" "$bo" "$bv" $iso -- "$@"
)
```

### Fable 5.2 lane: council mode by default, deep mode on request

Every relay to Claude Fable 5.2 goes through `fable_relay` (council mode) or `fable_relay_deep`
(deep mode), never through a bare `claude_relay` call. Build the prompt with RePrompter first and
save it to a file ([references/reprompter-relay.md](references/reprompter-relay.md)), then run
`fable_relay PROMPT-FILE [extra claude args]`, for example
`fable_relay /tmp/fable-prompt.md --tools "" --strict-mcp-config`.
For a prompt-only review, `--tools ""` removes the built-in tools but not the MCP servers in your
user config: on Claude Code 2.1.322 a `--tools ""` child still listed 33 MCP tools, including a
memory store's delete and import tools. `--strict-mcp-config` without `--mcp-config` loads none.

| Mode | Call | Effort | `ultrathink` | Deadline | Budget cap |
|------|------|--------|--------------|----------|------------|
| Council (default) | `fable_relay` | `high` (`xhigh` for an Opus model) | no | 600 s (`HEADLESS_RELAY_FABLE_TIMEOUT`) | none on a subscription login; $2 with metered credentials; `HEADLESS_RELAY_FABLE_BUDGET_USD` always applies |
| Deep | `fable_relay_deep`, or `HEADLESS_RELAY_FABLE_EFFORT=max` | `max` | yes, first line | 1200 s (`HEADLESS_RELAY_FABLE_DEEP_TIMEOUT`) | none on a subscription login; $5 with metered credentials; `HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD` always applies |

For a long council prompt where the extra depth is worth about 2.5x the time,
`HEADLESS_RELAY_FABLE_EFFORT=xhigh fable_relay …` is the opt-in; it keeps council mode's deadline,
cap and no-`ultrathink` rule.

**Why `high` for council use.** Three sources agree that `high` keeps the findings at a fraction
of the time.

1. One benchmark on 2026-12-03 (Claude Code 2.1.325): a 7.4 KB RePrompter-shaped review prompt (a
   small module plus its design note) with six planted defects, two of them visible only across
   two places, sent unchanged to each setting with `--tools ""`, a 900 s deadline and a $4 cap
   (costs are Claude Code's list-price estimates):

   | Setting | Wall time | Output tokens | Est. cost | Defects found | False positives | Served model |
   |---------|-----------|---------------|-----------|---------------|-----------------|--------------|
   | `high` | 57 s | 5,265 | $0.22 | 6 of 6 | 0 | `claude-fable-5-2` |
   | `xhigh` | 82 s | 8,335 | $0.39 | 6 of 6 | 0 | `claude-fable-5-2` |
   | `xhigh` + `ultrathink` | 207 s | 20,647 | $0.83 | 6 of 6 | 0 | `claude-fable-5-2` |
   | `max` + `ultrathink` | 239 s | 24,873 | $1.05 | 6 of 6 | 0 | `claude-fable-5-2` |

   Every setting found all six, so the default is the cheapest one with that recall that
   finished within ten minutes: `high`. `ultrathink` did not raise recall, so council mode leaves
   it out (it cost 2.2x the time and spend at `xhigh`).
2. Two real 11-12 KB code-review prompts, `high` against `xhigh` on the same prompt, one run each:
   `high` took 119 s and 97 s with about 12K and 11K output tokens; `xhigh` took 543 s and 386 s
   (about 62K output tokens on the first). Both found the same key findings; `high` missed only
   minor items.
3. Artificial Analysis Intelligence Index v5 for Claude Fable 5.2 (free endpoint
   `GET https://artificialanalysis.ai/api/v2/language/models/free`, read 2026-12-03; the legacy
   `/api/v2/data/*` endpoints return 410 since 2026-11-04). Cost is per task at list price:

   | Effort | Intelligence | Engineering | Cost per task | Median end-to-end response |
   |--------|--------------|-------------|---------------|----------------------------|
   | `low` | 54 | 62 | $3.10 | 9.9 s |
   | `medium` | 56 | 65 | $3.80 | 16.1 s |
   | `high` | 62 | 70 | $9.08 | 40.0 s |
   | `xhigh` | 62 | 70 | $14.83 | 94.0 s |
   | `max` | 65 | 73 | $26.54 | 224.6 s |

   `xhigh` scores the same as `high` at 1.6x the cost and 2.4x the time; `max` adds 3 points.

These are small samples; they do not show that `high` matches `max` on the hardest work. Earlier,
in a five-model council on a 25 KB review prompt, the old `max` + `ultrathink` lane ran 33
minutes, produced 216K output tokens and an estimated $9.73, while the other lanes finished in
under 6 minutes; that `max` answer did hold one valid finding the faster lanes missed.

**When to use deep mode.** After the fast council, for a narrow follow-up: only the disputed or
uncovered claims, with the evidence they need, under about 5 KB. Not for a whole-document
review. `fable_relay_deep` warns on stderr when the prompt is larger.

**Isolation.** Both modes add `--setting-sources ""` and `--safe-mode` (turn this off with
`HEADLESS_RELAY_CLAUDE_ISOLATE=0`), so the child does not load CLAUDE.md files, settings such as
`language`, hooks or auto-memory, and subscription OAuth still works. Verified on Claude Code
2.1.325 (Linux) with a throwaway project that had a CLAUDE.md, a `language` setting in
`.claude/settings.local.json` and two hooks: a plain `claude -p` answered in that language,
followed the CLAUDE.md and ran both hooks; `--setting-sources ""` stopped all three but kept the
auto-memory directory; `--safe-mode` alone stopped CLAUDE.md, hooks and auto-memory but **still
applied the `language` setting**; the two together stopped everything. Re-checked on macOS with
Claude Code 2.1.335 against the **user-level** source: with a `language` key in the active
config directory's `settings.json`, `fable_relay` (isolated) answered an English prompt in
English, and the same run with `HEADLESS_RELAY_CLAUDE_ISOLATE=0` answered in that language. That
user-level key, not a CLAUDE.md, is what made an earlier council lane answer in another
language. The prompt still pins the answer language and format (see
[references/reprompter-relay.md](references/reprompter-relay.md)).
Do not use `--bare` for this: it reads only `ANTHROPIC_API_KEY` or an `apiKeyHelper`, never
OAuth, so it breaks subscription logins. Isolation also drops `env`, `apiKeyHelper` and model
settings from your settings files; if your login depends on those, set
`HEADLESS_RELAY_CLAUDE_ISOLATE=0`.

**Effort and `ultrathink`.** Fable 5.2 defaults to `medium`. The helper's default is
model-aware: `high` for Fable, `xhigh` when `HEADLESS_RELAY_FABLE_MODEL` is an Opus id (an id
containing `opus`, for example `claude-opus-5-6`); `HEADLESS_RELAY_FABLE_EFFORT` always wins. The
`CLAUDE_CODE_EFFORT_LEVEL` environment variable outranks `--effort`, so the helper exports it for
the child; a parent shell that exports another level cannot quietly win. A `maxEffortLevel`
setting or an organization cap still lowers the level to the cap. Claude Code recognizes
`ultrathink` anywhere in a prompt and adds an in-context instruction for deeper reasoning on that
turn, in print mode too (2.1.322: an `ultrathink_effort` attachment in the session transcript).
Deep mode puts it on the first line when the prompt does not already start with it. In council
mode the helper adds nothing and warns when the prompt itself contains the word, because the
keyword still deepens that turn. `HEADLESS_RELAY_FABLE_ULTRATHINK=1` adds it in council mode;
`CLAUDE_CODE_DISABLE_ULTRATHINK` turns the keyword off.

**Fable and usage credits.** "Depending on your plan and seat tier, Fable usage can bill to usage
credits instead of drawing on your plan's included limits. When it does, the /model picker shows
'Requires usage credits' on the Fable row"
([model-config](https://code.claude.com/docs/en/model-config), "Fable and usage credits").
Interactive sessions can show a consent prompt first, but "In non-interactive mode with the `-p`
flag … Claude Code never asks for consent. When a Fable request there would bill to usage
credits, Claude Code bills it without asking" (same section). **If your `/model` picker shows
"Requires usage credits" on the Fable row, set `HEADLESS_RELAY_FABLE_BUDGET_USD` (and
`HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD`)**: on a subscription login the helper adds no cap by
itself. Fable 5.2 lists at $8/$40 per Mtok.

Overrides: `HEADLESS_RELAY_FABLE_MODEL` and `HEADLESS_RELAY_FABLE_EFFORT` (`low` to `max`; `max`
selects deep mode). The model override also takes another Claude model, for example
`claude-opus-5-6`, when a workflow wants an Opus lane with the same mechanics. The accounting line
names the model ids from `modelUsage`; behind a non-Anthropic `ANTHROPIC_BASE_URL` those only
echo the requested id (see "Endpoint" above). Fable 5.2 needs Claude Code 2.1.321 or later. A request
that Fable's safety classifiers flag re-runs on another model (Opus 4.8 for cybersecurity, Opus 5
for biology), which security reviews can trigger; when `modelUsage` names that model, report it
as the model that answered.

```bash
# fable_relay PROMPT-FILE [extra claude args]: Fable 5.2, council mode (high effort; xhigh for an
# Opus HEADLESS_RELAY_FABLE_MODEL), bounded.
# fable_relay_deep PROMPT-FILE [extra claude args]: deep mode (max effort + ultrathink), for narrow
# follow-ups. Budget: no default cap on a subscription login, $2 / $5 with metered credentials;
# HEADLESS_RELAY_FABLE_BUDGET_USD / _DEEP_BUDGET_USD always apply (0/none = off).
# Exit 124 = deadline, 4 = stopped on the budget cap, 3 = empty answer.
fable_relay() (
  f=${1:-}
  if [ -z "$f" ] || [ ! -f "$f" ]; then
    echo "fable_relay: usage: fable_relay PROMPT-FILE [claude args...]" >&2
    exit 2
  fi
  shift
  case "${HEADLESS_RELAY_ROOT:-}" in /*) ;; *) echo "fable_relay: absolute HEADLESS_RELAY_ROOT required" >&2; exit 2;; esac
  [ -f "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" ] || { echo "fable_relay: scripts/relay_run.py missing" >&2; exit 1; }
  m=${HEADLESS_RELAY_FABLE_MODEL:-claude-fable-5-2}
  case "$m" in
    *opus*) e=${HEADLESS_RELAY_FABLE_EFFORT:-xhigh} ;;
    *) e=${HEADLESS_RELAY_FABLE_EFFORT:-high} ;;
  esac
  p=$(cat "$f") || exit 2
  if [ "$e" = max ]; then
    t=${HEADLESS_RELAY_FABLE_DEEP_TIMEOUT:-1200}
    bo=--default-budget bv=5
    if [ -n "${HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD:-}" ]; then bo=--budget bv=$HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD; fi
    [ "${#p}" -le 5120 ] || echo "fable_relay: deep mode is meant for narrow follow-ups under about 5 KB; this prompt has ${#p} characters" >&2
  else
    t=${HEADLESS_RELAY_FABLE_TIMEOUT:-600}
    bo=--default-budget bv=2
    if [ -n "${HEADLESS_RELAY_FABLE_BUDGET_USD:-}" ]; then bo=--budget bv=$HEADLESS_RELAY_FABLE_BUDGET_USD; fi
  fi
  if [ "$e" = max ] || [ "${HEADLESS_RELAY_FABLE_ULTRATHINK:-0}" = 1 ]; then
    case "$p" in
      ultrathink|ultrathink[[:space:]]*) ;;
      *) p="ultrathink
$p" ;;
    esac
  else
    case "$p" in
      *ultrathink*) echo "fable_relay: the prompt contains 'ultrathink', which deepens this turn; drop it for council speed or use fable_relay_deep" >&2 ;;
    esac
  fi
  iso=--isolate
  if [ "${HEADLESS_RELAY_CLAUDE_ISOLATE:-1}" = 0 ]; then iso=; fi
  CLAUDE_CODE_EFFORT_LEVEL=$e
  export CLAUDE_CODE_EFFORT_LEVEL
  exec "${HEADLESS_RELAY_PYTHON:-python3}" "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" --claude --deadline "$t" "$bo" "$bv" $iso -- \
    --model "$m" --effort "$e" -p "$p" "$@"
)
fable_relay_deep() (
  HEADLESS_RELAY_FABLE_EFFORT=max
  export HEADLESS_RELAY_FABLE_EFFORT
  fable_relay "$@"
)
```

### Effort per lane

Council lanes should finish near each other without a real quality loss. Defaults, with
Artificial Analysis Intelligence Index v5 figures (free endpoint
`GET https://artificialanalysis.ai/api/v2/language/models/free`, read 2026-12-03; cost per task at
list price, median end-to-end response time):

| Lane, effort | Intelligence | Cost per task | Median response | Helper default |
|--------------|--------------|---------------|-----------------|----------------|
| Claude Fable 5.2 `high` | 62 | $9.08 | 40 s | **`fable_relay`** (`xhigh` 62 / $14.83 / 94 s; `max` 65 / $26.54 / 225 s) |
| Claude Opus 5.5 `high` | 52 | $3.46 | 42 s | |
| Claude Opus 5.5 `xhigh` | 58 | $6.05 | 132 s | also `xhigh` when an Opus 5.5 id is set |
| Claude Opus 5.5 `max` | 59 | $10.04 | 777 s | |
| GPT-6.3 Astra `high` | not listed yet | | | **codex recipes** (`HEADLESS_RELAY_GPT_EFFORT`) |
| GPT-6.3 Astra `xhigh` | 62 | $2.74 | not listed | |
| GPT-6.3 Astra `max` | 64 | $6.13 | not listed | |
| Gemini 4 Neon `high` | 60 | $3.74 | 42 s | **`gemini-4-neon-high`** in every agy recipe |
| Gemini 4 Neon `xhigh` | 62 | $6.44 | 104 s | |
| GLM-5.4 `max` | not listed yet | | | **`opencode run --variant max`** |

- **GPT:** `gpt-6.3-astra` at `high`. The GPT-6.3 Astra rows were read from the same endpoint
  on 2026-12-13. It lists Low (43, $0.39), Xhigh and Max, no High row, and no end-to-end
  response time for any model. The codex recipes pin `-c model="gpt-6.3-astra"` and pass
  `-c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"` explicitly. The bundled
  catalog lists `low` from the 0.177.3 release onward; a refreshed account catalog listed
  `medium` on 2026-12-13. Neither decides the recipe's effort. Set `HEADLESS_RELAY_GPT_EFFORT=xhigh`
  for a harder review.
- **Opus 5.6:** `xhigh` in `claude_relay` and `fable_relay` when an Opus id is set. A native
  `claude_relay` call sends no effort (see "Effort" above). Its figures come from a newer index
  version (v5.1.1, [model page](https://artificialanalysis.ai/models/claude-opus-5-6) read
  2026-12-25), so do not compare them with the table above. The time is per index task, not per
  response:

  | Effort | Intelligence (v5.1.1) | Minutes per task |
  |--------|-----------------------|------------------|
  | `low` | 58.7 | 4.4 |
  | `medium` (model default) | 58.9 | 4.7 |
  | `high` | 61.2 | 6.0 |
  | `xhigh` (helper default with an Opus id) | 62.1 | 9.1 |
  | `max` | 65.2 | 26.6 |

  The step from `high` to `xhigh` is about 1 point for half as much time again. When a lane that
  runs at `xhigh` must finish sooner, set `HEADLESS_RELAY_CLAUDE_EFFORT=high` (or
  `HEADLESS_RELAY_FABLE_EFFORT=high`). Anthropic's [effort guide](https://platform.claude.com/docs/en/build-with-claude/effort)
  suggests starting at `medium` and measuring; `xhigh` is this skill's choice for one-shot opinions.
- **Opus 5.5:** `xhigh`, 6 points above `high`; `max` adds 1 point for about 6x the time.
- **GLM:** `--variant max` stays. Artificial Analysis has no GLM-5.4 entry yet (GLM-5.3 scores 32
  at max against 23 at low). On the Z.ai Coding Plan endpoint, GLM-5.4 with tools off, one or two
  runs each: on a 12 KB code-review prompt `high` took 96 s and `max` 122 s with comparable
  findings; on a hard counting question `high` answered 0 of 2 correctly and `max` 1 of 2.
- **Gemini:** Neon High (see the Gemini notes).


Define `AGY_RO`, `agy_run` and `agy_answer` once before any Gemini example. `agy_run` bounds an
agy run for real; `agy_answer` adds the `AGY_RO` read-only rules and turns an empty answer into a
failure. The Gemini commands below use `agy_answer`, or `agy_run` with `--settings "$AGY_RO"`;
`watch_clip` passes `AGY_RO` to `agy_run`, and `agy_image` calls `agy_run` without it, because its
image subagent has to write the image. They need `python3` 3.9 or newer (the macOS system Python
works).

Since agy 1.5.7 a headless `-p` run starts in **Auto** mode, which edits files in the workspace
without asking. On agy 1.5.13 a plain `agy -p` asked to edit a file did edit it, and so did a run
with Default mode (`--settings '{"agentMode":""}'`). Any answer-only Gemini call therefore passes
`--settings "$AGY_RO"`: its deny rules blocked file writes (inside and outside the workspace),
shell commands, URL fetches and MCP tools, while file reads still worked. `--mode plan` is not a
read-only switch on 1.5.13: a plain question got a plan back instead of an answer, and the
`watch_clip` prompt ended empty because a shell call was denied. Re-checked 2026-11-25 on agy
1.5.17: under `AGY_RO` a request to create a file, append to one and run `touch` changed nothing.

Since agy 1.5.16 every run, headless ones included, also loads user-global skills from
`~/.agents/skills` (the Codex skill home on many machines) next to `~/.gemini/skills`, and
`~/.gemini/GEMINI.md` was already read. Verified 2026-11-25 on agy 1.5.17: a print-mode run from
an empty temp workspace listed skills from both folders, with and without
`--disable-slash-commands` (that flag only stops slash-command and skill expansion inside the
prompt text). Skill names and descriptions therefore go to Google with every Gemini relay call
and can steer the answer. agy documents no switch to turn this discovery off. `gemini_answer`
avoids it with a clean `HOME` that keeps the sign-in (2026-12-22, agy 1.6.1, macOS: no rule file, no
MCP server, only agy's six built-in skills). For `agy_run` and `agy_answer`, keep private or
client-specific skills out of `~/.agents/skills`, or accept that their descriptions are part of the
context.

```bash
# agy_run SECS AGY-ARGS...: run agy with a real deadline (exit 124 on timeout, 130 on INT/TERM/HUP).
# agy is a Go binary and ignores SIGALRM, so `perl -e 'alarm …; exec agy …'` does not stop it, and
# its --print-timeout exits 0 with partial output. agy runs in a process group led by a small keeper
# process. At the deadline, on a signal, or when agy exits and leaves children behind, the group gets
# TERM, then KILL 2 s later, so no child keeps the output pipe open. The keeper is reaped only after
# that cleanup, so the group id cannot be reused while it is being signalled (no waitid needed).
agy_run() (
  t=$1; shift
  python3 -I -c '
import os, select, shutil, signal, subprocess, sys, time
t, cmd = float(sys.argv[1]), sys.argv[2:]
SIGS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
signal.signal(signal.SIGCHLD, signal.SIG_DFL)  # an inherited SIG_IGN would auto-reap the children
PS = shutil.which("ps", path=os.defpath) or "/bin/ps"  # the system ps, not one from PATH
stop = []  # handlers go in before any child exists, so no signal can skip the cleanup
for s in SIGS:
    signal.signal(s, lambda n, f: stop.append(130))
r, w = os.pipe()
k = os.fork()
if k == 0:  # keeper: leads the group, reports agy exit status, waits to be killed
    os.setpgid(0, 0)
    for s in SIGS:
        signal.signal(s, signal.SIG_IGN)
    os.close(r)
    a = os.fork()
    if a == 0:
        for s in SIGS:
            signal.signal(s, signal.SIG_DFL)
        os.close(w)
        try:
            os.execvp(cmd[0], cmd)
        except OSError as e:
            print("agy_run: %s" % e, file=sys.stderr)
        os._exit(127)
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)  # the keeper must not hold the output pipe open
    os.write(w, str(os.waitstatus_to_exitcode(os.waitpid(a, 0)[1])).encode())
    os.close(w)
    while True:
        signal.pause()
os.close(w)
try:
    os.setpgid(k, k)
except OSError:
    pass
def live():  # group members other than the keeper that are not zombies
    try:
        res = subprocess.run([PS, "-A", "-o", "pid=,pgid=,stat="], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return True  # cannot tell: assume members are left, so the group still gets TERM and KILL
    if res.returncode != 0:
        return True
    ps = res.stdout
    return any(f[1] == str(k) and f[0] != str(k) and not f[2].startswith("Z")
               for f in (l.split() for l in ps.splitlines()) if len(f) > 2)
def finish(rc):  # the keeper is still unreaped here, so the group id is still ours
    for sig, wait in ((signal.SIGTERM, 2), (signal.SIGKILL, 1)):
        if not live():
            break
        try:
            os.killpg(k, sig)
        except OSError:
            pass
        end = time.monotonic() + wait
        while time.monotonic() < end and live():
            time.sleep(0.1)
    try:
        os.kill(k, signal.SIGKILL)
        os.waitpid(k, 0)
    except OSError:
        pass
    sys.exit(stop[0] if stop else rc)  # a signal during cleanup still counts
end, data = time.monotonic() + t, b""
while True:
    if stop:
        finish(stop[0])
    left = end - time.monotonic()
    if left <= 0:
        finish(124)
    if select.select([r], [], [], min(left, 0.2))[0]:
        chunk = os.read(r, 64)
        if not chunk:
            break
        data += chunk
rc = int(data) if data.strip().lstrip(b"-").isdigit() else 1
finish(rc if rc >= 0 else 128 - rc)
' "$t" agy "$@"
)
# AGY_RO: agy settings for answer-only runs. agy 1.5.7+ starts headless runs in Auto mode, which
# edits workspace files without asking; these deny rules block file writes, shell commands, URL
# fetches and MCP tools, and leave file reads working (verified on agy 1.5.13; writes and shell
# re-checked on 1.5.17).
AGY_RO='{"permissions":{"deny":["write_file(*)","command(*)","execute_url(*)","mcp(*)"]}}'
# agy_home: print a home folder without your global rules, skills and MCP servers (the one that
# gemini_answer uses), for runs that open a file. agy 1.5.16+ loads ~/.agents/skills: asked to watch a
# clip, Gemini may first open a matching skill there, the read is refused because the file is outside
# the workspace, and the run ends empty. On macOS the folder links to your Keychains, where agy keeps
# the login. Without a login it stops here with exit 5 and prints the command to run: a headless agy
# that is not signed in opens a Google sign-in window in your browser.
agy_home() (
  h="${HEADLESS_RELAY_HOME:-$HOME/.headless-relay}/agy"
  mkdir -p "$h" && chmod 700 "$h" || exit 1
  if [ "$(uname)" = Darwin ] && [ ! -e "$h/Library/Keychains" ]; then
    mkdir -p "$h/Library" && ln -sfn "$HOME/Library/Keychains" "$h/Library/Keychains" || exit 1
  fi
  if [ -z "${GEMINI_API_KEY:-}" ] && ! HOME=$h agy login --status </dev/null >/dev/null 2>&1; then
    echo "agy_home: no agy login in the clean home; run once: HOME='$h' agy login" >&2; exit 5
  fi
  printf '%s\n' "$h"
)
# agy_answer SECS AGY-ARGS...: agy_run with the AGY_RO rules that prints a plain-text answer only
# when there is one. It refuses (exit 2) a caller's --settings (a second --settings replaces the
# first instead of merging), --mode (plan mode returns a plan, not an answer), --output-format
# (the empty-answer check needs text) and a bare --. Option values such as the prompt are skipped
# by this check (agy itself refuses a -p value that starts with --). agy exits 0 with no output when it
# auto-denied a tool that needed a prompt, so an empty answer fails with exit 3; any other failure
# keeps agy_run's status (124 = deadline) and its partial output is not printed.
agy_answer() (
  t=$1; shift
  skip=
  for arg in "$@"; do
    if [ -n "$skip" ]; then skip=; continue; fi
    case $arg in
      -p|--print|--prompt|--model|--effort|--add-dir|--print-timeout|--project|--agent|--conversation|--log-file) skip=1 ;;
      --settings|--settings=*|--mode|--mode=*|--output-format|--output-format=*|--)
        echo "agy_answer: $arg is not allowed here (it would undo AGY_RO or the text check); use agy_run" >&2; exit 2 ;;
    esac
  done
  a=$(agy_run "$t" --settings "$AGY_RO" "$@") || exit
  [ -n "$a" ] || { echo "agy_answer: empty answer (agy probably denied a tool)" >&2; exit 3; }
  printf '%s\n' "$a"
)
```


### Second opinion or delegated work: what the lane may know

Decide this before you pick a call. Which account pays is a separate question: every lane uses the
caller's own login either way.

- **Second opinion** (review, comparison, council, "what do you think"): the lane gets the brief and
  nothing else of the user's. It has not seen your conversation, so the brief carries the goal, the
  material, the output format and language, and each of the user's rules that matters for the answer.
  You know the user's other rules; apply them when you use the answer.
- **Delegated work** (edit files, write code in the repo): the lane loads the rules of the setup and
  the project, because its output goes straight into the user's work.

Left alone, a CLI adds its global rules, the project's rule files, skills and MCP tools to every call,
and they change the answer. Checked on 2026-12-22 (macOS) in a throwaway repo whose `AGENTS.md` said
"Answer in Spanish" and asked for a marker line: on an unrelated English question Gemini answered in
Spanish, and GPT and GLM added the marker. An empty working directory is not enough, because the
global files come from the home directory.

So the second-opinion calls run `scripts/opinion.py`, which gives each CLI a **clean home** under
`~/.headless-relay` (`HEADLESS_RELAY_HOME`), where those files do not exist. It creates the
directories on first use, starts the CLI in an empty temp directory with file, shell and MCP tools
off, and feeds the brief on stdin. Do not put rule files in there.

| Lane | Second opinion | Where the login comes from | Delegated work |
|------|----------------|----------------------------|----------------|
| GPT | `gpt_answer FILE` | the clean `CODEX_HOME` holds a link to your `auth.json`, one per Codex setup | `codex exec` in the repo (Scenario D) |
| GLM | `glm_answer FILE` | OpenCode's data directory, which is not replaced | `opencode run` in the repo |
| Gemini | `gemini_answer FILE` | macOS: the Keychain; elsewhere the system keyring, or one `agy login` | `agy_run` in the repo |
| Claude | `fable_relay FILE` (`HEADLESS_RELAY_FABLE_MODEL` picks another Claude model), or `claude_relay` with `HEADLESS_RELAY_CLAUDE_ISOLATE=1` | the caller's setup; Claude Code has its own switches, so no clean home | `claude_relay`, or a native subagent |
| Grok | `grok_relay` | see the Grok section | not a repo lane |
| Kimi | not separated yet: global `AGENTS.md`, MCP and hooks stay active | | |

- **The Codex link is safe.** Codex up to 0.166 rewrites `auth.json` in place, and later versions
  resolve the link before they replace the file
  ([storage_file.rs](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/login/src/auth/storage_file.rs):
  "Symlinks retain their target"), so a refreshed token lands in your real file. Never copy
  `auth.json`: a copy goes stale after the first refresh.
- **Not signed in: exit 5.** Nothing runs, and stderr names the command to sign in once. Report that
  lane as skipped; do not fall back to a call that loads the user's rules.
- **Limits.** This separates configuration and is not an OS sandbox. OpenCode installs its plugin
  package into the clean config directory (62 MB on 1.19.5). If your Z.ai key or
  `HEADLESS_RELAY_GLM_MODEL` is defined in your own OpenCode config, `HEADLESS_RELAY_GLM_ISOLATE=0`
  uses that config, with your rules.

### Windows

Native Windows covers the lanes that `scripts/relay_run.py` runs: `gpt_answer`, `glm_answer`,
`gemini_answer`, `claude_relay`, `fable_relay` and `lane_run`. The helpers are shell functions, so run
them from Git Bash, with `HEADLESS_RELAY_PYTHON=py` when there is no `python3`. From PowerShell call the
script itself: `py scripts\opinion.py gpt C:\path\brief.md`. Grok, Kimi and the `agy_run` helpers need
WSL.

- A link to a file needs Developer Mode (or an elevated shell) on Windows. Without it GPT asks for
  one login in its clean home.
- A CLI installed as a `.cmd` shim gets its arguments through `cmd.exe`, which changes quotes and
  line breaks. The runner refuses such a call instead of sending a different prompt; the
  second-opinion lanes pass the brief on stdin and are not affected.
- The runner, the clean homes and the deadline are tested on Windows and Linux with stub CLIs in CI.
  Live model calls were made on macOS only.

### Bounded lanes: `lane_run`, `gpt_answer`, `gemini_answer` and `glm_answer`

`agy_run` bounds the Gemini lane and `relay_run.py` bounds the Claude lanes. `lane_run` gives any
other one-shot CLI the same treatment through `scripts/relay_run.py` (so it also needs
`HEADLESS_RELAY_ROOT`): its own process group, a real deadline that kills the whole group and
returns 124, and **exit 0 with blank output counts as a failure (3)**, because a lane that printed
nothing has not answered. On another failure its stdout is not printed and its status is kept.
`--stdin FILE` feeds a prompt file; otherwise stdin is `/dev/null` (which also keeps
`codex exec` from waiting for more input). `HEADLESS_RELAY_RECEIPT` works here too.

`glm_answer` is the GLM lane with one fallback. In a five-model council, `opencode run` 1.19.5
with the prompt on stdin exited 0 after about 5.5 minutes with **empty output**, while
`zcode --prompt` answered the same kind of prompt in about 5.8 minutes. So `glm_answer` tries
OpenCode first and, when that attempt fails for any reason other than a signal (empty answer,
deadline, nonzero exit, or no `opencode` binary), falls back once to the ZCode CLI.
Each attempt gets `HEADLESS_RELAY_GLM_TIMEOUT` seconds (default 600), so the lane can take twice
that. The fallback answers on the model ZCode serves (GLM-5.3 on ZCode app 3.14.5 / CLI 0.16.9,
whose bundled provider list stops at glm-5.3), not on GLM-5.4, and its stderr line says so:
record that lane as GLM-5.3 via ZCode.

The fallback never runs in yolo mode. zcode's `--help` (0.16.9) says `--mode <mode>  Permission
mode for prompts: build, edit, plan, or yolo (default: yolo for --prompt)`, so a bare
`zcode --prompt` auto-approves tools. `glm_answer` passes `--mode plan`, the most restrictive mode
that still answers a text prompt: ZCode's own quickstart makes its first non-interactive call with
`--mode plan` and a prompt that asks for a one-line reply without tools
([zai-org/ZCode apps/zcode-cli/docs/usage/01-quickstart.md](https://github.com/zai-org/ZCode/blob/main/apps/zcode-cli/docs/usage/01-quickstart.md)),
and a `--mode plan` call answered on CLI 0.16.9 on 2026-10-09 (see the ZCode notes in
references/cli-reference.md). It also runs from a fresh, empty, non-git temp directory that is
removed afterwards, like the other text lanes, so the fallback never starts in the caller's
repository. The fallback with `--mode plan` has not yet been run end to end through `glm_answer`
on a machine with ZCode.

```bash
# lane_run SECS [--stdin FILE] CMD [ARGS...]: one lane with a real deadline (124, whole process
# group killed). Exit 0 with blank output is a failure (3); other failures keep their status.
lane_run() (
  case "${HEADLESS_RELAY_ROOT:-}" in /*) ;; *) echo "lane_run: absolute HEADLESS_RELAY_ROOT required" >&2; exit 2;; esac
  [ -f "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" ] || { echo "lane_run: scripts/relay_run.py missing" >&2; exit 1; }
  t=${1:-}
  [ "$#" -gt 0 ] && shift
  if [ "${1:-}" = --stdin ]; then
    s=${2:-}
    [ "$#" -ge 2 ] && shift 2
    exec "${HEADLESS_RELAY_PYTHON:-python3}" "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" --deadline "$t" --stdin "$s" -- "$@"
  fi
  exec "${HEADLESS_RELAY_PYTHON:-python3}" "$HEADLESS_RELAY_ROOT/scripts/relay_run.py" --deadline "$t" -- "$@"
)
# opinion_run LANE PROMPT-FILE: a second opinion from a clean home (scripts/opinion.py); exit 5 = sign in.
opinion_run() (
  case "${HEADLESS_RELAY_ROOT:-}" in /*) ;; *) echo "opinion_run: absolute HEADLESS_RELAY_ROOT required" >&2; exit 2;; esac
  [ -f "$HEADLESS_RELAY_ROOT/scripts/opinion.py" ] || { echo "opinion_run: scripts/opinion.py missing" >&2; exit 1; }
  exec "${HEADLESS_RELAY_PYTHON:-python3}" "$HEADLESS_RELAY_ROOT/scripts/opinion.py" "$@"
)
# HEADLESS_RELAY_GPT_TIMEOUT / HEADLESS_RELAY_GEMINI_TIMEOUT seconds (default 600).
gpt_answer() ( opinion_run gpt "$@" )
gemini_answer() ( opinion_run gemini "$@" )
# glm_answer PROMPT-FILE: GLM-5.4 through OpenCode from a clean home (HEADLESS_RELAY_GLM_ISOLATE=0:
# with your own OpenCode config and rules), then ONE fallback to zcode --prompt --mode plan
# (never yolo; from an empty temp dir) when that attempt fails or answers empty.
# HEADLESS_RELAY_GLM_TIMEOUT seconds per attempt (default 600).
glm_answer() (
  f=${1:-}
  if [ -z "$f" ] || [ ! -f "$f" ]; then
    echo "glm_answer: usage: glm_answer PROMPT-FILE" >&2
    exit 2
  fi
  t=${HEADLESS_RELAY_GLM_TIMEOUT:-600}
  rc=127
  if command -v opencode >/dev/null 2>&1; then
    if [ "${HEADLESS_RELAY_GLM_ISOLATE:-1}" = 0 ]; then
      lane_run "$t" --stdin "$f" opencode run -m "${HEADLESS_RELAY_GLM_MODEL:-zai-coding-plan/glm-5.4}" --variant max && exit 0
    else
      opinion_run glm "$f" && exit 0
    fi
    rc=$?
    case $rc in
      129|13[0-9]|14[0-3]) exit "$rc" ;;  # interrupted by a signal: no fallback
    esac
    echo "glm_answer: opencode failed (status $rc); if its key or model is in your own OpenCode config, set HEADLESS_RELAY_GLM_ISOLATE=0" >&2
  else
    echo "glm_answer: opencode not found" >&2
  fi
  if ! command -v zcode >/dev/null 2>&1; then
    echo "glm_answer: zcode not found either; GLM lane unavailable" >&2
    exit "$rc"
  fi
  p=$(cat "$f") || exit 2
  d=$(mktemp -d "${TMPDIR:-/tmp}/glm-zcode.XXXXXX") && d=$(cd "$d" && pwd -P) || exit 1
  echo "glm_answer: falling back once to zcode --prompt --mode plan; it answers on the model ZCode serves (GLM-5.3 on ZCode 3.14.5), not GLM-5.4" >&2
  rc=0
  (cd "$d" && lane_run "$t" zcode --mode plan --prompt "$p") || rc=$?
  rm -rf "$d"
  exit "$rc"
)
```

```bash
# GPT (Codex) — default sandbox is read-only, no network. The model is pinned to gpt-6.3-astra,
# the only GPT model this skill uses. Pass high unless overridden; catalog defaults can differ.
codex exec -c model="gpt-6.3-astra" -c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}" "your question here"

# GLM via OpenCode
echo "your question here" | opencode run -m "zai-coding-plan/glm-5.4" --variant max

# GLM via the ZCode app's bundled CLI (one-time setup: references/cli-reference.md)
zcode --mode plan --prompt "your question here"   # never the yolo default for answers

# Explicit K3 only, before Kimi Code Plan retirement (2026-12-18 20:00 UTC+8).
kimi_relay "your question here" "kimi-code/k3"

# Alternatives: run only the requested variant after the headless alias check above.
# Kimi K3.1 Pro
kimi_relay "your question here" "kimi-code/k3.1-pro"
# Kimi K3.1 Pro Highspeed (about twice the quota)
kimi_relay "your question here" "kimi-code/k3.1-pro-highspeed"

# For a generic "ask Kimi" request with no model named, use the configured override:
KIMI_MODEL="${HEADLESS_RELAY_KIMI_MODEL:-kimi-code/k3.1-pro}"
kimi_relay "your question here" "$KIMI_MODEL"

# Grok — via the grok_relay helper (define it once, see the Grok section above): empty HOME + clean
#        temp GROK_HOME so it can't read your ~/.claude config or grok's own globals; auth via
#        GROK_AUTH_PATH (your real auth.json, which grok refreshes in place) or XAI_API_KEY; tools denied.
#        Still a cloud model — never present it as "read-only" or "local".
grok_relay "your question here"

# Gemini via Antigravity — model id or display string from `agy models`. agy 1.3.x exits 0 with
#   EMPTY output when it auto-denied a tool; agy_answer turns that into exit 3 (124 = deadline).
agy_answer 300 -p "your question here" --model gemini-4-neon-high

# Claude (headless subprocess)
claude_relay -p "your question here"
```

## How to pass the prompt (three forms)

| Prompt shape | Form | Example |
|--------------|------|---------|
| Short, one line, no special chars | Inline argument or `echo … \|` | `codex exec -c model="gpt-6.3-astra" -c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}" "is this regex safe?"` |
| Long, multi-line, or contains backticks / `$` / quotes / a diff | File + stdin | write `/tmp/handoff.md`, then `< /tmp/handoff.md` |
| Programmatic content blocks | JSON flag | `grok --prompt-json '…'` — run it through the `grok_relay` shape (empty HOME + clean temp GROK_HOME + `GROK_AUTH_PATH`/`XAI_API_KEY` + `--deny '*'`); swap `-p "$1"` for `--prompt-json "$1"` in a copy of the helper |

**Why a file for anything non-trivial:** passing a long prompt inside `"…"` lets the shell
interpret backticks (`` ` ``) as command substitution, `$` as variables, and newlines/quotes
break the quoting. Writing the prompt to a file and feeding it on stdin passes the bytes
verbatim. This is the same reason `gh … --body-file` beats `--body "…"`.

`stdin` = a command's standard input stream. Two equivalent ways to fill it:
- `< /tmp/handoff.md` — redirect the file's contents into the command's stdin.
- `cat /tmp/handoff.md | cmd` — `cat` prints the file, the pipe `|` feeds it to `cmd`'s stdin.

Per-CLI stdin behavior:

```bash
# Codex: reads stdin when no prompt arg is given (or when the arg is "-")
codex exec -c model="gpt-6.3-astra" -c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}" < /tmp/handoff.md

# OpenCode: no stdin-redirect; pipe it
cat /tmp/handoff.md | opencode run -m "zai-coding-plan/glm-5.4" --variant max

# ZCode: no stdin mode — substitute the file into the arg (a quoted "$()" passes the
# bytes verbatim; the file's backticks/$ are NOT re-interpreted by the shell)
zcode --mode plan --prompt "$(cat /tmp/handoff.md)"

# Kimi: bounded regular-file adapter; >32 KiB is refused before CLI invocation.
kimi_relay_file "/tmp/handoff.md" "$KIMI_MODEL"

# Grok: pass the file's bytes as the inline arg via command substitution — the grok_relay helper
# uses `grok -p`, so no file needs to be readable from the isolated CWD. "$(cat …)" is NOT
# re-interpreted, so backticks/$ in the file are safe (same reason `gh --body-file` beats --body).
grok_relay "$(cat /tmp/handoff.md)"

# Antigravity: substitute the file into the arg (agy 1.3.x also reads stdin when -p is omitted)
agy_answer 300 -p "$(cat /tmp/handoff.md)" --model gemini-4-neon-high

# Claude: command-substitute the file into the prompt arg
claude_relay -p "$(cat /tmp/handoff.md)"
```

## Scenarios

### Scenario A — quick one-off question to one model
Use the inline baseline command above. Read the stdout, summarize. For Codex this is read-only
with no network; for **Grok** use the `grok_relay` helper — it is a cloud model (never "no
network"), and the helper keeps your other tools' config AND grok's own global rules out of the turn.
Kimi is agentic and must not be described as read-only.

### Scenario B — long prompt (a diff, a file, a spec)
1. Write the full context to `/tmp/handoff.md` (question at the top, then the code/diff).
2. For a second opinion use the lane's call from "Second opinion or delegated work"; otherwise feed it
   via the per-CLI stdin form above.
3. Summarize the model's answer; quote its concrete file:line claims verbatim.

### Scenario C — Party Mode / Council Mode (ask everyone)

When the user says `party mode`, `council mode`, `ask everyone`, `run all available models`,
`her şeyi dene`, or `hepsine sor`, preflight **every built-in lane plus every valid custom target**,
then invoke every lane that passes the existing availability, same-provider, provider-terms, and
data-egress gates. Same-provider lanes are admitted via native subagent transport, with their own
independent output/error receipt; if the harness lacks that transport, record unavailable with a
reason, never fall back to the same-provider CLI. For payload-only tasks, use a fresh per-lane
non-repository cwd AND disable inherited file/tool/command/MCP/hooks access through the transport,
including native-subagent permissions. If this cannot be established, record `blocked_egress`
and skip the lane; a frozen brief or empty cwd does not revoke inherited access. Explicitly
authorized repo tasks must stay within the approved access scope, not inherit broader permissions.
Normalize and freeze one canonical user brief
as documented in the reference; this does not promise identical total model context. Do not
install tools, log in, rotate auth, or silently substitute models to make the roster look complete.

Compatible cloud/CLI lanes may run in parallel. Antigravity stays sequential inside a multi-CLI
burst because of its documented hang (agy-only batch lanes are a separate case, below);
heavyweight local custom targets stay sequential unless their registry notes
explicitly permit concurrency. Capture one artifact and status receipt per lane. The parent
orchestrator—not one council member—synthesizes shared findings, unique findings, contradictions,
and skipped-lane reasons. Preserve dissent: majority vote is not evidence.

The full roster states, private run-directory contract, scheduling rules, synthesis format, separate
bookkeeping/useful-outcome rules, and GREEN gate are in [references/party-mode.md](references/party-mode.md).
This is a skill/protocol, not an executable council engine. Complete error accounting is not useful
success, and missing native receipts cannot be GREEN.

For an ordinary hand-picked 2+ model consensus, use the same frozen-prompt pattern with only the
requested lanes:

```bash
KIMI_MODEL="${HEADLESS_RELAY_KIMI_MODEL:-kimi-code/k3.1-pro}"
# Define opinion_run, gpt_answer, glm_answer, gemini_answer, lane_run, fable_relay, kimi_relay_file and grok_relay first.
# Slowest lanes first: GLM and Fable take minutes, Codex well under one.
glm_answer /tmp/handoff.md > /tmp/ans-glm.md 2>/tmp/ans-glm.err &
glm_pid=$!
(export HEADLESS_RELAY_RECEIPT=/tmp/ans-fable.json; fable_relay /tmp/handoff.md --tools "" --strict-mcp-config) > /tmp/ans-fable.md 2>/tmp/ans-fable.err &
fable_pid=$!
gpt_answer /tmp/handoff.md > /tmp/ans-gpt.md 2>/tmp/ans-gpt.err &
gpt_pid=$!
# Kimi: opt-in only, bounded file/deadline; preserve diagnostics and exact status.
kimi_relay_file "/tmp/handoff.md" "$KIMI_MODEL" > /tmp/ans-kimi.md 2>/tmp/ans-kimi.err &
kimi_pid=$!
# Grok lane — grok_relay runs with empty HOME + clean temp GROK_HOME (no config leak) + tools denied:
grok_relay "$(cat /tmp/handoff.md)" > /tmp/ans-grok.md 2>/tmp/ans-grok.err &
grok_pid=$!
if wait "$kimi_pid"; then kimi_status=0; else kimi_status=$?; fi
if [ "$kimi_status" -eq 0 ] && [ ! -s /tmp/ans-kimi.md ]; then kimi_status=3; fi
printf '%s\n' "$kimi_status" > /tmp/ans-kimi.status
# One status file per lane. Exit 0 with no answer is a failure (3) for every lane.
for lane in glm:$glm_pid fable:$fable_pid gpt:$gpt_pid grok:$grok_pid; do
  if wait "${lane#*:}"; then s=0; else s=$?; fi
  if [ "$s" -eq 0 ] && [ ! -s "/tmp/ans-${lane%%:*}.md" ]; then s=3; fi
  printf '%s\n' "$s" > "/tmp/ans-${lane%%:*}.status"
done
wait
# Gemini runs SEQUENTIALLY, AFTER the burst — agy 1.1.0 wedges inside a 3+ CLI burst (see below):
# agy 1.3.x exits 0 with EMPTY output when it denied a tool, so an empty answer is a failure (3):
if gemini_answer /tmp/handoff.md > /tmp/ans-gemini.md 2>/tmp/ans-gemini.err; then gemini_status=0; else gemini_status=$?; fi
if [ "$gemini_status" -eq 0 ] && [ ! -s /tmp/ans-gemini.md ]; then gemini_status=3; fi
printf '%s\n' "$gemini_status" > /tmp/ans-gemini.status
```

`glm_answer` covers a machine with ZCode instead of OpenCode: without an `opencode` binary it
goes straight to `zcode --prompt`.

Gemini caution: run the `agy` lane SEQUENTIALLY (before the burst or after it finishes), not
inside it — agy 1.1.0 reliably wedges when started alongside 3+ other concurrent model CLIs
(solo and pairwise runs are fine; a 5s stagger does not help). It is fast solo (~10-30s). See
the Antigravity section of [references/cli-reference.md](references/cli-reference.md).
That warning is the multi-CLI burst. It does not cover agy-only lanes for independent jobs
(the subsection below).

Before synthesis, read every `/tmp/ans-<lane>.status`. A nonzero status means that lane failed,
even if it emitted partial text: do not promote that artifact as an answer, keep its bounded
diagnostic and status, and keep the successful siblings. The statuses: 124 is a deadline (the
helper killed the lane's process group), 3 an empty answer (exit 0 with no text, for example
OpenCode's empty exit or a Gemini tool denial; the `.err` file says which), 2 input rejected,
4 Fable stopped on its budget cap (the text printed is the full answer of a tools-off turn, so
it can be used, but report that it passed the cap), 128+N a signal. The bare `wait` joins remaining
siblings; it is not a success check.

Report a timed-out lane as **no answer**, with its deadline and its cost. For the Claude/Fable
lanes the cost comes from the `HEADLESS_RELAY_RECEIPT` file (or the accounting line in `.err`):
a finished run reports `est_cost_usd`, a list-price estimate that is plan usage on a
subscription; a run killed at the deadline has no result event, so report "cost not reported"
with the receipt's thinking-token estimate. Per-lane deadlines and the start order are in
[references/party-mode.md](references/party-mode.md).

**Tools-off lanes answer in text only.** Every council prompt sent to a lane without tools says
that the model cannot run code or tools and must answer in text. Treat any "I ran it and got X"
claim from a tools-off lane as unverified: in one test a tools-off GLM-5.4 lane, given a counting
question, printed a script instead of an answer and twice reported a made-up "result" of that
script.

Then read the successful answer files and present a merged view: shared findings first, then each model's
unique points, then contradictions to resolve. A finding cited with a specific file:line by one
model beats a vague agreement from the others — verify before dismissing it as an outlier.

#### Batch jobs: parallel agy lanes

The caution above is about mixing `agy` into a burst with other model CLIs. Party / Council
Mode still keeps Antigravity out of that burst. Several `agy` processes, with no other model
CLI in the burst, are a different case.

Observed once, on 2026-11-01, with agy 1.3.x and one account (model `gemini-4-argon-high`):
4 to 6 parallel agy lanes watched 65 short vertical clips, one clip per call. 65 of 65
finished, 0 failures, about 5.7 minutes per clip on average. This is one observation, not a
guarantee, and it is not a retest of the 1.1.0 multi-CLI wedge.

Each call used the existing `agy_run` hard deadline at 900 s, with one retry on failure. A
lane claims an item with an atomic `mkdir locks/NN` plus an `inflight/NN` file holding the
lane PID. It skips an item whose output already exists, or whose inflight PID is alive, and
removes both markers when the item is done, so a relaunch resumes. The runner was started
detached, so it survives the calling agent's turn. (The sketch below now takes over a dead
claim under a second atomic `mkdir locks/NN.take`: in the offline test two lanes could both
reclaim the same dead claim with the old remove-and-recreate. A lane killed between that
`mkdir` and its `rmdir` leaves `locks/NN.take`; remove it by hand.) The aggregate index was built once, after
every lane had finished, not per item.

**Run agy from inside the item folder and name the clip.** Each item folder holds one file,
`clip.mp4`. The runner reads `prompt.md` before any `cd`, then runs
`cd items/NN && agy_run … --add-dir "$PWD"` and the prompt says "Watch clip.mp4 in your
workspace (read only that file)" — the `watch_clip` pattern. With `--add-dir items/NN` from the
batch root and a prompt that did not name the file, agy 1.5.23 on Neon could not find the clip:
`AGY_RO` denies `run_command`, agy has no listing tool and `read_file` on a directory fails, so
all three lanes of a test batch answered that they could not find the file, and the old sketch
published those refusals as answers.

**Do not publish a refusal.** `prompt.md` must ask for a first line that proves the clip was
watched, for example:

```text
Watch clip.mp4 in your workspace (read only that file).
If you watched it, make the first line exactly: WATCHED clip.mp4
If you cannot open or watch it, make the first line exactly: NO CLIP, and say why.
Then give every on-screen text line and the spoken words, with times.
```

The runner publishes `out/NN.md` only when the answer's first non-empty line is
`WATCHED clip.mp4` (case-insensitive, Markdown `*`/`` ` `` ignored). Anything else, such as "I
could not find the file", returns 5 and is retried once; it is never published, and the next
launch can claim the item again. A positive marker beats matching refusal phrases, because the
spoken words in a clip can contain "I can't see" or "could not find" too. The marker is a
format check, not proof: a model can still claim to have watched a clip it did not read, so
spot-check a few answers against the clips.

**macOS.** `setsid` is Linux-only (not on macOS's `PATH`); the Python line in the sketch does
the same detach with the `python3` the skill already needs. macOS `/bin/bash` is 3.2, which has
no `$BASHPID` (it expands to an empty string), so a lane that recorded `$BASHPID` wrote an empty
PID and a crashed lane's claim was never reclaimed. The sketch takes the lane PID from a child's
`$PPID` instead, which works on bash 3.2 and later; `scripts/test-agy-batch.py` runs it under
every bash it is given, including 3.2.57. One run on macOS (2026-12-04, agy 1.5.23, `/bin/bash`
3.2.57, the sketch as shipped with `LANES=5`): after the Python detach line the runner had parent
PID 1 and its own process group, and it kept running after the launching shell exited.

```bash
# runner.sh — sketch of an agy-only batch. Not a shipped helper, not a guarantee.
# Define agy_run, AGY_RO and agy_home once first. No other model CLI in the burst.
# Layout: prompt.md (names clip.mp4 and asks for the WATCHED line) and items/NN/clip.mp4.
# Works on bash 3.2 (macOS /bin/bash) and later. One clip per call; agy_run 900; one retry.
# Detach so the batch outlives the calling agent's turn:
#   Linux: setsid nohup bash runner.sh </dev/null >runner.log 2>&1 &
#   macOS (no setsid): nohup python3 -c 'import os,sys; os.fork() and os._exit(0); os.setsid(); os.execvp(sys.argv[1], sys.argv[1:])' bash runner.sh </dev/null >runner.log 2>&1 &
LANES=5
AH=$(agy_home) || exit   # keeps your own skills and rules out of every lane
P=$(cat prompt.md) || exit 2   # read the prompt before any cd
[ -n "$P" ] || exit 2
RUN=$$   # this launch; an item that failed in this launch is not tried again until the next one
mkdir -p locks inflight out failed
claim() { # $1 = NN, $2 = this lane's PID. 0 = this lane owns it. mkdir is the atomic claim.
  [ -s "out/$1.md" ] && return 1
  took=
  if ! mkdir "locks/$1" 2>/dev/null; then
    pid=$(cat "inflight/$1" 2>/dev/null || true)
    # alive owner, or a claim that has not recorded a PID yet: leave it
    if [ -z "$pid" ] || kill -0 "$pid" 2>/dev/null; then return 1; fi
    # dead owner: one lane takes the claim over, under a second atomic mkdir
    mkdir "locks/$1.take" 2>/dev/null || return 1
    took=1
    if [ "$(cat "inflight/$1" 2>/dev/null || true)" != "$pid" ]; then
      rmdir "locks/$1.take"; return 1   # someone else took it, or it finished
    fi
  fi
  printf '%s\n' "$2" > "inflight/$1"
  [ -z "$took" ] || rmdir "locks/$1.take"
  # re-check under the claim: another lane may have finished this item since the first check
  if [ -s "out/$1.md" ] || [ "$(cat "failed/$1" 2>/dev/null)" = "$RUN" ]; then
    rm -f "inflight/$1"; rmdir "locks/$1" 2>/dev/null || true; return 1
  fi
}
watched() { # 0 = the first non-empty line is the marker prompt.md asks for
  printf '%s\n' "$1" | sed -n '/[^[:space:]]/{p;q;}' | tr -d '*`\r' \
    | grep -Eqix '[[:space:]]*WATCHED clip\.mp4[[:space:]]*'
}
run_one() { # $1 = items/NN/, $2 = NN. Publish out/NN.md only after a watched, non-empty answer.
  try() {
    text=$(cd "$1" && HOME=$AH AGY_CLI_DISABLE_AUTO_UPDATE=true agy_run 900 -p "$P" --no-server \
      --model gemini-4-neon-high --add-dir "$PWD" --settings "$AGY_RO" </dev/null) || return $?
    [ -n "$text" ] || return 3   # empty answer: existing agy 1.3.x failure
    if ! watched "$text"; then
      printf 'item %s: no "WATCHED clip.mp4" first line, not published\n' "$2" >&2
      return 5
    fi
    printf '%s\n' "$text"
  }
  try "$1" "$2" > "out/$2.md.tmp" || try "$1" "$2" > "out/$2.md.tmp" || return $?
  mv "out/$2.md.tmp" "out/$2.md"
}
lane() {
  me=$(exec sh -c 'echo "$PPID"')   # this lane's PID; $BASHPID is empty on bash 3.2
  [ -n "$me" ] || { echo "lane: cannot read its own PID" >&2; return 1; }
  for dir in items/*/; do
    [ -f "${dir}clip.mp4" ] || continue
    id=$(basename "$dir")
    claim "$id" "$me" || continue
    run_one "$dir" "$id" || { rm -f "out/$id.md.tmp"; printf '%s\n' "$RUN" > "failed/$id"; }
    rm -f "inflight/$id"
    rmdir "locks/$id" 2>/dev/null || true
  done
}
n=0
while [ "$n" -lt "$LANES" ]; do lane & n=$((n + 1)); done
wait
# One aggregate index, after every lane has finished — not inside the loop.
: > index.txt
for f in out/*.md; do [ -f "$f" ] && printf '%s\n' "$f" >> index.txt; done
```

The model id has to be one this account's `agy models` lists. The 2026-11-01 run used
`gemini-4-argon-high`; Argon left Antigravity on 2026-11-30 (see the Gemini notes in
references/cli-reference.md). The sketch named `gemini-4-hydrogen-high` from 2026-11-25 and now
names `gemini-4-neon-high`, the default Gemini model since 2026-12-02 (`gemini-4-hydrogen-high`
is the fallback). **One observation on Neon** (2026-12-03, agy 1.5.23, macOS): three 3 s clips
with on-screen text and speech, three lanes, this layout (`clip.mp4` per folder, run from the
item folder, a prompt that names the file): 3 of 3 correct, text and speech word for word, 33 s
for the whole batch. That run's prompt did not yet ask for the `WATCHED` line. **One run of the
sketch as shipped** (2026-12-04, agy 1.5.23, Neon, macOS `/bin/bash` 3.2.57, the example
`prompt.md` above, `LANES=5`, the Python detach): three real 3 s clips plus one item whose
`clip.mp4` was a text file. After 38 s the three real clips were published, each with the first
line `WATCHED clip.mp4` and the on-screen text and speech correct. The fake item was tried twice
and not published; `failed/04` held the launch PID, and `locks/` and `inflight/` were empty
afterwards. The races and negative mutations are covered by the offline test with a stub
`agy_run`. An empty answer
is still a failure: agy 1.3.x exits 0 with no text when it denies a tool, which is why the
sketch treats empty output as exit 3 (the same rule as `agy_answer`). A failed attempt does not
leave `out/NN.md`; it leaves `failed/NN` with the launch's PID, so other lanes of the same
launch do not retry it (one attempt plus one retry per launch), and the next launch can claim it.

### Scenario D — the model must read the repo or run git/gh
Only Codex needs special handling: its default sandbox blocks file writes AND the network.
Sandbox and network are independent axes — enable both explicitly:

```bash
codex exec --sandbox workspace-write -c model="gpt-6.3-astra" \
  -c 'sandbox_workspace_write.network_access=true' \
  "review the uncommitted changes and flag correctness bugs"
```

`codex exec` is non-interactive and never prompts for approval. Do NOT pass
`--ask-for-approval` — exec rejects it with `unexpected argument` (that flag belongs to
interactive `codex`). `--full-auto` still parses but is a hidden deprecated compat alias: it
sets `--sandbox workspace-write` and pins approvals to `never` — it does NOT enable network,
and it suppresses any config-driven approval escalation. Also note `codex exec` LOADS
`~/.codex/config.toml` (`sandbox_mode`, `approval_policy`, reviewer features), so headless
behavior varies per machine — pass explicit flags, or add `--ignore-user-config` when you need
machine-independent runs. OpenCode runs agentic with repo access in its default run mode.

**When Codex reads untrusted text with the network on** (PR diffs, issues, web pages), the
command above lets the model read every file your user can read: `.env` files, shell rc files
that export keys, cloud credentials. A permissions profile can keep those unreadable and limit
the network to the hosts the task needs. On codex-cli 0.167.2 (macOS) a test with a canary file
showed:

- `--sandbox workspace-write` (or `-c sandbox_mode="workspace-write"`) **replaces** the
  `default_permissions` profile from `config.toml`. A `.env` file and a shell rc file that the
  profile denied became readable.
- Under a profile, `sandbox_workspace_write.network_access=true` does not open the network. The
  profile's own `[permissions.<name>.network] enabled = true` does.
- The profile's domain allowlist is enforced only with `--enable network_proxy`, an experimental
  feature in 0.167.2. Without it, `example.com` answered 200. With it, that request failed while
  `gh` calls to api.github.com still worked.

Profile and command (use absolute paths; deny every file that holds a key):

```toml
[permissions.review-net]
extends = ":workspace"

[permissions.review-net.filesystem]
"/Users/you/.zshrc" = "deny"
"/Users/you/.zshenv" = "deny"

[permissions.review-net.filesystem.":workspace_roots"]
"**/.env" = "deny"
"**/.env.local" = "deny"

[permissions.review-net.network]
enabled = true
mode = "full"

[permissions.review-net.network.domains]
"api.github.com" = "allow"
"github.com" = "allow"
"codeload.github.com" = "allow"
```

```bash
codex exec --enable network_proxy -c default_permissions="review-net" \
  -c approval_policy="never" -c model="gpt-6.3-astra" -c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}" \
  "review PR 123 with gh pr diff and flag correctness bugs"
```

`approval_policy="never"` matters when your config uses `on-request` with an auto-reviewer. That
combination can re-run a blocked command outside the sandbox (see the escalation note in
[references/cli-reference.md](references/cli-reference.md)). Check the profile without a model
call: `codex sandbox --enable network_proxy -P review-net -- cat .env` must fail with
`Operation not permitted`.

**Grok is not the lane for repo- or diff-context work** — the `grok_relay` helper denies all tools
and runs in an empty dir, so Grok never reads your repo (by design: it relays only the prompt you
give it). For "read the repo / review the diff / run git", use Codex (above), Gemini, GLM, or
Claude, which read files in place. To get Grok's take on a diff, capture it to a file and pass the
text: `grok_relay "$(cat /tmp/diff.txt)"`.

**Kimi `-p` is agentic and uses its `auto` permission policy.** It cannot be combined with
`--plan`, so do not describe a native Kimi headless run as read-only. For a review, pass the diff
or relevant file text in the prompt. Give Kimi a repository working directory only when the user
explicitly wants an agentic repo task and the user's static Kimi permission rules are suitable.

### Scenario E — structured JSON output for scripting

| CLI | Flag | Extract the answer |
|-----|------|--------------------|
| Codex | `--json` (JSONL events) or `-o out.txt` (last message to file) | parse JSONL, or read `out.txt` |
| OpenCode | `--format json` | `jq` over the raw event JSON |
| ZCode | `--json` | `jq -r '.response'`; session id = `.sessionId`, token usage under `.usage` |
| Kimi | helper arg `stream-json` | JSONL Assistant/Tool messages; capture and inspect the raw stream before selecting the final Assistant message |
| Grok | `--output-format json` | `jq -r '.text // .result'` |
| Antigravity | `--output-format json` (agy 1.3.x) | `jq -r '.response'`. An empty `.response` or any `.denied_actions` entry means a tool was refused; agy 1.1.x has no JSON mode |
| Claude | `--output-format json` | `jq -r '.result'`; session id = `.session_id`, cost = `.total_cost_usd` |

```bash
result=$(claude_relay -p "summarize the repo" --output-format json)
echo "$result" | jq -r '.result'
```

### Scenario F — multi-turn / resume a session
Every CLI is stateless per headless call unless you thread the session id (run from the same
directory).

```bash
sid=$(claude_relay -p "start a review" --output-format json | jq -r '.session_id')
claude_relay -p "now check the error paths" --resume "$sid"
```

`codex exec resume --last`, `opencode run -c` (continue) or `-s <id>`, `grok -r [id]` /
`grok -c`, `zcode --resume sess_<id>` / `zcode -c`, `agy -c` / `agy --conversation <id>` are
the equivalents. See [references/cli-reference.md](references/cli-reference.md). **Grok caveat:**
`grok_relay` uses a fresh temp working dir per call and Grok keys sessions by working dir, so
relayed calls don't resume one another. For multi-turn Grok work, run `grok` yourself from one
stable dir (point `HOME` and `GROK_HOME` at empty dirs, and auth via `GROK_AUTH_PATH`, to keep both
config leaks closed), or use another lane.

Kimi `-c` / `-S <id>` are only for an explicitly approved agentic session from a stable
working directory. The fresh-directory `kimi_relay` helper is intentionally one-shot.

### Scenario G — built-in code review of the current repo
Use **Codex** for repo-diff review; its review affordance beats a hand-written prompt:

```bash
codex exec review -c model="gpt-6.3-astra" -c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}" --uncommitted   # staged + unstaged + untracked
```

Prefer Codex for repo review. `grok --check` runs Grok in the repo with its tools, so it reads
your files and (as a cloud model) transmits what it reads. If you want Grok's opinion on a diff,
capture it to a file (`git diff > /tmp/diff.txt`) and pass the text through `grok_relay` (tools
denied, empty working dir) — don't point Grok at the repo itself.

### Scenario H — image / video generation (not just text)
Media generation is model-agnostic — use whichever lane the user prefers. **Images**: Codex or
Gemini (agy) generate them with no whole-repo bundle (still cloud models that transmit what they
read); Grok can too, via `grok_media`.
**Video**: only Grok has it (`image_to_video`, `reference_to_video`), so video means a `grok_media`
call. The pattern: tell the model to call its image tool IMMEDIATELY, save to the working
directory, print the path, then read it back. agy 1.3.x is the exception: it uses a subagent and
its own conversation folder (see the agy block below).

Codex and agy do NOT bundle the repo (wire-verified). Codex writes straight into your output
directory; agy 1.3.x writes into its own conversation folder, and `agy_image` copies the file out without overwriting anything:

```bash
# GPT (Codex): built-in image_gen. Two reliability rules (see reference for the why):
#   1. Avoid `ultra` effort — it auto-delegates subagents and spirals into doc lookups
#      instead of calling the tool. `max` and below work fine (max ran in ~55s).
#   2. Redirect stdin from /dev/null — a positional-arg prompt can otherwise block on
#      "Reading additional input from stdin". macOS has no `timeout`; use perl's alarm.
# Pinned to gpt-6.3-astra like every GPT recipe in this skill (image_gen live-verified on it
# 2026-12-13). --skip-git-repo-check lets the run start in an output dir that is not a git repo.
cd /path/to/output-dir
perl -e 'alarm shift; exec @ARGV' 480 \
  codex exec --skip-git-repo-check --sandbox workspace-write -c model="gpt-6.3-astra" \
  -c model_reasoning_effort="max" "$(cat /tmp/img-brief.md)" </dev/null

# Gemini (agy 1.3.x): the 1.1.0 generate_image prompt now ends empty (print mode denies the shell
# call the model makes instead). Run agy_image SOLO (the agy parallel-burst hang applies to media
# too). The Google-account login covers it: no API key, no OpenRouter. Verified 2026-10-14 on
# agy 1.3.4 with 3.8 Flash; re-run 2026-11-25 on agy 1.5.17 with Gemini 4 Hydrogen (High). The model
# below is now gemini-4-neon-high, the default since 2026-12-02. One Neon run on 2026-12-03 (agy
# 1.5.23, macOS): exit 0 in 41 s, saved a 199 KB JPEG matching the prompt. One run, not a guarantee:
# an earlier Neon run (2026-11-25) returned no SAVED: path; if it fails, use gemini-4-hydrogen-high
# (details in references/cli-reference.md). Use the id, not the display name: agy 1.6.3 renamed those.
# agy 1.3.x: images come from the built-in image-generator subagent and land in agy's own
# conversation folder; copy one out only if the reported path, symlinks resolved, is inside THIS run's folder,
# and never over an existing file (exit 4 if the name is taken)
# Known limit: OUTPUT-DIR is opened again after the run, so use a folder that no other process
# renames or replaces while agy is generating.
agy_image() (   # usage: agy_image "description" OUTPUT-DIR   (exit 3 = no image, 4 = not saved: name taken)
  command -v jq >/dev/null 2>&1 || { echo "agy_image: needs jq to read agy's JSON" >&2; exit 2; }
  [ -d "$2" ] || { echo "agy_image: OUTPUT-DIR is not a directory: $2" >&2; exit 2; }
  W=$(mktemp -d "${TMPDIR:-/tmp}/agyimg.XXXXXX") && W=$(cd "$W" && pwd -P) || exit 1
  trap 'rm -rf "$W"' EXIT
  # a write probe first, so an unwritable OUTPUT-DIR fails before any generation
  probe=$(mktemp "$2/.agyimg.XXXXXX") && rm -f "$probe" || { echo "agy_image: cannot write to $2" >&2; exit 2; }
  out=$(cd "$W" && agy_run 600 -p "Use your image-generator subagent now to generate $1. Do not call MCP or memory tools, and do not run shell commands. When done, print exactly: SAVED: <absolute path>." \
    --model gemini-4-neon-high --output-format json </dev/null)
  rc=$?; [ "$rc" -eq 0 ] || exit "$rc"
  cid=$(printf '%s' "$out" | jq -r '.conversation_id // empty')
  src=$(printf '%s' "$out" | jq -r '.response // empty' | sed -n 's/^SAVED: //p' | tail -n 1)
  case "$src" in
    ''|*..*) echo "agy_image: no usable SAVED path; denied: $(printf '%s' "$out" | jq -c '.denied_actions')" >&2; exit 3 ;;
    "$HOME/.gemini/antigravity-cli/brain/$cid/"*) ;;
    *) echo "agy_image: path is outside this run's folder: $src" >&2; exit 3 ;;
  esac
  { [ -n "$cid" ] && [ -f "$src" ] && [ ! -L "$src" ]; } || { echo "agy_image: file missing" >&2; exit 3; }
  # the prefix check above is only textual: resolve symlinks in both folders and check again
  bd=$(cd "$HOME/.gemini/antigravity-cli/brain/$cid" 2>/dev/null && pwd -P) &&
    sd=$(cd "${src%/*}" 2>/dev/null && pwd -P) || { echo "agy_image: cannot resolve $src" >&2; exit 3; }
  case "$sd/" in
    "$bd"/*) src="$sd/${src##*/}" ;;
    *) echo "agy_image: path leaves this run's folder through a symlink: $src" >&2; exit 3 ;;
  esac
  # publish without reusing a pathname: create the temp file exclusively through a descriptor on
  # OUTPUT-DIR, write it through its own descriptor, link(2) it to the final name (fails on any
  # existing file, directory or symlink, follows none), then check the name holds that same inode
  python3 -I -c '
import os, sys
src, out = sys.argv[1], sys.argv[2]
name, dst = os.path.basename(src), os.path.join(sys.argv[2], os.path.basename(src))
dfd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
sfd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
tmp = ".agyimg.%d.%s" % (os.getpid(), os.urandom(6).hex())
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
try:
    while True:
        buf = memoryview(os.read(sfd, 1 << 20))
        if not buf:
            break
        while buf:
            buf = buf[os.write(fd, buf):]
    try:
        os.link(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)
    except FileExistsError:
        print("agy_image: %s already exists; not overwriting (the image is still at %s)" % (dst, src), file=sys.stderr)
        sys.exit(4)
    except OSError as e:
        print("agy_image: could not hard-link into %s (%s); the image is still at %s" % (out, e.strerror, src), file=sys.stderr)
        sys.exit(1)
    if os.stat(name, dir_fd=dfd, follow_symlinks=False).st_ino != os.fstat(fd).st_ino:
        print("agy_image: %s changed while it was being published; check it by hand" % dst, file=sys.stderr)
        sys.exit(1)
    print(dst)
finally:
    try:
        os.unlink(tmp, dir_fd=dfd)
    except OSError:
        pass
' "$src" "$2"
)
agy_image "a simple green square on a white background" /path/to/output-dir
```

Grok media (image or video) goes through the `grok_media` helper (define it once, see the Grok
section): empty `HOME` + clean temp `GROK_HOME` (no config leak), auth via `GROK_AUTH_PATH` or
`XAI_API_KEY`, a media-only `--tools` allow-list (MCP meta-tools stripped). grok runs in an empty
non-git dir (never your output dir); media is written under the temp `GROK_HOME`, then the helper
publishes only this call's artifacts into your output dir (collision-safe, rolled back on failure):

```bash
# grok_media BRIEF-FILE OUTPUT-DIR — empty HOME + clean temp GROK_HOME, media tools only. The brief
# tells Grok to call image_gen and save to the current directory (the temp GROK_HOME session dir);
# the helper then publishes that artifact into OUTPUT-DIR, collision-safe, rolled back on failure.
grok_media /tmp/img-brief.md /path/to/output-dir
```

Codex and Grok briefs must say: "call your image tool immediately — do NOT research docs, spawn
subagents, or use any skill — generate <description>, save to the current directory, print
`SAVED: <path>`." `agy_image` writes its own prompt, which asks for the image-generator subagent
and rules out MCP and shell calls. Tool names differ: Grok/Codex = `image_gen`; agy 1.1.0 had
`generate_image`, and agy 1.3.x uses the `image-generator` subagent. Codex also mirrors outputs
to `~/.codex/generated_images/<session>/`.

Per-target support (detail in [references/cli-reference.md](references/cli-reference.md)):

| Target | Headless media generation |
|--------|---------------------------|
| GPT (Codex) | YES — built-in `image_gen` via `codex exec` on `gpt-6.3-astra`; avoid `ultra` (auto-delegation spiral, `max` works in ~55s), close stdin (`</dev/null`), direct "call the tool now" prompt (verified: blue-circle + green-square PNGs on earlier GPT models, a blue-circle PNG on 6.3 Astra). No whole-repo bundle (still a cloud image API) |
| Gemini (agy) | YES (image only) — agy 1.3.x: built-in `image-generator` subagent through `agy_image`; the 1.1.0 `generate_image` prompt now ends empty. No API key / no OpenRouter (Google login covers it), ~80 s. The file lands in `~/.gemini/antigravity-cli/brain/<conversation_id>/` and `agy_image` copies it out after a path check and never overwrites an existing file (verified 2026-10-14 on 1.3.4: 1024×1024 JPEGs). Run SOLO — the agy parallel-burst hang applies. No native video tool. No whole-repo bundle (still a cloud image API) |
| Grok | YES — `image_gen` / `image_edit` / `image_to_video` / `reference_to_video`, Imagine backend; the ONLY lane with video. Run via **`grok_media`** (hermetic `env -i` + empty HOME + clean temp GROK_HOME; allow-lists ONLY the 4 media tools with `--tools` — `--deny '*'` would block image_gen — binary-observed on 0.2.101). grok runs in an empty non-git dir; image_gen writes under the temp GROK_HOME, and the helper publishes the artifact into your output dir by copying it to a temp there and atomically hard-linking it to a free name (no-clobber, no-follow; a no-hardlink fs and newline-in-name both **fail closed**; rolls back only this call's own files on failure and never removes the output dir). The answer/manifest live in a separate control base grok is never given a path to |
| GLM / Kimi / Claude | No headless image generation in these CLIs |

### Scenario I — watch a video (video understanding)

Asking a model to *watch* a local clip (describe it, transcribe it, pick a usable window, flag
brand risks) is not the same as generating one. Live-tested 2026-10-09; rows that name a later date
were re-tested then:

| Target | Can it watch a local clip headlessly? |
|--------|---------------------------------------|
| Gemini (agy, `gemini-4-neon-high`) | **YES** — the default video lane since 2026-12-02. On a 4.5 s test clip (agy 1.5.21, macOS, the `watch_clip` flow) it read both on-screen lines and the two spoken sentences word for word, with times, in 24 s. The lane to use for talks, interviews, jokes, quotes |
| Gemini (agy, `gemini-4-hydrogen-high`) | **YES** — the default video lane from 2026-11-25 to 2026-12-02 and a working fallback. On a 4 s test clip (agy 1.5.17, the `watch_clip` flow) it read the on-screen text and returned the speech split by sentence with times, in 21 s; Neon (High) gave the same answer in 34 s that day and `"Gemini 4 Carbon (High)"` in 216 s |
| Gemini (agy, `"Gemini 3.8 Flash (High)"`) | **YES, until 2026-11-30** — ~1 frame/s plus an automatic speech transcript (no raw audio); the default video lane until 2026-11-25 and still correct on that test (51 s). It leaves Antigravity on 2026-11-30, so do not pin it |
| Gemini (agy, `"Gemini 4 Argon (High)"`, Google AI Ultra / eligible Enterprise only; leaves Antigravity on 2026-11-30) | **YES** — one 20 s test (2026-10-14, agy 1.3.4, the `watch_clip` flow with the model swapped): speech came back split by sentence, with start and end times within about 0.6 s of word-level STT cue times (3.8 Flash returned one block in that run but split by sentence in two later runs, so this is not a clear difference). It also listed five booth names that the frames at that timestamp do not show, so check on-screen text and names against the frames |
| GLM-5.3-Flash | **Frames only, no speech**, and only through the Coding Plan API's `video_url` part. `opencode` lists the model as video-capable but its provider rejects video (and `run` exits 0 with empty output); `zcode --attach` forwards an empty placeholder |
| Grok 4.7 | **NO** — `read_file` skips video as binary and the headless CLI forwards only image blocks |
| GPT (Codex), Claude | Not tested |

```bash
# Gemini: clip alone in a fresh private dir (re-encoded to ~540p), outside a multi-CLI burst, bounded
watch_clip() (   # subshell: its own EXIT trap, so each clip's workspace is removed, also in a loop
  W=$(mktemp -d "${TMPDIR:-/tmp}/watch.XXXXXX") && W=$(cd "$W" && pwd -P) || exit 1   # absolute, even if TMPDIR is relative
  trap 'rm -rf "$W"' EXIT
  ffmpeg -nostdin -v error -i "$1" -vf scale=-2:540 \
    -c:v libx264 -crf 30 -c:a aac -b:a 96k "$W/clip.mp4" || exit 1
  P=$(cat "$2") || exit 1   # read the prompt before cd; keep it out of the workspace
  # agy can hang: agy_run (define it once, above) stops it after 300 s with exit 124
  # AGY_RO keeps it answer-only; on agy 1.5.13 `--mode plan` ended this prompt empty
  # agy_home keeps your own skills out of the run; --no-server (agy 1.6.0+) keeps a shared agy server,
  # which runs with your real home, from answering instead
  H=$(agy_home) || exit
  out=$(cd "$W" && HOME=$H AGY_CLI_DISABLE_AUTO_UPDATE=true agy_run 300 -p "$P" --no-server \
    --model gemini-4-neon-high --add-dir "$W" --sandbox --settings "$AGY_RO" </dev/null)
  rc=$?; [ "$rc" -eq 0 ] || exit "$rc"
  # agy 1.3.4 exits 0 with EMPTY output when it auto-denied a tool ("jetski: no output produced")
  [ -n "$out" ] || { echo "watch_clip: empty answer; agy probably denied a tool" >&2; exit 3; }
  printf '%s\n' "$out"
)
watch_clip input.mp4 watch-prompt.md   # the prompt has to name the file: "Watch clip.mp4 ..."
# many clips, one after another: while IFS= read -r f <&3; do watch_clip "$f" watch-prompt.md; done 3< clips.txt
```

That loop is sequential, and `watch_clip` still uses a 300 s deadline. agy-only parallel lanes
for independent clips, with no other model CLI, are the separate 2026-11-01 observation in
Scenario C ("Batch jobs: parallel agy lanes"): 900 s, one retry, not a retest of the multi-CLI hang.

The prompt should say: read only `clip.mp4`, no web search, no new files, timestamps, verbatim
speech with `[unclear]` for unclear words, say plainly if audio is unavailable. Zoom into the frame
yourself before acting on a model's brand-safety flag (a sponsor logo was misread as an offensive
word in testing), and take speaker names from the on-screen lower third, not from the model (two
runs on one clip named two different people). GLM API recipe, the CLI failure details and the Grok source evidence:
[references/cli-reference.md](references/cli-reference.md), "Video understanding".

## Claude target: subprocess vs in-session subagent

First clear the compliance gate above — both methods below are off-limits when a non-Anthropic
harness is the orchestrator. Two ways to hand off to Claude, and they are NOT interchangeable:

| Method | When to use |
|--------|-------------|
| Native subagent (`model: "inherit"` only when the parent already runs the desired variant) | In-session, no subprocess, result returns straight to the orchestrator. When switching variants, select a supported explicit full model id instead of assuming an alias picks that variant. |
| `claude_relay -p …` | When Claude must run truly parallel alongside the codex/opencode/grok subprocesses in one shell burst, or you need a clean JSON transcript with its own session id. Native model selection unless explicitly overridden. |
| `fable_relay PROMPT-FILE …` / `fable_relay_deep PROMPT-FILE …` | Every handoff to Claude Fable 5.2: RePrompter-built prompt. Council mode (`high`, 600 s; a dollar cap only with metered credentials) by default; deep mode (`max` + `ultrathink`) only for a narrow follow-up (see the Fable 5.2 lane section). |

Native selection is version- and policy-dependent, not a guarantee of the served model.
The [current subagent docs](https://code.claude.com/docs/en/sub-agents) accept aliases, full model
ids, and `inherit`. A matching-family alias can preserve the parent's full id and `[1m]` suffix;
aliases do not invariably collapse variants. Before **2.1.251**, `CLAUDE_CODE_SUBAGENT_MODEL`
overrode invocation/frontmatter choices, including `inherit`. Current precedence is invocation
model → frontmatter model → `CLAUDE_CODE_SUBAGENT_MODEL` → parent model; setting
`CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` forces the environment choice instead. Managed model
allowlists/denylists still apply. Check the installed version, environment, and policy before
relying on inheritance. Passing an id intact is not entitlement or served-model proof; the
explicit `modelUsage` capability probe in the CLI reference is a separate, compliance-gated step.

An orchestrator's native subagents spawn its OWN provider's models only — they cannot reach
another provider. That is why cross-provider targets ALWAYS require a headless shell call,
while a same-provider second opinion should stay in-session as a subagent.

## Orchestration rules

1. The orchestrating agent does the work. The user only says "ask X" — the orchestrator
   prepares the prompt, picks inline vs file, runs the shell command(s), and reports the result.
2. Default to the safest target-specific baseline. Codex is read-only/no-network by default;
   Kimi `-p` is agentic, so pass review context as prompt text unless repo access was explicitly
   requested. Escalate write/network capability only when genuinely needed — never silently.
3. For multi-model runs, launch all commands in one message so they run concurrently, then
   `wait`.
4. Never paste secrets into a prompt file or command. Reference config by name only.
5. Report faithfully: if a model errored or timed out, say so with its stderr — do not fabricate
   an answer.
6. **Grok goes through `grok_relay` / `grok_media`.** They run it under a hermetic `env -i` (only an
   allowlist reaches grok) with an empty `HOME` + a clean temp `GROK_HOME` (so it can't read your
   `~/.claude` / `~/.cursor` / `~/.codex` config OR grok's own `~/.grok/AGENTS.md` into the turn) with
   tools denied; never hand-roll a raw `grok` call for a relay. It stays a cloud model — relay only the
   prompt you give it, never point Grok at the repo.

7. Keep Kimi subscription relays direct user-triggered and interactive; no cron, unattended
   batch, data annotation or always-on service. Use metered Kimi Platform for automation.

## Reference files

| File | Contents |
|------|----------|
| [SECURITY.md](SECURITY.md) | **Grok data egress**: the historical whole-repo upload, xAI's 2026-07-15 open-sourcing + the source audit, the residual concerns (global-rule leak, unverifiable binary), and per-user hardening / migration for people who already ran Grok |
| [references/cli-reference.md](references/cli-reference.md) | Full per-CLI flag tables, model ids, ZCode setup recipes (incl. the app 3.14.5 shim), output-format shapes, session resume, sandbox/network detail, the Grok data-egress detail, video understanding (which lanes can watch a clip), troubleshooting |
| [scripts/print-model-catalog.sh](scripts/print-model-catalog.sh) | Machine-local catalog snapshot (`codex debug models` / `agy models` / `grok models`). Not a published menu. |
| [references/anthropic-terms.md](references/anthropic-terms.md) | Compliance detail: Anthropic subscription-routing block, Commercial Terms D.4, Fable 5 safeguards, enforcement history, plus the OpenAI / xAI / Z.ai / Google provider-terms matrix, with citations |
| [references/reprompter-relay.md](references/reprompter-relay.md) | Pairing recipe: run a prompt-engineering skill (e.g. RePrompter) before relaying a nontrivial task; documents the RePrompter handoff contract |
| [references/custom-targets.md](references/custom-targets.md) | User-connected targets: `~/.agents/relay-targets.json` registry for local models (Ollama, LM Studio, MLX) and other one-shot CLIs — field contract, preflight, security rules |
| [references/role-routing.md](references/role-routing.md) | Generic, configurable role-to-lane routing template: per-role primary/fallback/third table, example invocations for the Codex, Claude, GLM (custom lane) and Gemini lanes, the different-family rule for reviewers and judges, and the general fallback order |

## Troubleshooting (core)

| Symptom | Fix |
|---------|-----|
| You ran an OLD `grok` (pre-open-source) inside a real repo | Earlier shipped versions uploaded the whole repo + git history to xAI. Update grok; follow [SECURITY.md](SECURITY.md) to check your logs and rotate any exposed secrets. New calls via `grok_relay` relay only the prompt |
| "Is the Grok lane read-only / local?" | No — Grok is a cloud model; your prompt goes to xAI. `grok_relay` keeps your other tools' config and grok's own globals out of the turn and denies tools, but never call it "read-only" or "local" |
| Codex: `unexpected argument '--ask-for-approval'` | `codex exec` never prompts; drop the flag (Scenario D) |
| Codex: "network access restricted" / `gh` fails | Add `--sandbox workspace-write -c 'sandbox_workspace_write.network_access=true'`. If the run reads untrusted text, use a permissions profile with a domain allowlist instead, because `--sandbox` replaces the profile's file denies (Scenario D) |
| Codex answer seems shallow | For `gpt-6.3-astra`, the bundled catalog (from the 0.177.3 release) lists `low`; a refreshed account catalog showed `medium` on 2026-12-13. The answer recipes pass `-c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"`; add it, and `-c model="gpt-6.3-astra"`, to any hand-written `codex exec` call |
| Prompt with backticks / `$` mangled or runs as a command | Use the file + stdin form, not inline `"…"` |
| Grok stderr shows `AuthorizationRequired` / `Skipping MCP tool` but stdout arrives | Cosmetic startup noise — pipe `2>/dev/null` |
| `grok models` prints "You are not authenticated." — but a model list appears right below it | Cosmetic: the header mirrors the expired cached token read at process start; the same call then refreshes the token and fetches the catalog. A model list in the output means Grok is **available** — do not skip the lane. Only "not authenticated" with NO model list is real (auth.json missing → `grok login`; auth.json present → one bounded real call decides). See the Grok availability ladder in [references/cli-reference.md](references/cli-reference.md). `--yolo` / `--always-approve` are permission flags, never an auth fix |
| Grok `-p` prints nothing for 2+ minutes (stderr may show `worker quit with fatal: Transport channel closed, when Auth(AuthorizationRequired)`, or nothing at all) | The run hangs instead of exiting. Kill it; if the fatal auth line is present run `grok login` and retry once; if it hangs again the relay/service side is down — skip Grok and report it. Always wrap unattended grok calls in a timeout |
| Grok cites unrelated tweets / web pages | You're not going through `grok_relay` — its `--deny '*'` blocks the web-search tool. Route the call through the helper |
| Grok says a tool was "blocked by policy" | Expected under `grok_relay`'s `--deny '*'` — a text relay needs no tools, the text answer still arrives. For media use `grok_media` (allow-lists only the 4 media tools via `--tools`, so image_gen still runs) |
| Grok exits 1 instantly, stderr `Not signed in` though `grok login` is fine (subscription auth) | grok 1.0.x's seatbelt is kernel-enforced: plain `--sandbox strict` denies reading `GROK_AUTH_PATH` outside the sandbox | Already handled since v3.1.0: the helpers write `$GROK_HOME/sandbox.toml` (`relayauth` = strict + read_write on only the auth dir) and pass `--sandbox relayauth`. Seeing this means a pre-v3.1.0 helper on grok 1.0.x — update the skill |
| Grok's answer references your `~/.claude` rules / `AGENTS.md` / a convention you didn't send | The isolation was skipped (raw `grok` call). `~/.claude` / `~/.cursor` rules load from `$HOME` (compat scan); `~/.grok/AGENTS.md` loads from `$GROK_HOME` (grok's own scan). Always call through `grok_relay` / `grok_media` — they run under an empty `HOME` AND a clean temp `GROK_HOME`, closing both |
| Grok: `Couldn't set model 'grok-build': … "unknown model id"` | `grok-build` was retired from the CLI when grok-4.5 launched (July 2026) — use a current id listed by this account's `grok models`; `-m grok-4.7` is valid only if it appears there |
| zcode: `Model config is missing. Create ~/.zcode/cli/config.json …` | One-time setup — follow the ZCode recipes in [references/cli-reference.md](references/cli-reference.md) |
| `zcode login`: `OAuth response is not valid JSON` | Known open bug — skip login entirely; use the config-file or env-var recipe instead |
| OpenCode `-f` file attach errors (`Cannot read binary file`) | Without `--attach`, `run -f` sends every file as text. Pipe text prompts on stdin (`cat file \| opencode run …`); binary attachments need `opencode serve` + `run --attach` |
| `opencode --version` / `run` prints nothing, exit 137 | Old CLI binary killed by macOS (invalid signature); the desktop app does not update the CLI — reinstall it from the official release (see [references/cli-reference.md](references/cli-reference.md)) |
| zcode: `无法定位 CLI ZCode Built-in Provider Config` | ZCode app 3.14.5 packaging bug — add the symlink shim wrapper from [references/cli-reference.md](references/cli-reference.md) |
| A model "watched" a video but describes nothing / says no frames arrived | That lane cannot take video (Grok, GLM through opencode/zcode) — use Gemini via agy, or GLM via the Coding Plan API (frames only); see Scenario I |
| Kimi says no provider / not logged in | Run `kimi login` and complete the device-code flow. This is the native Kimi OAuth store; do not log out of or rewrite OpenCode/Z.AI auth |
| Kimi K3 is unavailable / returns a plan entitlement error | Keep the requested model visible and report the plan error. Let the user name another native alias such as `kimi-code/kimi-for-coding`; never silently route Kimi through GLM or OpenCode Go |
| Kimi `-p` changed files during a review | Print mode uses the `auto` permission policy and cannot combine with `--plan`. Pass the diff/file text in the prompt, or configure static Kimi deny rules before granting repo access |
| Kimi: `Invalid value for --output-format: Output format is only supported for print UI` | The archived Python `kimi-cli` (`kimi --version` prints `kimi, version 1.x`) is first on PATH. Install the Kimi Code CLI (`@moonshot-ai/kimi-code`) and make its `kimi` resolve first; do not rewrite the relay for the old CLI |
| `kimi-relay: refusing: [Errno 3] No such process` after every macOS run | A relay older than this fix treated macOS's answers for the exited-but-unreaped leader (ESRCH from `getpgid`, EPERM from `killpg`) as ownership loss. Update the skill; the fixed helper verifies the leader with `waitid(WNOWAIT)` instead |
| agy reads/writes files in `~/.gemini/antigravity-cli/scratch` instead of your repo | Antigravity's default working dir is its own scratch workspace — pass `--add-dir /path/to/repo` (it becomes the working directory) |
| agy: `flag needs an argument: -print` | `-p` needs its value: use `agy_answer 300 -p "$(cat /tmp/handoff.md)"` (bare `agy -p` on 1.5.x can edit files), or on agy 1.3.x+ omit `-p` and pipe the file on stdin with `--settings "$AGY_RO"` |
| agy exits 0 with empty output; stderr `jetski: no output produced — a tool required the "…" permission` | agy print mode auto-denies a tool that needs a prompt (1.3.x: shell, file write, URL read, MCP; 1.5.13: shell). Tell the model to answer in text without tools, or allow that tool in agy's settings.json; treat empty output as a failed relay |
| agy edited files during a review or Q&A run | agy 1.5.7+ starts headless runs in Auto mode, which edits workspace files without asking. Use `agy_answer`, or pass `--settings "$AGY_RO"` to `agy_run`. A second `--settings` replaces the first, so do not add your own after it |
| agy image prompt ("call your generate_image tool") exits 0 with no image | agy 1.3.x: the root agent makes a shell call instead, and print mode denies it. Use `agy_image` (Scenario H), which asks for the built-in image-generator subagent and copies the file out of agy's conversation folder |
| agy run ends empty with a denied "mcp" action you never asked for | agy loads `~/.gemini/GEMINI.md` and its MCP servers in print mode; a rule that says "call this MCP tool first" (e.g. a memory server) gets auto-denied and ends the run. Add "do not call MCP or memory tools" to the prompt |
| agy `-p` never returns when launched inside a parallel multi-CLI burst | Known agy 1.1.0 timing bug (solo/pairwise runs are reliable) — run the Gemini lane sequentially around the burst, and always cap it with a timeout. agy-only lanes for independent jobs are a separate observed case (Scenario C, "Batch jobs: parallel agy lanes"), not a retest of this bug |
| GLM cites a CI/workflow/env change not in the diff | Known GLM infra-hallucination — verify against the actual file before acting |
| A CLI is missing or unauthenticated | Report it and skip that model; do not substitute another silently |
| A Claude run used another setup (wrong account, rules or memory) | It was started as a bare `claude` and a shell function or alias reset `CLAUDE_CONFIG_DIR`. Use `claude_relay` / `fable_relay`, or `command claude` for a one-off, and check `config_dir=` on the accounting line |
| A non-Anthropic harness (OpenClaw / Hermes) triggered this skill | Apply the graded Claude gate: never reuse subscription auth in a foreign client, never do competing-model work; occasional handoffs into the genuine `claude -p` are tolerated today (keep volume low). When in doubt, use Codex / GLM / Grok / Gemini. See [references/anthropic-terms.md](references/anthropic-terms.md) |

See [references/cli-reference.md](references/cli-reference.md) for the full table.
