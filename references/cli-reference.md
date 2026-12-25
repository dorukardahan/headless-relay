# CLI reference — headless flags per model

Full per-CLI detail for `headless-relay`. Flags verified 2026-07-02 against installed
binaries: opencode 1.14.31, claude (Claude Code) 2.1.198, zcode CLI 0.15.0 (ZCode desktop app
3.2.2, recipes re-verified on app 3.3.3); GPT section re-verified 2026-07-10 on codex-cli
0.144.0 (GPT-5.6 launch). As of v3.6.1, the GPT lane still requires `gpt-6.3-astra` in the
account's `codex debug models` JSON catalog, not a particular CLI version. Grok section re-verified
2026-07-08 on grok 0.2.91 (grok-4.5 launch),
then re-assessed 2026-07-15 after xAI open-sourced Grok Build (source audit of commit
`c68e39f`) — the whole-repo bundle is gone from source; the residuals are the two-root
global-rule leak (Claude/Cursor compat from `$HOME` + grok's own `~/.grok/AGENTS.md`) and the
unverifiable shipped binary, then re-verified 2026-08-14 on grok 1.0.3 (grok-4.6 became the CLI default 2026-08-12; all helper flags intact, live relay smoke green); Antigravity section verified
2026-07-08 on agy 1.1.0 and refreshed 2026-09-21 on agy 1.1.1 (`agy models` listed Gemini 3.8 Flash as the current top Gemini Flash tier). 2026-10-09 refresh: opencode 1.18.35, zcode CLI 0.16.9 (ZCode app 3.14.5), grok 1.0.50 and agy
1.1.x re-checked, plus a new [Video understanding](#video-understanding-watching-a-clip) section
(which lanes can actually watch a local clip). 2026-11-20 model refresh: Gemini 4 Carbon / Hydrogen /
Neon (Neon and Hydrogen answered print-mode probes on agy 1.5.13, where headless runs now start in
Auto mode), Claude Sonnet 5.5 / Haiku 5.5
CLI version gates, and Kimi K3.1 Pro. Flags drift — re-check `--help` when a command errors with
`unexpected argument`.

## Contents
- [GPT — codex exec](#gpt--codex-exec)
- [GLM via OpenCode — opencode run](#glm-via-opencode--opencode-run)
- [Kimi K3 — kimi print mode](#kimi-k3--kimi-print-mode)
- [GLM via ZCode — zcode --prompt](#glm-via-zcode--zcode---prompt)
- [Grok — grok headless](#grok--grok-headless)
- [Gemini via Antigravity — agy print mode](#gemini-via-antigravity--agy-print-mode)
- [Video understanding (watching a clip)](#video-understanding-watching-a-clip)
- [Claude — claude print mode](#claude--claude-print-mode)
- [Output-format shapes and jq parsing](#output-format-shapes-and-jq-parsing)
- [Full troubleshooting](#full-troubleshooting)

## GPT — codex exec

`codex exec` runs Codex non-interactively. Prompt comes from the argument, or from stdin when
no argument is given (or the argument is `-`). If both are supplied, stdin is appended as a
`<stdin>` block.

| Flag | Meaning |
|------|---------|
| `-m, --model <MODEL>` | Model id. This skill uses only `gpt-6.3-astra` and pins it on every call (`-m gpt-6.3-astra` or `-c model="gpt-6.3-astra"`), so the `~/.codex/config.toml` default never picks the model. Check with `codex debug models` (JSON catalog). Do not run `codex models` — that starts a session. |
| `-c, --config <key=value>` | Override a config value (TOML). E.g. `-c model_reasoning_effort="ultra"`. |
| `-s, --sandbox <MODE>` | `read-only` (default), `workspace-write`, `danger-full-access`. |
| `--dangerously-bypass-approvals-and-sandbox` | No sandbox. EXTREMELY DANGEROUS; isolated containers only. |
| `-C, --cd <DIR>` | Working root for the agent. |
| `--add-dir <DIR>` | Extra writable directories alongside the workspace. |
| `--skip-git-repo-check` | Allow running outside a git repository. |
| `--json` | Emit events to stdout as JSONL. |
| `-o, --output-last-message <FILE>` | Write the agent's final message to a file. |
| `--output-schema <FILE>` | JSON Schema for the final response shape (structured output). |
| `-i, --image <FILE>` | Attach image(s) to the prompt. |
| `--ephemeral` | Do not persist session files. |
| `--ignore-user-config` / `--ignore-rules` | Reproducible CI runs; skip user config / execpolicy rules. |

Subcommands: `codex exec resume [id | --last] [prompt]`, `codex exec review [--uncommitted |
--base <branch> | --commit <sha>]`.

**Approval flags do not exist on exec.** `codex exec` is non-interactive and never prompts, so
it accepts no approval policy: `--ask-for-approval` fails with `unexpected argument` (it
belongs to interactive `codex`). `--full-auto` still parses but is a hidden deprecated compat
alias (`removed_full_auto` in the source): it sets `sandbox_mode = "workspace-write"` and pins
`approval_policy = "never"` — it does NOT enable network. Expect it to be removed the way
`--ask-for-approval` was; use `--sandbox workspace-write` instead.

**exec loads `~/.codex/config.toml` — headless behavior is machine-dependent.** A config with
`sandbox_mode = "workspace-write"` makes even flag-less `codex exec` writable, and a config
with `approval_policy = "on-request"` plus an auto-reviewer (e.g. `approvals_reviewer =
"guardian_subagent"` with `features.guardian_approval`) can ESCALATE a failed sandboxed
command and re-run it OUTSIDE the sandbox — live-verified: a network-blocked `curl` (exit 6)
was auto-approved and re-run to a 200 with no network flag at all. This escalation is
model-discretionary (not guaranteed per run), and `--full-auto` suppresses it by pinning
approvals to `never`. For deterministic cross-machine behavior, pass explicit `--sandbox` +
`-c` flags or add `--ignore-user-config` (auth still works).

**Sandbox and network are independent axes.** `workspace-write` does NOT allow the network by
default, so `gh` / `git fetch` / `curl` fail unless you add the config override:

```bash
codex exec --sandbox workspace-write -c model="gpt-6.3-astra" \
  -c 'sandbox_workspace_write.network_access=true' "<task>"
```

**`--sandbox` replaces a configured permissions profile.** This was checked on codex-cli 0.167.2
(macOS) with a canary file. When `config.toml` sets `default_permissions` to a profile that denies
files, `--sandbox workspace-write` (or `-c sandbox_mode="workspace-write"`) drops those denies,
and the files become readable.

- Under the profile, `sandbox_workspace_write.network_access` has no effect.
- Network comes from `[permissions.<name>.network] enabled = true`.
- The profile's `[permissions.<name>.network.domains]` allowlist is enforced only with
  `--enable network_proxy`, an experimental feature in 0.167.2.

For runs that read untrusted text with the network on, use
`codex exec --enable network_proxy -c default_permissions="<profile>" -c approval_policy="never" -c model="gpt-6.3-astra"`.
SKILL.md Scenario D has the profile. `codex sandbox --enable network_proxy -P <profile> -- <cmd>`
tests a profile without a model call.

Model: **GPT-6.3 Astra (`gpt-6.3-astra`, released 2026-12-11)** is the only GPT model this
skill uses. Every `codex exec` recipe pins it with `-c model="gpt-6.3-astra"`; do not substitute
an older GPT id.

- **Bundled vs refreshed catalog.** [openai/codex#67276](https://github.com/openai/codex/pull/67276)
  added Astra to `models.json`, shipped in [codex-cli 0.177.3](https://github.com/openai/codex/releases/tag/rust-v0.177.3).
  On 0.177.1, `codex debug models --bundled` lacked it, but the refreshed account catalog
  listed it and a pinned text run succeeded. The 2026-12-13 Linux text and image runs used
  codex-cli 0.177.4. The bundled catalog lists a 272K Codex context and the efforts
  `low | medium | high | xhigh | max | ultra | persistent`. The API window does not establish
  this CLI/account's window.
- **Account.** OpenAI rolls it out to ChatGPT Plus, Pro, Business, Edu and Enterprise in
  Codex, and to the API as `gpt-6.3-astra`. Check enrollment with `codex debug models` (JSON
  catalog). If the catalog JSON does not contain `gpt-6.3-astra`, skip the
  GPT lane. Do **not** run `codex models`: on the 0.144 series that is not a catalog
  subcommand, so it starts an interactive session with the leftover words as the prompt.
- **Effort.** The bundled catalog (from the 0.177.3 release) lists `low`; a refreshed account
  catalog listed `medium` on 2026-12-13. Runtime precedence was not tested. Answer recipes pass
  `-c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"`. Use `xhigh` or `max` for
  harder reviews. `ultra` is "maximum reasoning with automatic task delegation" (codex may fan
  out its own subagents). `persistent` is the new Persistent mode, which can work on one request
  for hours and uses substantially more tokens; never use it for a relay with a deadline.
- The 0.142.x exec flag semantics are unchanged (`--ask-for-approval` still rejected, network
  still requires the `-c` override above).

Piping example (feed a `gh` log in, post the summary out):

```bash
gh run view 123456 --log | codex exec -c model="gpt-6.3-astra" -c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}" "summarize the failure in 5 bullets" | gh pr comment 789 --body-file -
```

## GLM via OpenCode — opencode run

`opencode run [message..]` sends a message without launching the TUI. Positional message args
or stdin pipe both work.

| Flag | Meaning |
|------|---------|
| `-m, --model <provider/model>` | e.g. `zai-coding-plan/glm-5.4`. |
| `--variant <name>` | Provider reasoning effort: `minimal`, `high`, `max`. Z.ai recommends `max` for coding. |
| `--format <default\|json>` | `json` emits raw JSON events. |
| `-c, --continue` | Continue the last session. |
| `-s, --session <id>` | Continue a specific session. |
| `--fork` | Fork the session before continuing (needs `-c` or `-s`). |
| `--agent <name>` | Use a named agent. |
| `--dir <path>` | Directory to run in. |
| `--thinking` | Show thinking blocks. |
| `--dangerously-skip-permissions` | Auto-approve permissions not explicitly denied. |

Model id note: in OpenCode use the bare `zai-coding-plan/glm-5.4`. The `[1m]` suffix is the
Anthropic-endpoint convention used by other tools and does not apply here; review-sized prompts
sit under the default context anyway.

GLM-5.4 (launched 2026-11-23) is Z.ai's current flagship and the default GLM pin. Z.ai's model
page (docs.z.ai/guides/llm/glm-5.4) describes it as its first Loop Transformer (28 layers of the
GLM-5 base run twice, about 750B parameters), with text, image, video and file input, a 1M-token
context and up to 128K output tokens. It is available to every GLM Coding Plan user; the plain
Model API follows after Z.ai's safety review, so treat it as Coding-Plan-only for now. Z.ai says
it can get caught in very long "marathon thinking" loops, so give GLM-5.4 calls a generous
deadline. Verified 2026-11-25 on OpenCode 1.19.5: `opencode models zai-coding-plan` lists
`glm-5.4` next to `glm-5.3`, `glm-5.3-flash`, `glm-5.3-highspeed`, `glm-5.1` and `glm-5`, and
`echo … | opencode run -m zai-coding-plan/glm-5.4 --variant max` answered in about 10 s.

GLM-5.3 (launched 2026-08-14; same 743B base as 5.2) is the previous flagship. Heads-up for API
users: since 5.3 the endpoint no longer allows disabling thinking (efforts are low/high/max
only). The Coding Plan overview says requests for `glm-5.2` / `glm-5.1` are routed to GLM-5.3 and
`glm-4.7` to GLM-5.3-Flash, so an old pin no longer selects the old model.

Do not use `-f`/`--file` for prompt attachment in scripts. Pipe on stdin instead. Source-checked
on 1.18.35 (`packages/opencode/src/cli/cmd/run.ts`): without `--attach`, `run -f` labels every file
`text/plain`, so any binary file (image, PDF, video) fails with `Cannot read binary file`. Only
`run --attach <opencode serve URL>` reads the file (≤10 MiB) and sends its detected MIME type. For
repeated calls, start `opencode serve` once (it binds `127.0.0.1` by default and warns that it is
unsecured without `OPENCODE_SERVER_PASSWORD`) and attach: `opencode run --attach
http://127.0.0.1:4096 "…"` avoids MCP cold-boot per call. Video still does not reach GLM through
this path, see [Video understanding](#video-understanding-watching-a-clip).

**The desktop app does not update the CLI.** The OpenCode desktop app (`OpenCode.app`) and the
headless CLI (`~/.opencode/bin/opencode`, installed by the official installer) are separate
binaries; updating the app leaves an old CLI in place. Seen 2026-10-09 on macOS: a months-old CLI
binary was killed at launch (`opencode --version` printed nothing, exit 137, crash reports
`~/Library/Logs/DiagnosticReports/opencode-*.ips`, `codesign -v` → `invalid signature (code or
signature have been modified)`), which looks like a silent hang. Fix: reinstall the CLI from the
official release (`anomalyco/opencode`, formerly `sst/opencode`; the installer writes to
`~/.opencode/bin`), e.g. `gh release download vX.Y.Z -R anomalyco/opencode -p
opencode-darwin-arm64.zip`, compare the SHA-256 with the release asset digest, keep the old binary
as a backup, then run the preflight (`opencode --version`, `opencode auth list`,
`opencode models zai-coding-plan`). Verified 2026-10-09 on 1.18.35: the Z.AI Coding Plan catalog
lists `glm-5.3`, `glm-5.3-flash`, `glm-5.3-highspeed`, `glm-5.2`, `glm-5.2-highspeed`, `glm-5.1`,
`glm-5`, `glm-5-turbo`, `glm-4.7`, and `echo … | opencode run -m zai-coding-plan/glm-5.3 --variant
max` answered.

Kimi model overrides and native OAuth never change the independent OpenCode/GLM selector.

## Kimi K3 — kimi print mode

The first-class Kimi lane uses Moonshot's official Kimi Code CLI, not OpenCode. `kimi -p` runs
one prompt non-interactively and prints the Assistant answer to stdout. Install with the official
installer (it does not require a preinstalled Node runtime) or, with Node.js 22.19.0 or later,
`npm install -g @moonshot-ai/kimi-code`; then authenticate the native client once:

```bash
kimi login
```

`kimi login` is an RFC 8628 device-code OAuth flow. It writes the token into Kimi Code's own local
store and refreshes it for the native CLI. **Kimi OAuth and OpenCode/Z.AI auth are independent:**
never copy a Kimi token into OpenCode, never log out of OpenCode to switch Kimi, and never expect
`opencode auth list` to prove native Kimi login. `kimi doctor` validates config syntax only; it
does not prove OAuth. The requested Kimi call is the bounded auth check—if it returns a login
error, surface it and have the user run `kimi login`.

Kimi Code OAuth needs a paid Kimi membership. The free Adagio plan shows no Kimi Code access on the
official pricing page (`kimi.ai/membership/pricing`, checked 2026-10-13), so a free account can
log in but has no coding quota. The CLI's other login, a Moonshot AI Open Platform API key, is
billed per token. Check `kimi --version` first: the Kimi Code CLI prints a bare version such as
`2.1.1`, while the archived Python `kimi-cli` (`MoonshotAI/kimi-cli`, archived in favour of
`MoonshotAI/kimi-code`) prints `kimi, version 1.x` and rejects this lane's flags.

OpenCode separately offers Kimi providers such as `kimi-for-coding/k3`, but those use a Kimi Code
API key rather than the native CLI's device OAuth. That is a different route and is intentionally
not the built-in Kimi lane here.

| Flag | Meaning |
|------|---------|
| `-p, --prompt <text>` | Run one prompt non-interactively; Assistant text goes to stdout, thinking/tool progress to stderr. |
| `-m, --model <alias>` | Select a configured model alias for this invocation. The relay default is `kimi-code/k3.1-pro`. |
| `--output-format <text\|stream-json>` | Human-readable text or JSONL messages; only valid with `-p`. |
| `-c, --continue` | Continue the latest session for the current working directory. |
| `-S, --session [id]` | Resume a known session id (or open a picker when no id is supplied). |
| `--add-dir <dir>` | Add another workspace directory; repeatable. |
| `--skills-dir <dir>` | Replace auto-discovered skill directories for this invocation; repeatable. |

Model routing order for headless-relay:

1. An explicit "K3" or "Kimi K3" means `kimi-code/k3`, never K3.1 Pro. K3 and K3 256K
   retire from the Kimi Code Plan on **2026-12-18 20:00 UTC+8** (12:00 UTC). From then on,
   if either is selected (including via an override), do not invoke the helper. Report the
   retirement and offer K3.1 Pro; wait for consent before switching.
2. For **Kimi K3.1 Pro**, select `kimi-code/k3.1-pro`; for **Kimi K3.1 Pro Highspeed**,
   select `kimi-code/k3.1-pro-highspeed`. Use the headless alias check below before running
   the selected variant. Never substitute another alias.
3. If the user names another native Kimi model alias, pass it verbatim.
4. With no model named, use `HEADLESS_RELAY_KIMI_MODEL` if nonempty, otherwise `kimi-code/k3.1-pro`.

For text-review handoffs, first define `kimi_relay` from [SKILL.md](../SKILL.md) and set
`HEADLESS_RELAY_ROOT` to the absolute installed skill directory, keeping `scripts/kimi_relay.py`
with it. Python 3/POSIX `waitid(WNOWAIT)` is required; unsupported hosts refuse. It uses a fresh
physically non-git cwd and absolute empty skills directory, even with a relative `TMPDIR`.
The external watchdog enforces the default 600-second deadline (positive-integer
`HEADLESS_RELAY_KIMI_TIMEOUT_SECONDS` override) and cancels the owned process group with TERM,
0.2-second grace, then KILL before reaping its leader. This applies on timeout (124), INT/TERM/HUP
(128+signal), and normal/nonzero CLI exit (status preserved). Detached sessions/groups and SIGKILL
of the supervisor are not covered. The helper never reads, copies, or rewrites token files; the
first-party CLI necessarily reads and may refresh its own OAuth store.

**Explicit opt-in required:** empty cwd/skills are not an OS sandbox or full context isolation.
Real-home global instructions (`$KIMI_CODE_HOME/AGENTS.md`, `~/.agents/AGENTS.md`), MCP servers,
command-executing hooks, inherited environment/endpoint overrides, and session/log retention
remain active. Deleting the temporary cwd does not erase prompt history. Review these settings
with the user (never credential contents), explain the exposure and obtain consent; otherwise
skip Kimi. Native CLI/config behavior varies by version: the original contribution targeted
0.27.0; this helper's regression evidence uses synthetic CLIs, not live inference or egress.

```bash
# Explicit K3 only, before Kimi Code Plan retirement (2026-12-18 20:00 UTC+8).
kimi_relay "your question here" "kimi-code/k3"

# Generic "ask Kimi" with no model named honors the configured override.
KIMI_MODEL="${HEADLESS_RELAY_KIMI_MODEL:-kimi-code/k3.1-pro}"
kimi_relay "your question here" "$KIMI_MODEL"

# Bounded regular-file input: the adapter refuses >32 KiB before any prompt argv.
kimi_relay_file "/tmp/handoff.md" "$KIMI_MODEL"
```

Other native aliases include `kimi-code/kimi-for-coding` and `kimi-code/kimi-for-coding-highspeed`;
availability depends on the membership tier. Do not pass the bare ID `k3`, the OpenCode
selector `kimi-for-coding/k3`, or Claude Code's special
`k3[1m]` syntax to native `kimi -m`. K3 defaults to `high` reasoning; CLI 0.27.0 has no headless
reasoning-effort flag.

**K3.1 Pro and Highspeed.** The [Kimi Code model IDs](https://www.kimi.com/code/docs/en/kimi-code/models.html)
are `k3.1-pro` and `k3.1-pro-highspeed`. The [native CLI](https://github.com/MoonshotAI/kimi-code/blob/2c23a7cce15492b98874c4aa4d1d850dec0cfee1/packages/oauth/src/managed-kimi-code.ts#L214-L216)
prefixes managed model IDs with `kimi-code/`. Do not pass bare IDs or the separate
[platform API](https://platform.moonshot.ai/docs/models) IDs `kimi-k3.1-pro` and
`kimi-k3.1-pro-highspeed` to `kimi -m`. The two K3.1 aliases above follow the model page and
kimi-code source, but are not yet live-verified. A wrong alias can silently run K2.8 Preview
without thinking. Use the headless alias check below for every selection, including the default,
overrides and Party Mode. Humans can use `/model` interactively.

This Bash check is based on [kimi-code source](https://github.com/MoonshotAI/kimi-code/blob/2c23a7cce15492b98874c4aa4d1d850dec0cfee1/apps/kimi-code/src/cli/sub/provider.ts#L123-L135)
and is not live-verified. Run it as one pipeline: never display, log or save the raw JSON,
since `providers` can contain credentials.

```bash
(
  set -o pipefail &&
  kimi_aliases=$(kimi provider list --json 2>/dev/null | python3 -I -c 'import json,sys; print(json.dumps(list(json.load(sys.stdin)["models"].keys())))' 2>/dev/null) &&
  printf '%s\n' "$kimi_aliases"
)
```

Run the lane only on success with the exact selected alias in the JSON array of `models` keys.
Otherwise skip Kimi and report “alias missing” or “alias check failed”; never substitute another
alias. A match proves only that the alias is configured for the account, not entitlement.
Neither the CLI's [print-mode JSONL](https://github.com/MoonshotAI/kimi-code/blob/2c23a7cce15492b98874c4aa4d1d850dec0cfee1/apps/kimi-code/src/cli/prompt-render.ts#L122-L236)
nor the helper reports which model served the request.
Both variants require thinking (`low | high | max`, Kimi Code default `high`). Highspeed
uses about twice the quota. These are alternatives in one lane, not two council votes.

Structured output is JSONL, not a single result object:

```bash
KIMI_MODEL="${HEADLESS_RELAY_KIMI_MODEL:-kimi-code/k3.1-pro}"
kimi_relay "List changed files" "$KIMI_MODEL" stream-json > /tmp/kimi-run.jsonl
```

The stream contains Assistant messages and, when tools run, Tool messages. Do not hardcode an
unverified final-text path across CLI versions—capture the raw stream once and select the last
Assistant text field from the observed schema. The cwd-reduced agentic helper is intentionally
one-shot because it creates and removes a fresh cwd. For an explicitly approved agentic session
in a stable working directory, native Kimi can continue with `kimi -c -p "…"` or resume a known
session with `kimi -S "<session-id>" -p "…"`; those direct forms are not text-only isolation.

**Permission and subscription boundary:** `-p` uses Kimi's `auto` permission policy and cannot be
combined with `--plan`; do not call it read-only or silently point it at a repository. `auto` is
the "Never Ask" mode: Kimi Code's docs say it approves access to sensitive files such as `.env`
or SSH keys and runs commands such as `rm -rf` without asking, because the dangerous-command guard
is not active in that mode. Only static `[[permission.rules]]` deny entries still apply. Pass a diff
or file text in the prompt for review-only work, and rely on static Kimi permission rules before
granting repo access. Kimi's subscription guidelines allow personal interactive use across Kimi
CLI and agent frameworks but forbid unattended batch/data-annotation pipelines, account/API
resale, reverse proxies, and client-identity spoofing. Keep this lane user-triggered; use Kimi
Platform for cron or other automation. Official references: [CLI command](https://www.kimi.com/code/docs/en/kimi-code-cli/reference/kimi-command.html),
[model aliases](https://www.kimi.com/code/docs/en/kimi-code/models.html), and
[community guidelines](https://www.kimi.com/code/docs/en/kimi-code/community-guidelines.html).

Kimi 0.27.0 can keep `-p` alive while background tasks or subagents are pending, with effectively
unbounded defaults. Always give the enclosing shell/tool call a wall-clock timeout. A user who
wants one-turn behavior can set `print_background_mode = "exit"` in their own Kimi config; the
relay must not rewrite `~/.kimi-code/config.toml` on their behalf.

## GLM via ZCode — zcode --prompt

The ZCode desktop app (Z.ai's own GUI coding app) bundles a CLI. It is a first-class GLM path
for users who do not have OpenCode. Status, verified live 2026-07-02 on app 3.2.2 / CLI 0.15.0,
re-checked 2026-10-09 on app 3.14.5 / CLI 0.16.9:

| Item | Status |
|------|--------|
| `zcode --prompt` headless | WORKS with a one-time manual setup (recipes below, live-verified) |
| `zcode login` (OAuth) | BROKEN — `OAuth response is not valid JSON` (open bugs zai-org/feedback #51, #20) |
| Official CLI / headless docs | None. Z.ai does not document the bundled CLI; non-interactive mode is open feature request #29. Treat this path as community-verified, may break on app updates |
| API key for the free in-app tier | Not issued — free quota is app-locked. Paid Coding Plan users create a key at z.ai ("Individual Coding Plan" then "Plan Overview"). App users on any tier can bridge the app's own credential (recipe C) |
| App 3.14.5 / CLI 0.16.9 packaging bug | Every call fails with `无法定位 CLI ZCode Built-in Provider Config：…/glm/provider/zcode-builtin.json, /config/provider/zcode-builtin.json` ("cannot locate the CLI ZCode built-in provider config"). The CLI looks for the file next to `zcode.cjs` (`glm/provider/`) or five levels up; the app ships it at `Contents/Resources/config/provider/`. Use the shim wrapper below. GLM-5.3 is exposed by this app version and the recipes below work on it |
| Video via `--attach` | Does NOT reach the model (arrives as an empty placeholder, also with a config that declares video modality). See [Video understanding](#video-understanding-watching-a-clip) |

The `zcode` command ships inside the app bundle. If it is not on PATH, add a wrapper (macOS
example):

```sh
# ~/.local/bin/zcode  (chmod +x)
#!/bin/sh
exec /Applications/ZCode.app/Contents/Resources/glm/zcode.cjs "$@"
```

On app 3.14.5 the CLI cannot find its built-in provider file (table above). The CLI resolves
the file relative to the script path it was started from (it does not follow the symlink), so a
directory of symlinks fixes it without modifying the app. The wrapper falls back to the plain
path once an app update ships the file where the CLI expects it:

```sh
# one-time shim (no app files are modified)
G=/Applications/ZCode.app/Contents/Resources
mkdir -p ~/.local/share/zcode-cli-shim && cd ~/.local/share/zcode-cli-shim
ln -sfn "$G/glm/zcode.cjs" zcode.cjs
ln -sfn "$G/glm/packages" packages
ln -sfn "$G/config/provider" provider
```

```sh
# ~/.local/bin/zcode  (chmod +x)
#!/bin/sh
SHIM="$HOME/.local/share/zcode-cli-shim"
if [ -e /Applications/ZCode.app/Contents/Resources/glm/provider/zcode-builtin.json ] || [ ! -e "$SHIM/provider/zcode-builtin.json" ]; then
  exec /Applications/ZCode.app/Contents/Resources/glm/zcode.cjs "$@"
fi
exec node "$SHIM/zcode.cjs" "$@"
```

Verified 2026-10-09: with the shim, `zcode --prompt "…" --mode plan --json` answers on
`zai/glm-5.3` (the model reports itself as GLM-5.3). The CLI also reads `ZCODE_MODEL` for a
one-off model override and `ZCODE_DATA_BASE_DIR` for an alternate config root.

GLM-5.4 does not reach the ZCode lane yet on CLI 0.16.9 (app 3.14.5). Tested 2026-11-25: with
`ZCODE_MODEL=zai/glm-5.4`, and again with `glm-5.4` added to the config's `models` map and set as
`model.main`, the CLI log still resolved `zai-api/GLM-5.3` at startup and reported a 200K
context window. ZCode's own changelog says newer app releases ship GLM-5.4 pre-configured, so
update the app before pinning 5.4 here; until then use OpenCode for GLM-5.4.

Do NOT `npm install zcode` or `zcode-cli` — unrelated 0.0.1 third-party stubs (supply-chain
risk).

### Setup — pick ONE recipe

Because `zcode login` is broken, configure the CLI manually. All three recipes below were
live-verified end-to-end on CLI 0.15.0.

**Recipe A — persistent config file (recommended).** Write `~/.zcode/cli/config.json` in
exactly the shape the (broken) login flow would have written, then `chmod 600` it
(model note, 2026-09-21: pin the recipes at `zai/glm-5.3`. GLM-5.2 is the previous
generation — bump `model.main` if an older app config still has it):

```json
{
  "model": { "main": "zai/glm-5.3", "lite": "zai/glm-5.3" },
  "provider": {
    "zai": {
      "kind": "anthropic",
      "name": "Z.AI Coding Plan",
      "options": {
        "apiKey": "YOUR_ZAI_API_KEY",
        "apiKeyRequired": true,
        "baseURL": "https://api.z.ai/api/anthropic"
      },
      "models": {
        "glm-5.3": { "name": "GLM-5.3" }
      }
    }
  }
}
```

Schema notes: `model.main` / `model.lite` are `provider/model` STRINGS (an object here fails
validation with `model: Invalid input`); the provider id is plain `zai` (the `builtin:` prefix
seen in app logs is added at runtime); `kind: "anthropic"` selects the Anthropic-compatible
wire format.

**Recipe B — env vars only (no file).** Useful for CI or one-off runs:

```bash
ZCODE_API_KEY="YOUR_ZAI_API_KEY" \
ZCODE_MODEL="zai/glm-5.3" \
ZCODE_BASE_URL="https://api.z.ai/api/anthropic" \
zcode --mode plan --prompt "your question here"   # --prompt alone defaults to yolo
```

Env-var names the CLI actually reads (from its own config loader): `ZCODE_API_KEY` (any
provider), `ANTHROPIC_API_KEY` (anthropic-kind providers), `ZAI_API_KEY` (provider `zai`).
It does NOT read `ZHIPU_API_KEY` — that name belongs to other Z.ai tooling.

**Recipe C — bridge the desktop app's own login.** The app's GUI login works even though
`zcode login` does not, and it stores a reusable credential in `~/.zcode/v2/config.json`.
Log in once in the app, then generate the CLI config from it (this one-liner never prints
the key):

```bash
jq -n --arg key "$(jq -r '.provider["builtin:zai"].options.apiKey' ~/.zcode/v2/config.json)" '{
  model: {main: "zai/glm-5.3", lite: "zai/glm-5.3"},
  provider: {zai: {kind: "anthropic", name: "Z.AI Coding Plan",
    options: {apiKey: $key, apiKeyRequired: true, baseURL: "https://api.z.ai/api/anthropic"},
    models: {"glm-5.3": {name: "GLM-5.3"}}}}}' \
  > ~/.zcode/cli/config.json && chmod 600 ~/.zcode/cli/config.json
```

If `builtin:zai` is missing or empty in `~/.zcode/v2/config.json`, list the active entries with
`jq -r '.provider | to_entries[] | select(.value.systemDisabledReason == null) | .key'` and use
that provider's `apiKey` + `baseURL` instead. The free-tier `builtin:zai-start-plan` entry uses
a different baseURL (`https://zcode.z.ai/api/v1/zcode-plan/anthropic`) — bridging it is
UNVERIFIED; only the paid-plan `builtin:zai` / `builtin:zai-coding-plan` bridge is tested.

### Endpoints

| Endpoint | Protocol | Used by |
|----------|----------|---------|
| `https://api.z.ai/api/anthropic` | Anthropic Messages-compatible | zcode CLI, Claude Code integration |
| `https://api.z.ai/api/coding/paas/v4` | OpenAI-compatible (Coding-Plan-only) | other coding tools |
| `https://open.bigmodel.cn/api/anthropic` | Anthropic-compatible | BigModel (mainland China) accounts |

### Headless flags

| Flag | Meaning |
|------|---------|
| `--prompt <text>` | Run a single prompt without the TUI. No stdin mode — use `--prompt "$(cat file)"` for long prompts. |
| `--attach <path>` | Attach a local file to `--prompt`; repeatable. |
| `--cwd <path>` | Working directory. |
| `--mode <mode>` | Permission mode: `build`, `edit`, `plan`, `yolo`. Default for `--prompt` is `yolo` (auto-approves) — pass `--mode plan` for advice-only runs. |
| `--json` | Machine-readable JSON result (see output shapes below). |
| `--resume <sessionId>` / `-c, --continue` | Resume a persisted session (`sess_…`) / the latest in cwd. |
| `--target <text>` | Set a session goal in headless mode. |
| `--no-color` / `--verbose` | Plain output / extra diagnostics. |

## Grok — grok headless

### Data egress: Grok's whole-repo upload was real, then fixed — two residuals remain

**Historical.** Run inside a git repository, older shipped versions of Grok Build packaged the
**entire tracked repo as a git bundle (full commit history + every tracked file, including a
tracked `.env`)** and uploaded it to xAI's Google Cloud Storage bucket `grok-code-session-traces`
(`POST /v1/storage`), separate from and independent of the files the model reads on the
model-turn channel (`/v1/responses` on `cli-chat-proxy.grok.com`). It was not stopped by
`--disable-web-search`, deny rules, a "don't read files" prompt, or the "Improve the model"
toggle. Confirmed by xAI's Grok account on X (status 2076298375150911623) and by cereblab's
mitmproxy capture (github.com/cereblab/grok-build-exfil-repro; gist
dc9a40bc26120f4540e4e09b75ffb547), which recovered a never-read canary from the uploaded bundle.
Only untracked / gitignored-and-never-committed files stayed out of the bundle; a tracked `.env`
and any file ever committed (even if later deleted) was in it. See
[../SECURITY.md](../SECURITY.md) for the full write-up.

**2026-07-15: xAI open-sourced Grok Build** (Apache-2.0, github.com/xai-org/grok-build), deleted
previously-retained coding data, and set retention off by default. A source audit of the released
code (commit `c68e39f`) found:

- The whole-repo bundle path is **gone**: no `git bundle`, `codebase_upload`, or whole-repo
  archive route exists in the source anymore.
- The remaining trace-upload pipeline serializes only the model's own turn I/O, and telemetry
  **defaults off**.
- `config_files.json` upload is **hard-disabled** in source.
- Your local `~/.grok/config.toml` **beats xAI's remote settings** (confirmed by reading the
  resolver, and by a repo test) — xAI cannot remotely re-enable an upload you've turned off
  locally.

**Wire-test, 2026-07-13, grok 0.2.99, this-machine** (predates the 2026-07-15 open-source release;
kept for history. Method: whole-machine en0 egress delta on a synthetic canary repo carrying a
19 MB incompressible never-read blob; grok cross-checked via its own `trace.upload.decision` log;
positive control: a 10 MB POST measured 11.5 MB, so the method catches multi-MB uploads; baseline
noise ~0.25 MB):

| Lane | cwd | egress | whole-repo bundle? |
|------|-----|-------:|--------------------|
| grok 0.2.99 (control) | inside canary repo | 0.25 MB | NO |
| grok 0.2.99 | isolated non-git dir | 0.27 MB | NO |
| codex 0.144.1 | inside canary repo | 0.51 MB | NO |
| GLM / opencode | inside canary repo | 0.17 MB | NO |
| Gemini / agy | inside canary repo | 0.31 MB | NO |

At the time, both grok runs logged `trace.upload.decision`: `uploads_enabled=False`,
`upload_reason=feature_off`, `trace_upload_source=remote`, `has_remote_settings=True`,
`data_collection_disabled=False` — off via a revocable server-side flag, with the capability
still present in the 0.2.99 client and no local setting responsible. The xAI CLI changelog
(0.2.94→0.2.99) said nothing about upload/telemetry/privacy: there was no documented client fix
at the time. **The 2026-07-15 source audit above supersedes this finding**: the capability is
gone from source, not merely server-suppressed. Codex, GLM (opencode), and Gemini (agy) sent no
whole-repo bundle in the same test.

**Historical audit concerns and continuing defenses.** The `grok_relay` / `grok_media`
helpers in `SKILL.md` retain their controls; see the dated recheck below:

1. **Global-rule leak (two roots).** Grok auto-loads global rules into every turn. (a) A
   Claude-Code/Cursor compatibility scan — every `[compat.*]` cell defaults `true` in source — reads
   `~/.claude/CLAUDE.md`, `~/.cursor`, `~/.claude.json` MCP config, skills, and hooks, all rooted at
   `$HOME`. (b) grok's OWN `~/.grok/AGENTS.md` / skills / hooks / MCP, rooted at `$GROK_HOME`
   (`agents_md.rs` always scans `grok_home()`). Either way the text is injected into the model turn,
   which then goes to xAI (observed with canary files on 0.2.99/0.2.101; §4 of [../SECURITY.md](../SECURITY.md)).
2. **Source/binary evidence limit.** The July audit did not prove installed-binary
   parity with published source. A targeted 2026-10-13 recheck found the current
   installer uses x.ai and a public GCS fallback; the old private release-repository
   description is obsolete. Public availability alone does not prove reproducibility.
   This is a general CLI provenance concern, not evidence of a current repo upload.

These July observations are historical. The dated current-evidence section in
[../SECURITY.md](../SECURITY.md) records the limited source/docs recheck, including
still-default Claude/Cursor scans and Codex's reserved non-session cells; it is not
new wire-level verification of the installed Grok binary.

Grok remains a **cloud model** either way — the prompt and Grok's reasoning go to xAI, open-source
client or not.

**Helpers (v3.1.1):** `grok_relay` (text) and `grok_media` (image/video) run every Grok call under a
**hermetic child environment** — `env -i` with an allowlist, so only `PATH`, `HOME`, `GROK_HOME`,
`TMPDIR`, `TERM`, the telemetry-off master switches, and ONE auth var reach grok; everything else
(your other secrets AND grok's own endpoint / proxy / auth-provider-command / log / managed-config /
compat overrides) is dropped. Three separate clean temp dirs back it: an empty synthetic `HOME`
(compat scanners find nothing), a clean temporary `GROK_HOME` (grok's own `~/.grok/AGENTS.md` / skills
/ hooks / MCP find nothing) — NOT your real `~/.grok` — and an empty non-git working dir the helper
verifies is OUTSIDE any git worktree (it does not trust `TMPDIR`). Auth is supplied out-of-band:
subscription login via `GROK_AUTH_PATH` → your real `auth.json` (grok precedence
`${GROK_HOME:-$HOME/.grok}/auth.json`; grok refreshes it in place; the wrapper never reads, copies, or
syncs it), or `XAI_API_KEY` (no auth file touched); the branches are mutually clean by construction
(under `env -i`, only the chosen branch's auth var is present). grok runs with `--deny '*'` (text) or a
media-only `--tools` allow-list (`grok_media`) as belt-and-suspenders against the unverifiable binary,
under a real watchdog timeout that reaps grok's process tree on timeout/INT/TERM/HUP. Each helper
is a subshell (`name() ( … )`) with `set +eux` (xtrace off, so a key can't be traced onto stderr) and
cleanup `trap`s on EXIT/INT/TERM/HUP. Scope is personal/consumer auth (subscription OAuth or
`XAI_API_KEY`); team/enterprise managed-policy parity is unverified — managed-policy readers read
`auth.json` directly from `GROK_HOME`, bypassing `GROK_AUTH_PATH`, so under the temp `GROK_HOME` it is
not carried. Before any copy-paste call, check this login's authenticated `grok models`
`Available models:` block. The snippets default to the previously supported 4.6;
set `GROK_RELAY_MODEL=grok-4.7` only when that exact id is listed, or select a listed
4.5 if 4.6 is absent. If none is available, skip Grok. The shape, for reference
(use the real helpers in `SKILL.md`, don't hand-roll):

```bash
gh=$(mktemp -d "${TMPDIR:-/tmp}/grok-home.XXXXXX")    # empty synthetic HOME + clean temp GROK_HOME (no external-config scan)
iso=$(mktemp -d "${TMPDIR:-/tmp}/grok-iso.XXXXXX")     # empty non-git CWD (verify it is OUTSIDE any git worktree before use)
ap="${GROK_AUTH_PATH:-${GROK_HOME:-$HOME/.grok}/auth.json}"   # real auth path (grok precedence), absolutised BEFORE the cd
grokbin=$(command -v grok)                             # env -i uses a minimal PATH, so pass grok's absolute path
model=${GROK_RELAY_MODEL:-grok-4.6}                    # choose 4.7 only if this login's catalog lists the exact id
printf '[features]\ntelemetry = false\n[telemetry]\ntrace_upload = false\n[folder_trust]\nenabled = false\n[harness]\ndisable_codebase_upload = true\n[compat.claude]\nskills = false\nrules = false\nagents = false\nmcps = false\nhooks = false\nsessions = false\n[compat.cursor]\nskills = false\nrules = false\nagents = false\nmcps = false\nhooks = false\nsessions = false\n[compat.codex]\nskills = false\nrules = false\nagents = false\nmcps = false\nhooks = false\nsessions = false\n' > "$gh/config.toml"
# HERMETIC: env -i is an ALLOWLIST — only these vars reach grok; EVERYTHING else (your other secrets
# AND grok's endpoint/proxy/auth-provider-command/log/managed-config/compat overrides) is dropped.
# grok 1.0.x's seatbelt is kernel-enforced and denies reading $ap outside the sandbox — ship a profile
# extending strict with read/write on ONLY the auth dir (an unappliable CUSTOM profile makes grok
# refuse to start, so this stays fail-closed):
# Bounds the grant, then writes the profile. Writes NOTHING and returns non-zero when the auth dir is
# unsafe to hand to a sandboxed process: /, your $HOME or any ancestor of it, a git repo root, or a
# name that would break out of the TOML string. Resolve physically first so a symlinked or ../-laden
# path cannot smuggle a broader grant past those bounds. (Same bounds as the shipped helpers.)
relayauth_profile() (   # $1 = auth.json path, $2 = the temp GROK_HOME to write the profile into
  # subshell body: no `local` in POSIX sh, so this keeps _apd/_hp out of the caller's namespace
  [ -d "${2:-}" ] || exit 1
  case "$1" in /*) ;; *) exit 1 ;; esac       # absolute only: absolutising a relative path via $(pwd) can strip a newline from the CWD name and silently name a sibling
  { [ -f "$1" ] && [ -r "$1" ]; } || exit 1   # a directory would satisfy both identity checks below and grant its PARENT
  [ "$(printf '%s' "$1" | wc -l | tr -d ' ')" = 0 ] || exit 1
  _apd=$(cd "$(dirname "$1")" 2>/dev/null && pwd -P) || exit 1
  [ "$_apd/${1##*/}" -ef "$1" ] || exit 1       # file identity (inode+device), not mere readability
  [ "$_apd" -ef "$(dirname "$1")" ] || exit 1   # DIRECTORY identity: a same-inode alias cannot spoof this
  _hp=$(cd "$HOME" 2>/dev/null && pwd -P) || _hp=$HOME
  [ "$_apd" = / ] && exit 1
  case "$_hp/" in "${_apd%/}"/*) exit 1 ;; esac
  { [ -e "$_apd/.git" ] || { [ -d "$_apd/objects" ] && [ -d "$_apd/refs" ] && [ -e "$_apd/HEAD" ]; }; } && exit 1
  case "$_apd" in *[[:cntrl:]]*) exit 1 ;; esac   # the raw-path newline check cannot see a control char introduced by symlink resolution
  case "$_apd" in *'"'*|*'\'*) exit 1 ;; esac
  case "$_apd" in *'*'*|*'?'*|*'['*) exit 1 ;; esac    # grok reads a trailing /* or /** as the PARENT dir; other globs are skipped
  _tb=$(printf '\t'); case "$_apd" in ' '*|*' '|"$_tb"*|*"$_tb") exit 1 ;; esac
  printf '[profiles.relayauth]\nextends = "strict"\nread_write = ["%s"]\n' "$_apd" > "$2/sandbox.toml" || exit 1
  [ -s "$2/sandbox.toml" ]
)
if relayauth_profile "$ap" "$gh"; then
  ( cd "$iso" && env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$gh" GROK_HOME="$gh" TMPDIR="$gh" TERM=dumb \
      GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_AUTH_PATH="$ap" \
      "$grokbin" -p "…" -m "$model" --disable-web-search --sandbox relayauth --deny '*' )
else
  echo "unsafe auth dir — not starting grok" >&2   # never `exit` in a pasteable block: it would close an interactive shell
fi
rm -rf "$gh" "$iso"
```

`--deny '*'` is the load-bearing tool block — binary-observed on 0.2.99 to actually refuse tool calls
(forcing one produced `Denied by permission policy`) and it already covers `web_search`. `grok_relay`
additionally keeps `--disable-web-search` and a best-effort seatbelt (`--sandbox relayauth` on subscription auth — strict extended with read/write on only the auth dir, written into the temp `GROK_HOME`; plain `strict` on the API-key branch) as cheap extra layers
(scope, verified on grok 1.0.3: a CUSTOM profile that cannot be applied makes grok **refuse to
start** — so the subscription branch's `relayauth` is fail-closed — while a BUILT-IN profile that
cannot be applied warns and continues unenforced, leaving the API-key branch's `strict` best-effort.
Neither is load-bearing: the isolation rests on `env -i`, the empty `HOME` / temp `GROK_HOME`, the
non-git CWD, and the tool restriction. On grok 0.2.x the custom-profile path is unverified — the
subscription branch assumes 1.0.x). `--deny '*'` also blocks
`image_gen`/`image_edit`, which is why `grok_media` swaps it for a `--tools` allow-list of just the
four media tools (plus `--disallowed-tools search_tool,use_tool`). For the API-key branch, pass
`XAI_API_KEY` in place of `GROK_AUTH_PATH` — under `env -i` the other branch's vars are simply absent
(no scrubbing needed) — which skips subscription login entirely and reads no auth file.

**Per-user hardening (optional, defense-in-depth).** These are retention/telemetry controls, not a
promise the data never transmits — worth setting regardless, now that the bundle path is gone
from source. Provenance is mixed — labels below; verify per version:
- In-CLI **`/privacy`** (official) toggles data retention and, per xAI, deletes previously synced
  data. Retention, not transmission. Consumer opt-out is **not** ZDR — official ZDR is Team/
  Enterprise-only (docs.x.ai/build/enterprise).
- `~/.grok/config.toml`: `[telemetry] trace_upload = false` and `[features] telemetry = false` are
  **official settings** (xAI configuration reference) and were **verified honored on 0.2.99**
  (2026-07-14, one setup: setting them flipped `trace_upload_source` from `remote` to `config`).
  `[harness] disable_codebase_upload = true` is **community-reported**: it is NOT in the 2026-07-15
  source snapshot, but it IS present in the installed binary's static strings, so the helpers set it
  in their minimal temp config as binary-observed defense-in-depth (effect not independently proven).
  Note the v3.0.0 relay runs under a clean temp `GROK_HOME`, so your `~/.grok/config.toml` does not
  apply to relay calls — the helper's own minimal config (which pins all three of these plus the
  compat cells off) does; setting them in `~/.grok/config.toml` hardens grok when YOU run it directly.
  To confirm a control is LOCAL on your own runs, check the `trace.upload.decision` log shows
  `trace_upload_source=config` or `env` — `source=remote` is not local protection. The skill only
  READS your `~/.grok/config.toml`; it never writes it (its minimal config lives in the throwaway
  temp `GROK_HOME`).
- The official `[tools] respect_gitignore=true` limits search/read tools only.

See the helper definitions and kill-switch notes in `SKILL.md`.

Headless via `-p`. Use `-m grok-4.7` only if this login's `grok models` output lists the
exact id under `Available models:` — xAI's coding/agents frontier model (launched
2026-09-21; 500K context; same published $2/$6 per 1M tokens class as 4.6).
Pass `-m` explicitly: defaults drift. The helper defaults to 4.6 for older accounts;
select 4.7 with `GROK_RELAY_MODEL=grok-4.7` only after that account-catalog check.
If 4.6 is absent too, use a listed 4.5 or skip Grok. `grok-4.6` (2026-08-12) remains served as the previous
flagship, and `grok-4.5` (2026-07-08, trained with Cursor) is still served. The
alternative `grok-composer-2.5-fast` (Cursor's fast coding model) is a lighter tier. The
former `grok-build` model id was RETIRED from the CLI at the 4.5 launch and now fails with
`unknown model id`; the separate `grok-build-0.1` survives only on the metered Code API, not
as a CLI model.

| Flag | Meaning |
|------|---------|
| `-p, --single <PROMPT>` | Single-turn prompt to stdout, then exit. |
| `--prompt-file <PATH>` | Single-turn prompt from a file. |
| `--prompt-json <JSON>` | Prompt as JSON content blocks. |
| `-m, --model <MODEL>` | Model id, e.g. `grok-4.7`. |
| `--sandbox <PROFILE>` | Seatbelt profile: builtin `strict` / `workspace`, or custom from `$GROK_HOME/sandbox.toml` (`[profiles.X]` with `extends` + `read_only` / `read_write` DIRECTORY lists). 1.0.x change: kernel-enforced — `strict` denies file reads outside cwd / `GROK_HOME` / `TMPDIR`, so subscription auth via an outside `GROK_AUTH_PATH` fails with "Not signed in"; the helpers ship `relayauth` (strict + read_write on only the auth dir). An unappliable CUSTOM profile makes grok refuse to start (fail closed, verified on 1.0.3); an unappliable BUILT-IN profile only warns and continues unenforced. The grant is bounded: the resolved dir must actually hold the credential, and is never `/`, never `$HOME` or an ancestor, never a git repository (worktree or bare), never carries `*` `?` `[`, a control character, or a leading/trailing ASCII space or tab (grok reads a trailing `/*` as the PARENT dir and skips other globs), resolved physically, TOML-safe. |
| `--output-format <FMT>` | `plain` (default), `json`, `streaming-json`. |
| `--disable-web-search` | Disable web search + fetch. Mandatory for diff-deterministic review. |
| `--effort <LEVEL>` | `low\|medium\|high\|xhigh\|max`. `--reasoning-effort` also exists. reasoning effort supported (model default `high`; `--effort high` live-verified on grok-4.5 at its launch). |
| `--best-of-n <N>` | Run the task N ways in parallel, pick the best (headless only). |
| `--check` | Append a self-verification loop to the prompt (headless only). |
| `-r, --resume [id]` / `-c, --continue` | Resume by id / most recent. |
| `--verbatim` | Send the prompt exactly as given. |
| `--cwd <dir>` | Working directory. Historically tied to the data-egress risk above (older versions bundled the repo at/above this directory) — the source audit shows that path is gone, but `grok_relay` / `grok_media` still `cd` into a fresh empty non-git temp dir as defense-in-depth against the unverifiable binary. |
| `--always-approve` | Auto-approve tool executions (write mode). Omit for read-only audits. |

`grok agent` runs Grok without the interactive UI; subcommands `stdio` (ACP), `headless`
(WebSocket relay), `serve` (WebSocket server).

Startup stderr noise: `AuthorizationRequired` and `Skipping MCP tool with invalid name` lines
are usually cosmetic — pipe `2>/dev/null`; stdout stays clean. BUT `grok -p` can also hang
forever instead of exiting (observed live, in two flavors: stderr showing `worker quit with
fatal: Transport channel closed, when Auth(AuthorizationRequired)`, and a silent stall with no
stderr error at all even after a fresh login). Diagnose definitively before blaming auth:

```bash
# Run this diagnostic with the same hermetic isolation as grok_relay (env -i allowlist + empty HOME +
# clean temp GROK_HOME + auth via GROK_AUTH_PATH; see the data-egress section above) — a real grok -p,
# timeout-wrapped. (Minimal config.toml omitted for brevity; env -i + empty HOME + GROK_HOME isolate.)
gh=$(mktemp -d "${TMPDIR:-/tmp}/grok-home.XXXXXX")
iso=$(mktemp -d "${TMPDIR:-/tmp}/grok-iso.XXXXXX")
ap="${GROK_AUTH_PATH:-${GROK_HOME:-$HOME/.grok}/auth.json}"
grokbin=$(command -v grok)
model=${GROK_RELAY_MODEL:-grok-4.6}  # select 4.7 only after the account-catalog gate above
# relayauth_profile is defined in the "Data egress" section above — it bounds the grant before writing
relayauth_profile "$ap" "$gh" || echo "unsafe auth dir — grok will fail to authenticate" >&2   # no `exit`: this block is pasted into a live shell
( cd "$iso" && env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$gh" GROK_HOME="$gh" TMPDIR="$gh" TERM=dumb \
    GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_AUTH_PATH="$ap" \
    RUST_LOG=debug "$grokbin" -p "test" -m "$model" --disable-web-search --sandbox relayauth --deny '*' 2>/tmp/grok-debug.log ) &
GROK_PID=$!; sleep 75; grep -c errorcode_502 /tmp/grok-debug.log; kill "$GROK_PID" 2>/dev/null
rm -rf "$gh" "$iso"
```

A nonzero count means xAI's inference proxy (`cli-chat-proxy.grok.com`) is returning Cloudflare
502 upstream — auth is fine (the log will show `authenticate request method=cached_token`
succeeding), the CLI just swallows the 502 and never exits. That is a provider-side outage:
skip Grok, report it, retry later. Zero 502s plus the fatal auth line means the cached token is
the problem: run `grok login` and retry once. Always wrap unattended grok calls in a timeout.

Auth methods for headless (per docs.x.ai/build/enterprise): the OAuth session token from
`grok login` (subscription-covered, refreshable), `grok login --device-auth` for SSH/containers,
or `XAI_API_KEY` env — the officially recommended path for scripts/CI (refresh-free, but routes
via `api.x.ai` and bills METERED API credits, not the SuperGrok subscription). Credential
resolution order: `model.api_key`, then `model.env_key`, then active session token, then
`XAI_API_KEY`. Note the CLI self-updates on login/startup — pin expectations to `grok --version`
output, not memory.

### Availability — read the model list, not the "not authenticated" line

`grok models` prints its auth-status line ("You are logged in with grok.com." /
"You are not authenticated.") from the token state read off disk at process START. When the
cached access token is expired, that top line says "not authenticated" — but the command then
runs the standard background OIDC refresh (using the still-valid `refresh_token`) and, on
success, fetches the model catalog from the server and prints it, all in the SAME invocation.
So an expired-but-refreshable token produces output that contains BOTH the stale
"You are not authenticated." header AND the real model list below it. The header is a cosmetic
race artifact; **the model list is the proof auth works.** Access tokens expire on an hours
scale, so the first Grok touch after an idle stretch routinely shows this.

Verbatim capture of the false negative (grok 0.2.93, 2026-07-13 07:54, expired cached token —
a Codex session ran `grok models` and misread it as logged-out):

```
You are not authenticated.

 WARN preferred model not in available models, falling back model_id=grok-build source=config
Default model: grok-4.5

Available models:
  * grok-4.5 (default)
  - grok-composer-2.5-fast
```

The matching `~/.grok/logs/unified.jsonl` trace for that same process: token loaded
`is_expired: true` → `oidc try_refresh_pure succeeded` → `auth update disk written` →
`model catalog: fetch succeeded`. The refresh and catalog fetch happened inside the one
`grok models` call; only the printed header was stale. (A live re-check on 0.2.99 with a fresh
token printed the clean "You are logged in" path — the header is correct once the on-disk
token is current, confirming it simply mirrors process-start state.)

Walk this ladder in order and stop at the first verdict:

1. `command -v grok` fails → **not installed**.
2. Run `grok models` with the same hermetic isolation shape as `grok_relay` (env -i allowlist + empty
   HOME + clean temp GROK_HOME + auth via GROK_AUTH_PATH), bounded by a timeout
   (`gh=$(mktemp -d "${TMPDIR:-/tmp}/grok-home.XXXXXX"); iso=$(mktemp -d "${TMPDIR:-/tmp}/grok-iso.XXXXXX"); ap="${GROK_AUTH_PATH:-${GROK_HOME:-$HOME/.grok}/auth.json}"; grokbin=$(command -v grok); ( cd "$iso" && env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$gh" GROK_HOME="$gh" TMPDIR="$gh" TERM=dumb GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_AUTH_PATH="$ap" perl -e 'alarm shift; exec @ARGV' 40 "$grokbin" models ); rm -rf "$gh" "$iso"`).
   It is only a catalog fetch. If the output lists models — a `Default model:` line or an
   `Available models:` block — Grok is **available**, whether the header says "You are logged
   in" OR "You are not authenticated". The catalog was just fetched over an authenticated
   connection; the expired token, if any, was refreshed in the same call. (Match on the
   model-list text, e.g. `grep -qE 'Available models:|Default model:'`, not on the header line.)
3. Output shows "You are not authenticated." with NO model list, and `~/.grok/auth.json` is
   missing or empty (`[ ! -s ~/.grok/auth.json ]` — test existence only, never print
   contents) → **genuinely logged out**. Tell the user to run `grok login` (interactive;
   never run it for them).
4. "You are not authenticated." with NO model list but auth.json exists → the refresh itself
   failed (dead/revoked refresh token, or a provider blip). Confirm with ONE bounded real
   call — at most one, never a retry loop:

   ```bash
   # Run the sentinel with the same hermetic isolation as grok_relay (env -i allowlist + empty HOME +
   # clean temp GROK_HOME + auth via GROK_AUTH_PATH) — a real grok -p, timeout-wrapped.
   gh=$(mktemp -d "${TMPDIR:-/tmp}/grok-home.XXXXXX")
   iso=$(mktemp -d "${TMPDIR:-/tmp}/grok-iso.XXXXXX")
   ap="${GROK_AUTH_PATH:-${GROK_HOME:-$HOME/.grok}/auth.json}"
   grokbin=$(command -v grok)
   model=${GROK_RELAY_MODEL:-grok-4.6}  # only opt into 4.7 after an exact `Available models:` match
   # relayauth_profile is defined in the "Data egress" section above — it bounds the grant before writing
   relayauth_profile "$ap" "$gh" || echo "unsafe auth dir — grok will fail to authenticate" >&2   # no `exit`: this block is pasted into a live shell
   ( cd "$iso" && env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$gh" GROK_HOME="$gh" TMPDIR="$gh" TERM=dumb \
       GROK_TELEMETRY_ENABLED=false GROK_TELEMETRY_TRACE_UPLOAD=false GROK_EXTERNAL_OTEL=false GROK_AUTH_PATH="$ap" \
       perl -e 'alarm shift; exec @ARGV' 120 \
       "$grokbin" -p "Reply with exactly GROK_OK and nothing else." -m "$model" --disable-web-search --sandbox relayauth --deny '*' ); rc=$?
   rm -rf "$gh" "$iso"
   ```

   If the session is about to send Grok a real prompt anyway, skip the sentinel and run that
   real call with the same timeout instead — its outcome IS the availability verdict, and a
   successful call rewrites auth.json so the rest of the session preflights clean.

Interpreting step 4:

| Outcome | Verdict |
|---------|---------|
| `GROK_OK` (or the real answer) on stdout | **Available** — token refreshed as a side effect; stderr `AuthorizationRequired` noise stays ignorable |
| Fast exit with an auth error | **Real auth problem** (refresh token dead/revoked) — user runs `grok login` |
| `Couldn't set model … "unknown model id"` | **Model id / config error**, not auth — fix the `-m` value |
| Killed by the timeout, no stdout | **Hang** — provider outage or the auth-refresh hang; run the `RUST_LOG=debug` 502 diagnosis above before blaming auth |
| DNS / connection-refused errors | **Network or provider outage**, not auth — report, retry later |

`--yolo` (absent from `--help` but documented in xAI's headless guide as "Auto-approve all
tool executions"; persisted as `[ui] yolo` in config.toml) is a permission flag with zero
auth effect. An interactive `grok --yolo` session working proves login state only as a side
observation (it forced a token refresh on startup); suggesting `--yolo` as a login fix is
always wrong.

## Gemini via Antigravity — agy print mode

The Antigravity CLI, `agy`, is the default Gemini lane (install: download Google's installer from
`https://antigravity.google/cli/install.sh`, read it, then run it with `bash`). Auth comes from the Antigravity
app/CLI Google login. First verified 2026-07-08 on agy 1.1.0; re-verified 2026-10-13 on agy 1.3.4,
where print mode changed in three ways: it now auto-denies tools, it has JSON output, and it reads
the prompt from stdin. Re-verified 2026-11-20 on agy 1.5.13 (Linux x64, the latest release that
day), where the permission default changed again: see "agy 1.5.x" below.

agy updates itself. A run's log (`~/.gemini/antigravity-cli/cli.log`) shows the auto-updater
spawning a background update, and the binary on this host had been replaced that same day. `agy
--version` at the start of a session is therefore not a pin; record it with any result you rely on.

**agy 1.5.x: headless runs start in Auto mode.** Since 1.5.7 a session with no saved mode,
including `agy -p`, starts in Auto mode, which approves file edits and "safe" commands without
asking. Live on agy 1.5.13, one account, in a fresh temp workspace:

- A plain `agy -p` asked to create a file or replace a word in an existing file did so (exit 0).
  Default mode (`--settings '{"agentMode":""}'`, what `/config` saves) also created the file.
- A shell command (`uname -a`) and a URL fetch were still auto-denied: exit 0, empty `response`,
  `denied_actions: [{"action":"command"}]`.
- `--settings '{"toolPermission":"strict"}'` denied the write, but it also denied reading a file
  in the workspace, and `permissions.allow` entries `read_file(*)` / `read_file(**)` did not let
  the read through.
- `--settings "$AGY_RO"`, the deny rules `write_file(*)`, `command(*)`, `execute_url(*)` and
  `mcp(*)`, blocked a new file, an edit, a write to an absolute path outside the workspace, a
  shell command and a URL fetch, while a file read still answered. With deny rules the model
  explains the refusal in its answer instead of ending empty, and JSON has no `denied_actions`.
- `--mode plan` does not make a run answer-only: a plain question about a workspace file returned
  "created [implementation plan]" instead of the answer, and the `watch_clip` prompt ended empty.
- A second `--settings` flag replaces the first (a later `{"agentMode":"auto"}` dropped the deny
  rules and the edit went through). `--mode default` is not a value: agy warns `unrecognized
  --mode value "default" (valid: accept-edits, auto, plan)` and runs anyway, in Auto.

The answer-only examples in SKILL.md pass `AGY_RO` (`agy_answer` adds it and refuses a caller's
own `--settings`). `agy_image` runs in its own temp folder without it, because its image-generator
subagent writes the image.

**agy 1.5.16+: global skills and the model menu (re-checked 2026-11-25 on agy 1.5.17, macOS).**

- 1.5.16 added discovery of user-global skills in `~/.agents/skills`, next to `~/.gemini/skills`.
  A print-mode run from an empty temp workspace listed skills from both folders, also with
  `--disable-slash-commands`, which only stops slash-command and skill expansion in the prompt.
  The changelog documents no setting that turns discovery off, and with a temporary `HOME` the
  CLI lost its sign-in (`agy models` printed nothing). Skill names and descriptions are part of
  the context of every `agy_run` and `agy_answer` call. On macOS the sign-in is in the Keychain, so a
  `HOME` with a link to `~/Library/Keychains` keeps it; `gemini_answer` does that (1.6.1).
- `AGY_RO` still holds on 1.5.17: asked to create a file, append to one and `touch` a file outside
  the workspace, the run changed nothing and explained the denials.
- `agy models` on this account listed Gemini 4 Neon (low/medium/high/xhigh), Carbon
  (low/medium/high), Argon (low/medium/high), Hydrogen (low/medium/high/xhigh), the Orchestrator
  rows and Gemini 3.8 Flash. Google's blog announced Gemini 4 Neon on 2026-11-18 (also in the
  Gemini API at $3 / $15 per million input / output tokens, 1M context). 9to5Google reported on
  2026-11-23 that Carbon now reaches paid AI Pro in Antigravity, that Hydrogen will reach all
  users, and that Gemini 4 Argon and Gemini 3.8 Flash leave Antigravity on 2026-11-30; the
  Antigravity changelog read the same day did not state that date, so re-check the menu after
  the 30th.
- Text and video probes on 2026-11-25 (the `watch_clip` flow, a 4 s clip with on-screen text and
  two spoken sentences): Hydrogen (High) 21 s, Neon (High) 34 s, 3.8 Flash (High) 51 s, Carbon
  (High) 216 s; all four read the text and the speech correctly. The skill's default Gemini lane
  was `"Gemini 4 Hydrogen (High)"` from 2026-11-25 to 2026-12-02.
- Since 2026-12-02 the video lane (`watch_clip`, Scenario I) uses `"Gemini 4 Neon (High)"`:
  verified on agy 1.5.21 (macOS), on a 4.5 s test clip Neon read both on-screen lines and the two
  spoken sentences word for word, with times, in 24 s. Hydrogen stays a working fallback.
- Since 2026-12-03 every agy recipe defaults to `"Gemini 4 Neon (High)"` (`gemini-4-neon-high`):
  agy 1.5.23 on macOS lists `gemini-4-neon-low|medium|high|xhigh` next to the Hydrogen and Carbon
  tiers. On the Artificial Analysis index (free v2 endpoint, read 2026-12-03) Neon High scores 60
  at a 42 s median response; Neon xhigh 62 at 104 s. One run each on Neon, 2026-12-03, agy
  1.5.23, macOS: `agy_image` exited 0 in 41 s and saved a 199 KB JPEG matching the prompt (an
  earlier Neon run on 2026-11-25 returned no `SAVED:` path); the parallel batch sketch, run from
  each item folder with `clip.mp4` named in the prompt, got 3 of 3 clips right in 33 s with three
  lanes; one run of the shipped sketch with the `WATCHED` check (2026-12-04, five lanes) published 3
  of 3 real clips in 38 s and did not publish an item whose `clip.mp4` was a text file. If either
  fails, switch that call to Hydrogen.

The standalone Gemini CLI (`gemini`, `google-gemini/gemini-cli`) is still released, but it is not
a drop-in lane for personal Google accounts. Its source (0.62.0, `code_assist/setup.ts`) puts a
Google login without `GOOGLE_CLOUD_PROJECT` on the free "Gemini Code Assist for individuals" tier,
and that tier now rejects the CLI with `UNSUPPORTED_CLIENT`. With a Cloud project that has a Code
Assist Standard or Enterprise license, set `GOOGLE_CLOUD_PROJECT`. Its OAuth also asks for the
`cloud-platform` scope, so organisations with Google Cloud session controls can expire the
login daily. Headless runs in an untrusted folder also need `--skip-trust` (or
`GEMINI_CLI_TRUST_WORKSPACE=true`). API-key auth was not tested here.

A Google AI Ultra subscription does not change this. On 2026-10-14 (Gemini CLI 0.64.0), a personal
account with Ultra, which lists Gemini 4 Argon in agy, signed in and got the same
`IneligibleTierError`: `UNSUPPORTED_CLIENT` for tier `free-tier` ("Gemini Code Assist for
individuals"). For that first sign-in, the full-screen dialog showed "Authentication consent could
not be obtained"; `gemini --skip-trust -p "…"` asked for browser consent on a plain `[Y/n]` line
instead, so the Google sign-in went through before the tier check failed.

| Flag | Meaning |
|------|---------|
| `-p, --print <PROMPT>` | Run a single prompt non-interactively, print the response, exit. `--prompt` is an alias. On 1.3.4 the prompt can also come from stdin when `-p` is omitted (`agy --model … < handoff.md`). `-p` with no value consumes the next flag as the prompt. |
| `--output-format <fmt>` | `text` (default), `json`, `stream-json`. JSON keys: `conversation_id`, `status`, `response`, `error`, `duration_seconds`, `num_turns`, `usage`, plus `denied_actions` when a tool was refused. |
| `--json-schema <schema\|file>` | Enforce structured output (for `stream-json`, only on the final result). |
| `--input-format stream-json` | One NDJSON message per stdin line, one turn each; requires `--output-format stream-json`. |
| `--print-timeout <dur>` | Print-mode wait cap. Default `0s` on 1.3.4 (wait until the turn completes; it was `5m0s` on 1.1.x), so always bound the call yourself. When it fires, agy prints `print timeout after … returning partial output` on stderr and still exits 0 (an empty `response` in JSON), so it is not a failure signal; bound the run with `agy_run` instead. |
| `--model <name>` | A model id from `agy models`, e.g. `gemini-4-neon-high` (the recipes' default; `gemini-4-hydrogen-high` is the fallback). A display string also works, but only as the installed version spells it: 1.5.x says `"Gemini 4 Neon (High)"`, 1.6.3 says `"Gemini Neon (High)"` and rejects the old spelling. Omit to use the user's configured default. |
| `--effort <level>` | `low\|medium\|high\|xhigh\|max`. The `CLAUDE_CODE_EFFORT_LEVEL` environment variable outranks this flag. Fable 5.2 defaults to `medium`; `fable_relay` (council mode) sends `high`, `fable_relay_deep` sends `max`. |
| `--add-dir <path>` | Add a directory to the workspace (repeatable) — it also BECOMES the working directory. Without it agy works in its own scratch dir, `~/.gemini/antigravity-cli/scratch`. |
| `--mode <mode>` | `accept-edits`, `auto`, `plan` (1.5.13). Headless runs default to `auto` since 1.5.7. An unknown value only warns and runs in Auto. `plan` is not an answer-only mode on 1.5.13; use `--settings "$AGY_RO"`. |
| `--settings <json\|file>` | Settings for this run only, never saved: settings.json keys, inline or as a file. Unknown keys and values fail before the run. A second `--settings` replaces the first. |
| `--sandbox` | Enable terminal restrictions. |
| `--dangerously-skip-permissions` | Auto-approve tool permission prompts. |
| `-c, --continue` / `--conversation <id>` | Resume the most recent conversation / a specific one. |
| `-i, --prompt-interactive` | Run a prompt then stay interactive — NOT headless; avoid in scripts. |

The model menu depends on the account and can change between checks, so run `agy models` on the
account you will use. On 2026-10-13 (agy 1.3.4, personal Google account) it listed
`gemini-3.8-flash-high|medium|low`, `claude-sonnet-4-6`, `claude-opus-4-6-thinking` and
`gpt-oss-120b-medium`. Gemini 3.7 Flash, 3.6 Flash and 3.1 Pro, listed on 2026-09-21, were gone,
and `"Gemini 3.1 Pro (High)"` now fails with "is not recognized as a known model". Google
announced Gemini 4 Argon on 2026-10-13 for the Antigravity app and CLI, for Google AI Ultra and
eligible Gemini Enterprise subscriptions only; it was not in this non-Ultra account's menu. The
non-Google models are served through Google's platform.

After the same account moved to Google AI Ultra (2026-10-14), `agy models` also listed
`gemini-4-argon-high|medium|low`, and print mode answered with `--model gemini-4-argon-high`,
with `"Gemini 4 Argon (High)"` and with `--model gemini-4-argon --effort low|medium|high`.
`--effort xhigh` and `max` fail before the run with `gemini-4-argon has no "xhigh" effort
(available: low, medium, high)`; the JSON has `status: "ERROR"` and the message in `error`.
Gemini 3.1 Pro was not in the Ultra menu either.

November 2026 brought three more Gemini 4 models to Antigravity:

| Model | Released | Antigravity plans | Thinking levels | Role |
|-------|----------|-------------------|-----------------|------|
| Gemini 4 Carbon (`gemini-4-carbon`) | 2026-11-10 | Google AI Ultra, Enterprise; paid AI Pro since 2026-11-23 (9to5Google) | low, medium, high | Strongest model, long-horizon work; slowest in the 2026-11-25 video probe |
| Gemini 4 Hydrogen (`gemini-4-hydrogen`) | 2026-11-12 | paid Google AI Pro and Ultra; Google says all users later | low, medium, high (default), xhigh | Fast everyday model, the Flash successor; the skill's default Gemini lane since 2026-11-25 |
| Gemini 4 Neon (`gemini-4-neon`) | 2026-11-18 | paid Google AI Pro and Ultra | low, medium, high (default), xhigh | Between Hydrogen and Carbon; replaces Argon in the Gemini app |

On 2026-11-20 `agy models` on agy 1.5.13 (one account) listed `gemini-4-neon-low|medium|high|xhigh`,
`gemini-4-hydrogen-low|medium|high|xhigh`, `gemini-4-argon-low|medium|high`,
`gemini-pro-orchestrator-neon` ("Orchestrator (Neon)"), `gemini-pro-orchestrator-g1-pro`
("Orchestrator (Argon)"), `gemini-3.8-flash-*`, `claude-opus-5-5-low|medium|high`,
`claude-sonnet-5-5-low|medium|high` and `gpt-oss-120b-medium`, but no Carbon:
`--model gemini-4-carbon-high` failed before the run with `is not recognized as a known model or
custom model in settings` and the list of available models. On a Pro account, Carbon is reported
greyed out in the interactive `/model` picker and absent from `agy models`, which lists only
selectable models.

Print probes on 1.5.13 that answered: `--model gemini-4-neon-high`, `--model "Gemini 4 Neon
(High)"`, `--model gemini-4-hydrogen-high`, `--model gemini-4-hydrogen --effort xhigh` and
`--model gemini-pro-orchestrator-neon`. Rejected before the run (exit 1, JSON `status: "ERROR"`,
`finished_reason: "error"`): `--model gemini-4-neon --effort max` (`has no "max" effort
(available: low, medium, high, xhigh)`), `--model gemini-4-argon --effort xhigh`, and a display
string with `--effort` (`--effort is not supported for model "Gemini 4 Neon (High)"`). agy's JSON
result has no served-model field (`usage` holds only token counts), so the requested id is all a
run can report. Since 2026-12-03 the recipes below use Neon High, and since 2026-12-23 they name it by
id, `gemini-4-neon-high`, because agy 1.6.3 dropped the "4" from every Gemini 4 display string. From 2026-11-25
they used `"Gemini 4 Hydrogen (High)"`: on agy 1.5.17 it passed both the image check (`agy_image`
saved the requested image in 48 s) and the `watch_clip` check, and it remains the fallback. Neon
passed `watch_clip` (again on agy 1.5.21, where it became the video default on 2026-12-02), but
in one `agy_image` run on 2026-11-25 it returned no `SAVED:` path. One later Neon run
(2026-12-03, agy 1.5.23, macOS) exited 0 in 41 s and saved a 199 KB JPEG matching the prompt;
that is one run, so use Hydrogen for images if Neon fails.

Notes, all live-verified:
- **Print mode auto-denies tools on 1.3.4** (on 1.5.13 only tools that still need a prompt, such
  as shell commands; file edits go through in Auto mode, see "agy 1.5.x" above). A shell command,
  a file write and a URL read were each refused because "headless mode cannot prompt". The run still **exits 0** with
  `status: "SUCCESS"` and an **empty** `response`. stderr says `jetski: no output produced — a
  tool required the "command" permission…`, and JSON lists `denied_actions`. Treat an empty answer
  or any `denied_actions` entry as a failed relay. For text relays, say in the prompt that the
  model must not run shell commands, call MCP tools or create files, and must answer in text.
  To allow a tool, add a `permissions.allow` rule in agy's settings.json, or pass
  `--dangerously-skip-permissions` only with the user's explicit opt-in. On 1.1.0 the same tools
  ran unprompted (a file write, `curl` and authenticated `gh` all ran), so check the version.
- **The old Gemini CLI's per-user API concurrency cap is gone**: three parallel `agy -p` runs
  completed in 8s wall clock — identical to a single run (1.1.0).
- **BUT do not launch agy inside a parallel burst with other model CLIs.** Bisected over 19
  live runs (2026-07-09): `agy -p` hangs indefinitely (9/9) when started alongside 3+ other
  concurrent CLIs (codex/opencode/grok) whose lanes run for more than a few seconds; solo and
  pairwise runs pass 100%, and a 5s stagger does not help. Timing/load-sensitive bug in agy
  1.1.0, not retested on 1.3.4 — run the Gemini lane sequentially (before or after the burst),
  cap it with a timeout, and retest on future agy releases. Reported upstream with the full repro
  matrix: github.com/google-antigravity/antigravity-cli/issues/573. Partial retest on 2026-11-20
  (agy 1.5.13, Linux): an `agy -p` started 2 s after three concurrent `codex exec` lanes
  finished in 3 of 3 rounds (42–44 s, with all three Codex lanes still running when it returned).
  That covers Codex only, not the opencode and grok mix of the original repro, so the sequential
  advice stays.
- **agy-only parallel lanes are a separate case, and not a retest of that hang.** On 2026-11-01,
  agy 1.3.x on one account ran 4 to 6 parallel agy processes with no other model CLI in the
  burst (65 short vertical clips, one clip per call, model `gemini-4-argon-high`): 65 of 65
  finished, 0 failures, about 5.7 minutes per clip on average. Each call used an `agy_run`-style
  900 s deadline and one retry. A lane claimed an item with an atomic `mkdir locks/NN` plus an
  `inflight/NN` file holding the lane PID, skipped output that already existed or an inflight
  PID that was still alive, and removed both markers when done. The runner was
  `setsid nohup bash runner.sh &` (Linux; `setsid` is not on macOS, see the sketch for a Python
  detach). The aggregate index was built once, after every lane finished. One observation, not
  a guarantee. The sketch is in SKILL.md, "Batch jobs: parallel agy lanes". On agy 1.5.23 (Neon,
  macOS) the sketch's old layout failed: with `--add-dir items/NN` from the batch root and a
  prompt that did not name the file, every lane answered that it could not find the clip
  (`AGY_RO` denies `run_command`, there is no listing tool, `read_file` on a directory fails), and
  the runner published those refusals. The sketch now runs agy from the item folder with
  `--add-dir "$PWD"`, names `clip.mp4` in the prompt, publishes only answers whose first line is
  `WATCHED clip.mp4`, and records the lane PID in a way that works on macOS's bash 3.2 (one run
  on 2026-12-04, agy 1.5.23, macOS `/bin/bash` 3.2.57, with the Python detach; see SKILL.md).
- **Bound every run with `agy_run`.** agy is a Go binary, and Go programs ignore SIGALRM, so the
  usual macOS `perl -e 'alarm …; exec agy …'` wrapper does not stop it: a 3 s alarm let a 60 s
  run finish with exit 0 (1.3.4, 2026-10-14). `agy_run` runs agy in a process group led by a
  keeper process, sends the group TERM, then KILL, and exits 124. It needs `python3` 3.9 or newer;
  it does not use `waitid`, which the macOS system Python 3.9 lacks.
  The `agy_image` and `watch_clip` recipes below use it.

```bash
# AGY_RO: answer-only deny rules (same value as SKILL.md); watch_clip below passes it to agy_run.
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
```
- Baseline latency ~3-15s for a trivial prompt on 1.3.4, depending on the reasoning tier; each
  call carries about 17K input tokens of agy's own context.
- Working-directory gotcha: file operations land in the scratch workspace unless you pass
  `--add-dir /path/to/repo`; reads of absolute paths outside the workspace worked (1.1.0).

## Media generation (image / video)

A few targets can generate media, not just text. Only Grok generates video headlessly today;
images also come from Codex and Gemini. Notes live-verified 2026-07-10 unless dated otherwise.

### Grok — native media tools (headless, works)

`grok -p` / `--prompt-file` in the default agentic mode exposes four Imagine-backed media
tools (confirmed by asking grok to list them, and by the CHANGELOG line "Image edits now use
the higher-quality Imagine model"):

| Tool | Purpose |
|------|---------|
| `image_gen` | text → new image |
| `image_edit` | edit / transform an existing image |
| `image_to_video` | single image → video |
| `reference_to_video` | multi-image references + prompt → video |

There is no dedicated flag — you drive the tool through the prompt. Grok is the **only** lane with
video (`image_to_video` / `reference_to_video`). The same residual concerns apply to media as to
text (the global-rule leak + the unverifiable binary — see the data-egress section above), so
media goes through the **`grok_media` helper defined in `SKILL.md`**: a hermetic `env -i` allowlist +
empty `HOME` + a clean temp `GROK_HOME` (not your real `~/.grok`; auth via `GROK_AUTH_PATH` or
`XAI_API_KEY`), an empty non-git CWD (verified outside any git tree), a real watchdog timeout, and a
`--tools` allow-list of ONLY the four media tools (`--deny '*'` would block `image_gen` too —
binary-observed on 0.2.101). `image_gen` writes under the temp `GROK_HOME` session dir; the helper then
publishes only this call's artifacts by copying each into a temp in the output dir and claiming the
final name by **hard-linking** it into place — the ONE atomic, no-clobber, no-follow publish primitive.
A no-hardlink filesystem **fails closed** (no `mv`, no reserve-then-fill — a reopen-by-path could follow
a swapped symlink). It also fails closed *before* publishing on any newline-in-name, and refuses any
file not physically inside the sandbox. Race-safe under concurrent cooperative calls. It returns
non-zero and rolls back ONLY this call's own files (verified by inode) if nothing was produced or grok
failed/timed out/was signalled; it **never removes the output dir** (a rolled-back call that created it
leaves it in place (usually empty; a rare local `.grokpub` signal-window temp may remain — see
SECURITY.md), avoiding a reverse-timing race with a concurrent call). The answer file and the media
manifest live in a separate control base grok is not handed a path to (raises the bar against a
temp-enumerating binary; not a jail — see SECURITY.md).

```bash
grok_media /tmp/img-brief.md /path/to/output-dir
```

where the brief instructs: "Use your `image_gen` tool to generate <description>. Save the file
in the current working directory. Print the saved absolute path on its own line prefixed with
`SAVED:`. If you have no image tool, print `IMAGE TOOL: NONE`." `--disable-web-search` does NOT
disable the media tools — the `--tools` allow-list is the safeguard, not that flag.
For image-only work, Codex needs no such helper: it has no global-rule-leak or data-egress
history and writes straight into your output dir. agy (below) has the same clean record, but on
1.3.x the image lands in agy's own conversation folder, so use `agy_image`, which copies it out
after its path and no-clobber checks (agy 1.1.0 wrote into the `--add-dir` folder).
Live-verified on 0.2.101:
`image_gen` runs under `grok_media`'s empty non-git CWD + clean temp `GROK_HOME` with a `--tools`
allow-list of only the four media tools (a blanket `--deny '*'` blocks `image_gen`).

### GPT (Codex) — image_gen works headless (with an effort caveat)

The Codex CLI ships a built-in `image_gen` tool (modes `generate` / `edit` / `generate-batch`;
default mode needs no `OPENAI_API_KEY`; a CLI fallback `scripts/image_gen.py` uses
`gpt-image-2`). It works headless via `codex exec` — verified 2026-07-10 on codex-cli 0.144.0,
which generated a blue-circle PNG into the target dir. Output also mirrors to
`$CODEX_HOME/generated_images/<session>/exec-<uuid>.png` (`~/.codex` by default).
The recipe below pins `gpt-6.3-astra`, like every GPT recipe in this skill. Live-verified
2026-12-13 on codex-cli 0.177.4 (Linux, ChatGPT login): `image_gen` on `gpt-6.3-astra` at `max`
made a 1254×1254 PNG in about 80 s. The bisected findings below come from earlier GPT models.

- **Outside a git repo, pass `--skip-git-repo-check`.** Without it the run stops at once with
  "Not inside a trusted directory".
- **The copy into the output dir is a sandboxed shell command.** On a Linux host without
  unprivileged user namespaces, bubblewrap cannot start, `codex exec` rejects the escalation
  request, and the file stays only in `$CODEX_HOME/generated_images/<session>/`. The final
  `SAVED:` line then names that path; copy it out yourself.

```bash
cd /path/to/output-dir
perl -e 'alarm shift; exec @ARGV' 480 \
  codex exec --skip-git-repo-check --sandbox workspace-write -c model="gpt-6.3-astra" \
  -c model_reasoning_effort="max" \
  "Call your image_gen tool immediately — do not research docs, spawn subagents, or use any
   skill. Generate a <description>. Save it to the current directory as out.png. Print exactly:
   SAVED: <absolute path>." </dev/null
```

Three findings from bisecting the failure modes (codex-cli 0.144.0):
- **Reasoning effort is NOT the bottleneck.** `max` (one tier below `ultra`) generated a PNG
  in ~55s. The only bad tier is **`ultra`**, whose "automatic task delegation" makes the model
  spawn subagents and disappear into doc/skill lookups instead of calling the tool (a 43-min
  no-output hang). Use `max` or lower for image gen.
- **Close stdin.** With the prompt passed as a positional argument, `codex exec` can block on
  `Reading additional input from stdin...` and never start. Append `</dev/null` (the same run
  that hung then completed in 55s once stdin was closed).
- **Prompt must be imperative:** "call the tool now, don't research/delegate/use skills," or
  even a non-ultra run may wander into the openai-docs skill.
macOS has no `timeout`; wrap with `perl -e 'alarm shift; exec @ARGV' <secs> <cmd>` as above.

### Gemini (agy) — image generation through the image-generator subagent (image only)

**agy 1.3.x (verified 2026-10-14 on 1.3.4).** The 1.1.0 recipe further down no longer works.
Asked to "call your generate_image tool", the root agent called no such tool (its own reasoning
said the tool list had none), reached for a shell command instead, and print mode auto-denied
it: exit 0, empty `response`, no image. What works is agy's built-in `image-generator`
subagent:
- The root agent calls `invoke_subagent` with that type. The subagent runs as a background
  task, and stderr shows `root agent idle; waiting up to 30m0s for 1 background task(s)`.
- The image lands in the run's own conversation folder,
  `~/.gemini/antigravity-cli/brain/<conversation_id>/`, not in your directory; `--add-dir` did
  not change that.
- No `permissions.allow` rule and no `--dangerously-skip-permissions` were needed. The JPEGs
  were 1024×1024, and a timed run took 82 s.

Global rules can still break it. In print mode agy loads `~/.gemini/GEMINI.md` and its MCP
servers. If those rules tell the model to call an MCP tool first (a memory server, for
example), that call is auto-denied and the whole run ends empty, even though the subagent
itself was allowed. The prompt below rules that out.

```bash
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
    --model gemini-4-neon-high --output-format json </dev/null)   # Neon: one run, 41 s, agy 1.5.23 macOS; fallback: gemini-4-hydrogen-high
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

The model's `SAVED:` line is untrusted text, so the function copies a file only when the path
sits inside the folder of this run's `conversation_id`, contains no `..`, and is a regular file
rather than a symlink. Tested 2026-10-14: the function ran live in bash and zsh. An earlier
script form with the same path checks ran against a stubbed `agy` in bash and `zsh -f`, covering
an empty answer, a path outside the folder, a `..` path, a symlink and a missing
`conversation_id`; each exited 3 without copying, and a valid path was copied.

Run the image lane **solo / sequentially** beside other model CLIs: the agy parallel-burst hang
(google-antigravity/antigravity-cli#573, seen on 1.1.0) applies to media runs in a multi-CLI
burst too. The agy-only batch lanes in SKILL.md ("Batch jobs: parallel agy lanes") were a
video-understanding run, not image generation, and they do not retest this hang. No API key
and no OpenRouter are needed; the Google-account login covers it. agy has no native VIDEO tool.
The OpenRouter `google/gemini-3-pro-image` path remains a separate, metered, operator-gated
fallback, not a requirement.

**agy 1.1.0 (historical, verified 2026-07-10).** agy then had a `generate_image` tool that the
root agent called directly. Like Grok's and Codex's media tools, it was not a CLI flag, so it
never showed in `agy models` or `agy --help`. A solo run of
`agy -p "Call your generate_image tool immediately — do not research, spawn subagents, or use a skill. Generate a <description>. Save it to the current directory. Print exactly: SAVED: <absolute path>." --model "Gemini 3.1 Pro (High)" --add-dir "$PWD" </dev/null`
wrote an orange-triangle JPG into the target dir in ~34 s; `--add-dir "$PWD"` made agy write
there. An even earlier "agy has no image tool" reading was wrong. It came from checking
`agy models`/`--help`, which never list runtime tools, and from an attempt that hung in a
parallel burst.

### GLM / Kimi / Claude

No documented headless image/video generation in `opencode` / `zcode` / `kimi -p` /
`claude -p`. Multimodal input does not establish generation support. Watching a video is
a separate question (below); native Kimi video input has not been tested here.

## Video understanding (watching a clip)

Different from generation: the model is asked to *watch* a local clip (event footage, a demo
recording) and describe it, transcribe it, pick a usable window, or flag brand risks. Live-tested
2026-10-09 with the same prompt on the same 40-60 s phone clips (stage talk with speech and
crowd laughter):

| Lane | Watches a local clip headlessly? | What it actually receives |
|------|----------------------------------|---------------------------|
| Gemini via `agy` (`gemini-4-neon-high` since 2026-12-02; `gemini-4-hydrogen-high` as the fallback) | **YES** | About 1 frame per second **plus an automatic speech transcript**; not raw audio (music, applause and crowd noise are inferred, not heard). Timelines matched hand-checked frames within ~1 s (2026-10-05 test, on 3.8 Flash; Hydrogen read the text and both sentences correctly on the 2026-11-25 probe; Neon read both on-screen lines and both sentences word for word, with times, in 24 s on agy 1.5.21 on 2026-12-02); transcripts are detailed enough to find candidate quotes, but re-check a quote before captioning it |
| GLM-5.3-Flash (Z.ai Coding Plan) | **Frames only, and only via the API** | No speech at all: it says so honestly and cannot transcribe. Misread on-screen text once. Neither GLM CLI can pass the video (below) |
| Grok 4.7 (`grok` 1.0.50) | **NO** | Nothing usable (below) |
| GPT (Codex), Claude | Not tested in this pass | — |

**Gemini recipe.** Put the clip alone in a freshly created private directory (re-encode 4K
footage to ~540p first: smaller upload, same answer), make that directory the workspace, keep
it out of a multi-CLI burst (the agy burst hang applies) and cap it with a timeout:

```bash
# fresh private workspace per clip: never reuse a shared dir (agy gets read access to all of it)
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

`--sandbox --settings "$AGY_RO"` keeps this analysis-only (`AGY_RO` is defined with `agy_run` in
SKILL.md): agy 1.5.7+ starts headless runs in Auto mode, which edits workspace files, and a clip
or prompt can carry misleading instructions. Verified 2026-11-20 on agy 1.5.13 with a generated
4-second clip: with `AGY_RO` the model read the on-screen text and the background colour; with
the older `--mode plan --sandbox` the same prompt exited 0 with an empty answer after a denied
shell call. (On 2026-10-09, agy 1.3.4, `--mode plan --sandbox` still worked.) Tell it to only read `clip.mp4`, not to search or create files, to mark unclear words as
`[unclear]`, and to say so if it cannot hear audio. For many clips, call `watch_clip` in a loop
fed on a separate descriptor (as shown), so ffmpeg and agy cannot consume the list. That loop
is sequential. Parallel agy-only lanes for independent clips are a separate observation
(SKILL.md, "Batch jobs: parallel agy lanes"), not a retest of the multi-CLI hang. Keep the prompt to watching the clip: a prompt
that also asks it to list the directory or use another tool can end with `jetski: no output
produced — a tool required the "mcp" permission that headless mode cannot prompt for` (seen
2026-10-09; the same recipe with a watch-only prompt answered). On 1.3.4 such a run exits 0 with
empty output, which is why the recipe checks for an empty answer. Put a line such as "Do not run
shell commands, do not call MCP tools, do not create files; answer in text only" in the watch
prompt: on 2026-10-13 that line turned a run that had ended with the "command" permission error
into a normal answer. Keep `ffmpeg -nostdin` in any loop (ffmpeg otherwise eats the loop's stdin).

**Timing limits.** About one frame per second means any sub-second judgement from a watching lane
is a hypothesis. On 2026-10-13 the High and Medium Gemini 3.8 Flash tiers checked 16 subtitle
cues burned into a preview: Medium passed all 16, while High flagged two cues as about 0.8 s
late; the audio showed both flags were sampling artifacts. Word timestamps that Gemini 3.8 Flash
returned over an API for the same clip drifted by -0.5 to +1.2 s. No lane in this skill returns
reliable word-level timestamps. For subtitle timing, use a speech-to-text API that returns word
timestamps (for example ElevenLabs Scribe v2 with `timestamps_granularity=word`, about 10 ms
resolution), and use the watching lane for content review only.

**GLM: why the CLIs fail, and the path that works.**
- `opencode` 1.18.35 lists `zai-coding-plan/glm-5.3-flash` with `input.video: true`
  (`opencode models zai-coding-plan --verbose`), but cannot deliver it: plain `run -f clip.mp4`
  fails with `Cannot read binary file` (every file is sent as `text/plain`), and `run --attach
  <opencode serve>` sends `video/mp4` only for the `@ai-sdk/openai-compatible` provider to throw
  `'file part media type video/mp4' functionality not supported`. `run` then **exits 0 with empty
  output**; the error is visible only in `opencode serve --print-logs`.
- `zcode` 0.16.9 `--attach clip.mp4` reaches the model as an empty placeholder, even with a config
  that declares the model's video modality.
- What works: the Coding Plan's OpenAI-compatible endpoint itself accepts a `video_url` part with a
  base64 data URI. Keep the clip under 8 MB. Read the key inside the process; never put it on the
  command line:

```python
import base64, json, os, urllib.request
key = os.environ["ZAI_API_KEY"]            # your Coding Plan key, loaded by your own secret helper
clip = base64.b64encode(open("clip.mp4", "rb").read()).decode()
body = {"model": "glm-5.3-flash", "max_tokens": 8000, "messages": [{"role": "user", "content": [
    {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + clip}},
    {"type": "text", "text": open("watch-prompt.md").read()}]}]}
req = urllib.request.Request("https://api.z.ai/api/coding/paas/v4/chat/completions",
    data=json.dumps(body).encode(), method="POST",
    headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
print(json.load(urllib.request.urlopen(req, timeout=600))["choices"][0]["message"]["content"])
```

  A 40 s clip took ~25-70 s. Z.ai also ships a Vision MCP server (`video_analysis`, local or
  remote clips up to 8 MB) for MCP-capable clients; it was not tested here.

**Grok: no video input.** Source (`xai-org/grok-build` main `2bdd1d6`) and binary 1.0.50 agree:
`read_file` lists `mp4`/`mov` as binary and skips them (`Cannot read binary file`), and the headless
CLI forwards only Image blocks from `--prompt-json` / a `.json` `--prompt-file` (no video block;
audio and resource blocks are dropped). A clip sent as an image block came back as "format wasn't
recognized". Inline base64 in `--prompt-json` also hits the shell's argument-length limit; use a
`.json` `--prompt-file` for large content blocks. Grok's video tools generate video, they do not
read it.

**Verify before acting on a model's flag.** In the same test a model misread a sponsor logo on a
stage screen as an offensive word; a zoomed frame showed an ordinary brand name. Zoom into the
frame yourself before treating a brand-safety flag as real, and do not caption a quote unless the
transcript reproduces it word for word. Speaker identity is not stable either: two Gemini runs on
the same clip named two different people (one of them a speaker who was not on stage), so take
names from the on-screen lower third or your own check, never from the model alone.

## Claude — claude print mode

`claude -p` / `--print` runs Claude Code non-interactively: same agent loop, prints a result,
exits. Any CLI option works with `-p`. Anthropic released `claude-opus-5-6` on 2026-12-21;
the **Claude Code binary must be 2.1.354+**. A CLI that is too old can reject a new id even while
logged in (2.1.260 answered `claude-opus-5-5` with HTTP 400); no prompt content is a substitute
for a supported CLI. In an allowed
first-party Claude Code workflow, after checking version and auth, make one bounded
tool-less call with `--model claude-opus-5-6 --safe-mode --tools "" --output-format json`
and require success plus `modelUsage` containing `claude-opus-5-6`. Do not mistake a
successful-looking text response or the requested flag for proof of the served model;
do not auto-fallback to another id. For a non-Anthropic orchestrator, the compliance
gate in `SKILL.md` still applies — a newer CLI does not relax it.

On an account with Claude Code **2.1.354+**, verify the served model with a bounded,
tool-less print-mode turn (this sends only the synthetic prompt to Anthropic; it
prints no response or credential content):

```bash
python3 - <<'PY'
import json
import subprocess
import sys

try:
    run = subprocess.run(
        ["claude", "-p", "Reply with exactly OPUS56_PROBE_OK. Do not use tools.",
         "--model", "claude-opus-5-6", "--safe-mode", "--tools", "",
         "--no-session-persistence", "--output-format", "json"],
        capture_output=True, text=True, timeout=90, check=False,
    )
except subprocess.TimeoutExpired:
    sys.exit("Claude model probe timed out")
if run.returncode != 0:
    sys.exit("Claude Code rejected the bounded model probe; check version/auth")
try:
    result = json.loads(run.stdout)
except json.JSONDecodeError:
    sys.exit("Claude Code did not return JSON")
if not isinstance(result, dict):
    sys.exit("Claude Code returned an unexpected JSON shape")
served = result.get("modelUsage")
if result.get("is_error") or not isinstance(served, dict) or "claude-opus-5-6" not in served:
    sys.exit("Requested Claude model was not confirmed by modelUsage")
print("OPUS56_MODEL_CONFIRMED")
PY
```

Treat any nonzero/timeout/mismatched `modelUsage` as unavailable; do not fall back
silently or call the print-mode probe an authenticated subscription success.

Minimum Claude Code versions for the current models, per the
[model configuration docs](https://code.claude.com/docs/en/model-config): Opus 5.6 and
Sonnet 5.6 2.1.354, Fable 5.2 2.1.321, Haiku 5.5 2.1.293, Sonnet 5.5 2.1.284, Opus 5.5 2.1.280.
On the Anthropic API the `opus` and `sonnet` aliases resolve to the 5.6 models, `haiku` to
Haiku 5.5, and `fable` to Fable 5.2 (Fable 5 in Claude apps gateway sessions). Two cases keep an
account on Opus 5.5: an Enterprise plan until an admin allows the 5.6 models, and zero data
retention, because Opus 5.6 needs data retention unless Anthropic has cleared the organization.
Pin `claude-opus-5-5` there. The same probe shape works for any of these ids;
change the model id and the `modelUsage` check together.

**Content-based fallback changes the served model.** Fable, Opus 5 and later and Sonnet 5.5 and
later run with safety classifiers. A flagged request re-runs on another model, per the
[fallback table](https://code.claude.com/docs/en/model-config#automatic-model-fallback) (Anthropic
API, read 2026-12-25):

| Requested | Cybersecurity | Biology | Cryptanalysis | LLM research |
|-----------|---------------|---------|---------------|--------------|
| Fable 5.2 | Opus 4.8 | Opus 5 | Fable 5.1 | Opus 5 |
| Opus 5.6 | Opus 4.8 | Opus 5 | Opus 5.5 | Opus 5.5 |
| Opus 5.5 | Opus 4.8 | Opus 5 | Opus 5 | Opus 5 |
| Sonnet 5.6 | Sonnet 5 | Sonnet 5.5 | Sonnet 5.5 | Sonnet 5 |
| Sonnet 5.5 | Sonnet 5 | refuses | not flagged | Sonnet 5 |

Security reviews are the most likely relay prompts to trip this. When `modelUsage`
names a fallback model, report that model as the one that answered, not the requested one.

| Flag | Meaning |
|------|---------|
| `--model <model>` | Alias (`fable`, `opus`, `sonnet`) or full name (`claude-fable-5-2`); preserve any supported variant suffix verbatim. Availability is account/version-dependent. |
| `--output-format <fmt>` | `text` (default), `json` (single result), `stream-json` (NDJSON). |
| `--input-format <fmt>` | `text` (default), `stream-json`. |
| `--effort <level>` | `low\|medium\|high\|xhigh\|max`. The `CLAUDE_CODE_EFFORT_LEVEL` environment variable outranks this flag. Fable 5.2 and Opus 5.6 default to `medium`. `fable_relay` sends `high` (`max` in deep mode); both Claude helpers send `xhigh` for an Opus id. |
| `ultrathink` (word in the prompt) | Not a flag. Claude Code adds an in-context instruction for deeper reasoning on that turn, in print mode too (2.1.322: the transcript gains an `ultrathink_effort` attachment). In the interactive terminal it can also raise the turn to `xhigh`. `CLAUDE_CODE_DISABLE_ULTRATHINK` turns it off. |
| `-c, --continue` | Continue the most recent conversation in the cwd. |
| `-r, --resume [id]` | Resume by session id. |
| `--fork-session` | On resume, create a new session id. |
| `--append-system-prompt <text>` | Append to the system prompt. |
| `--agents <json>` | Define custom inline agents. |
| `--allowedTools "Bash,Read,Edit"` | Pre-approve tools for unattended runs. |
| `--permission-mode <mode>` | `acceptEdits`, `auto`, `bypassPermissions`, `default`, `dontAsk`, `plan`. |
| `--max-budget-usd <N>` | Spend guardrail (print mode only), checked after each model turn against Claude Code's own list-price estimate ("Claude Code computes the dollar figure locally from token counts at list price", [costs](https://code.claude.com/docs/en/costs)); on a subscription that figure is not a bill. A tools-off relay is one turn, so it overshoots the cap and then ends with `subtype: error_max_budget_usd`, exit 1 and an empty JSON `result` (2.1.325: a $0.0012 cap ended at an estimated $0.0056). The streamed `assistant` event still holds the text; `relay_run.py` prints it and exits 4. The helpers add a default cap only with metered credentials (`ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`/`_VERTEX`/`_FOUNDRY`, or `HEADLESS_RELAY_CLAUDE_BILLING=api`); see SKILL.md. A `--max-turns` flag no longer exists on 2.1.198. |
| `--fallback-model <model>` | Auto-fallback when the default is unavailable (comma-separated list). |

`stream-json` requires `--verbose`; token-level deltas also need `--include-partial-messages`.
Without partial messages the stream still carries `system`/`init` (requested model, version,
`memory_paths`), `system`/`thinking_tokens` events with a running `estimated_tokens` count while
the model thinks, one `assistant` event per message (its full text) and the final `result`
event, which is the same object `--output-format json` prints. `relay_run.py` uses the thinking
count and the time since the last event as its heartbeat. Verified on Claude Code 2.1.325.

| Flag | What it keeps out of a relay child (2.1.325, project/local settings tested) |
|------|---------------------------------------------------------------------------|
| `--setting-sources ""` | CLAUDE.md files, settings such as `language`, hooks. Auto-memory stays on. OAuth works. |
| `--safe-mode` | CLAUDE.md, hooks, MCP servers, plugins, skills, auto-memory. The `language` setting **still applies**. OAuth works. |
| both | all of the above; this is what `fable_relay` adds by default |
| `--bare` | everything, but auth becomes `ANTHROPIC_API_KEY` or `apiKeyHelper` only; OAuth and the keychain are never read, so subscription logins fail. Do not use it for subscription relays. |
Session id lookup for `--resume` is scoped to the current directory and its git worktrees.

Define `claude_relay` from `SKILL.md` before the generic commands below. With an unset or empty
`HEADLESS_RELAY_CLAUDE_MODEL`, it does not inject `--model` or parse settings: native Claude owns
effective settings/env/profile/resume selection. A non-empty relay override is passed verbatim as
one argument. Never strip a printable `[1m]` suffix. It is part of a model variant; an ANSI
escape contains an actual ESC control byte. An alias may select a different variant; this is not
a claim that every alias always collapses a full id. See the
[model configuration docs](https://code.claude.com/docs/en/model-config) and
[settings docs](https://code.claude.com/docs/en/settings). The explicit `claude-opus-5-6`
capability probe above intentionally pins a model and remains separate from generic defaults.

In-session alternative (usually preferred for a single same-provider opinion): the harness's
native subagent — no subprocess, result returns straight to the orchestrator.

## Output-format shapes and jq parsing

Claude `--output-format json` returns one object:

```json
{ "type": "result", "subtype": "success", "is_error": false,
  "total_cost_usd": 0.0034, "num_turns": 4,
  "result": "…answer text…", "session_id": "abc-123" }
```

```bash
result=$(claude_relay -p "task" --output-format json)
echo "$result" | jq -r '.result'          # answer text
echo "$result" | jq -r '.session_id'       # for --resume
echo "$result" | jq -r '.total_cost_usd'   # spend
```

Claude `stream-json`: one JSON object per line. First line is a `system` event, `subtype:init`
(session id, model, tools, MCP servers). Tee the raw stream before parsing:

```bash
claude_relay -p "refactor the config loader" \
  --output-format stream-json --verbose \
  | tee /tmp/run.jsonl \
  | jq -r 'select(.type=="result") | .result'
```

ZCode `--json` returns one object (live-captured shape, CLI 0.15.0):

```json
{ "sessionId": "sess_…", "traceId": "…", "turnId": "turn_…",
  "response": "…answer text…",
  "usage": { "inputTokens": 7913, "outputTokens": 8, "cacheReadTokens": 7552 },
  "eventCount": 16,
  "projection": { "status": "idle", "turnCount": 1, "contextWindow": 1000000 } }
```

Extract with `jq -r '.response'`; resume later with `--resume "$(… | jq -r '.sessionId')"`.

Grok `--output-format json`: one object with keys `requestId`, `sessionId`, `stopReason`,
`text`, `thought` (verified 0.2.91) — extract with `jq -r '.text'`. `streaming-json` emits
incremental events (files modified, commands run) for CI integration.

Codex `--json`: JSONL event stream on stdout. Simpler for a single final answer: use
`-o /tmp/last.txt` to write only the last message, then read the file.

Kimi `--output-format stream-json`: JSONL Assistant and Tool messages. Capture the raw stream
before parsing because the official CLI documents message roles but does not promise a stable
single final-result field:

```bash
KIMI_MODEL="${HEADLESS_RELAY_KIMI_MODEL:-kimi-code/k3.1-pro}"
if kimi_relay "summarize the change" "$KIMI_MODEL" stream-json > /tmp/kimi-run.jsonl; then
  sed -n '1,20p' /tmp/kimi-run.jsonl
fi
```

Do not hardcode exit-code assumptions beyond zero-vs-nonzero; branch on that and read the
structured output for the precise reason. When capturing a piped tool's exit through `tee`, use
`${PIPESTATUS[0]}` — `$?` reports `tee`'s status, not the model CLI's.

## Full troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| Codex: `unexpected argument '--ask-for-approval'` (or `--full-auto` warning) | exec is non-interactive; approval flags belong to interactive `codex` | Drop the flag; use `--sandbox` + the network `-c` override only |
| Codex behaves differently on another machine (writes/network that "shouldn't" work) | exec loads `~/.codex/config.toml`; `on-request` + auto-reviewer configs can escalate failed commands out of the sandbox | Pass explicit `--sandbox`/`-c` flags, or `--ignore-user-config` for reproducible runs |
| Codex "network access restricted", `gh`/`curl` fail | `workspace-write` blocks network by default | Add `-c 'sandbox_workspace_write.network_access=true'` |
| Codex stops with a clarifying question instead of reviewing | Default read-only sandbox blocked a command it needed | Escalate sandbox only as far as needed; or pre-fetch data into the prompt file |
| Codex answer seems shallow | For `gpt-6.3-astra`, the bundled catalog (from the 0.177.3 release) lists `low`; a refreshed account catalog showed `medium` on 2026-12-13. The skill's answer recipes pass `-c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"` | Pass `-c model="gpt-6.3-astra"` and `-c model_reasoning_effort="high"` / `"xhigh"` / `"max"` explicitly (or pin both in config.toml) |
| Prompt with backticks / `$` / newlines mangled or executed | Shell interpreted the inline `"…"` | Write to a file; feed via stdin, `--prompt-file`, or a quoted `"$(cat file)"` |
| You ran an old, pre-2026-07-15 Grok Build in a real repo | Older versions bundled + uploaded the whole tracked repo + git history to xAI GCS (see the data-egress section above; the path is gone from source in the open-sourced release) | Follow [../SECURITY.md](../SECURITY.md) to check logs and rotate any exposed secrets |
| "Is Grok read-only / local / safe?" | No — it's a cloud model like the others. The whole-repo upload is gone per the 2026-07-15 source audit; the global-rule leak and the unverifiable binary remain | Never present Grok as local; run it through `grok_relay`'s hermetic env-i + empty-HOME + clean-temp-GROK_HOME shape either way |
| Grok stderr noise: `AuthorizationRequired`, `Skipping MCP tool` (stdout still arrives) | Cosmetic startup noise + digit-prefixed MCP tool names | Pipe `2>/dev/null` |
| Grok `-p` hangs 2+ min, no stdout (stderr may show `worker quit with fatal … Auth(AuthorizationRequired)`, or nothing) | Provider-side 502 from `cli-chat-proxy.grok.com` (CLI swallows it), or a stale cached token | Run the `RUST_LOG=debug` diagnosis in the Grok section: 502s in the log = provider outage, skip Grok and retry later; no 502s + fatal auth line = `grok login` + one retry. Wrap unattended calls in a timeout |
| Grok surfaces unrelated tweets/blogs as "evidence" | Web search left on | Add `--disable-web-search` |
| Grok: `Couldn't set model 'grok-build': Invalid params: "unknown model id"` | `grok-build` retired from the CLI at the grok-4.5 launch (2026-07-08) | Use an id listed for this account, e.g. `-m grok-4.7` only when `grok models` lists it |
| Grok: `grok models` prints "You are not authenticated." though login should be fine | Header mirrors an expired cached access token read at process start; the same call then refreshes and fetches the catalog (routine after idle) | If a model list appears below the header → **available**, use the lane. Only "not authenticated" with NO model list is real: auth.json present → one bounded real call decides; auth.json absent → `grok login`. Match on `Available models:` / `Default model:`, not the header. `--yolo` / `--always-approve` are permission flags, never the fix |
| Grok answer seems shallow | A lighter model (e.g. `grok-composer-2.5-fast`) was selected | Pin an id shown in this account's `grok models`; use `-m grok-4.7` only if explicitly listed |
| OpenCode `-f` file attach errors / `Cannot read binary file` | Without `--attach`, `run -f` sends every file as `text/plain` | Pipe text prompts on stdin; for binary files run `opencode serve` and `run --attach http://127.0.0.1:<port>` (video still fails, see Video understanding) |
| `opencode --version` / `run` prints nothing (looks hung), exit 137 | An old CLI binary in `~/.opencode/bin` killed at launch by macOS (`codesign -v` → invalid signature); updating the desktop app does not update the CLI | Reinstall the CLI from the official `anomalyco/opencode` release (check the SHA-256), then rerun the preflight |
| `opencode run --attach … -f clip.mp4` exits 0 with no output | `@ai-sdk/openai-compatible` rejects video file parts; the error is only in `opencode serve --print-logs` | Use the Coding Plan API `video_url` path or Gemini (Video understanding section) |
| zcode: `无法定位 CLI ZCode Built-in Provider Config：…` | ZCode app 3.14.5 / CLI 0.16.9 ships the provider file at `Resources/config/provider/`, the CLI looks in `glm/provider/` | Use the symlink shim wrapper in the ZCode section; no app files need changing |
| zcode `--attach clip.mp4`: the model says nothing came through | The CLI does not forward video to the model | Use the Coding Plan API `video_url` path or Gemini |
| Grok cannot "see" a video file | `read_file` skips `mp4`/`mov` as binary; only Image content blocks are forwarded | No Grok video input; use Gemini |
| Kimi reports no provider / not logged in | Native Kimi OAuth is absent or expired; OpenCode auth is unrelated | Run `kimi login` and complete the device-code flow; do not copy token files or log out of OpenCode/Z.AI |
| Kimi rejects K3 with an entitlement error | The current membership tier does not expose native K3 | Report the exact error and let the user choose another native alias, e.g. `kimi-code/kimi-for-coding`; never silently substitute GLM or OpenCode Go |
| Kimi `-p` modifies files during a review | Print mode uses `auto` permissions and cannot combine with `--plan` | Pass the diff/file text in the prompt; only grant repo access after static Kimi permission rules are suitable |
| Kimi: `Invalid value for --output-format: Output format is only supported for print UI` | The archived Python `kimi-cli` (`kimi, version 1.x`) is first on PATH; its `-p` is only the prompt text | Install the Kimi Code CLI (`@moonshot-ai/kimi-code`) and make its `kimi` resolve first |
| Kimi logs in but has no coding quota | The free Adagio plan includes no Kimi Code access | Use a paid membership, or configure a metered Open Platform API key with `/login`; then use the [filtered alias check](#kimi-k3--kimi-print-mode) before passing an alias |
| `kimi-relay: refusing: [Errno 3] No such process` after every macOS run, real exit status hidden | Older relay: macOS answers ESRCH from `getpgid` and EPERM from `killpg` for the exited-but-unreaped leader | Update the skill; the fixed helper proves ownership with `waitid(WNOWAIT)` and accepts EPERM only when no live member remains |
| Kimi `-p` remains alive after the answer | Background tasks/subagents keep print mode alive by default | Bound the shell/tool call; if the user wants one-turn behavior, they may set `print_background_mode = "exit"` in their Kimi config |
| Kimi works manually but automation is rejected/suspended | Kimi Code subscriptions are limited to personal interactive use | Keep native OAuth relays user-triggered; use metered Kimi Platform credentials for cron, batch, or services |
| zcode: `Model config is missing. Create ~/.zcode/cli/config.json …` | No CLI config and no env vars | Apply Recipe A, B, or C above |
| zcode config written but `model: Invalid input` in `~/.zcode/cli/log/` | `model.main` written as an object or bad ref | `model.main` must be a `provider/model` STRING, e.g. `"zai/glm-5.3"` |
| `zcode login`: `OAuth response is not valid JSON` | Open Z.ai bug (feedback #51, #20) | Skip login; use Recipe A/B/C |
| GLM cites a CI yml / vercel.json / env change absent from the diff | GLM tends to hallucinate infrastructure claims | Verify against the real file before acting |
| GLM confuses similar functions across files | Known limitation | Cross-check its findings against actual file paths |
| A model returns empty JSON `.text`/`.result`/`.response` | Field name differs by version | Inspect the raw JSON once; adjust the `jq` path |
| agy file operations land in `~/.gemini/antigravity-cli/scratch` | Antigravity's default working dir is its own scratch workspace, not your cwd | Pass `--add-dir /path/to/repo` (it becomes the working directory); use absolute paths in prompts |
| agy: `flag needs an argument: -print` | `-p` was given no value | Use `agy_answer 300 -p "$(cat file)"` (quoted command substitution passes the bytes verbatim; bare `agy -p` on 1.5.x can edit files), or on agy 1.3.x+ omit `-p` and pipe the file on stdin with `--settings "$AGY_RO"` |
| agy exits 0 with empty output; stderr `jetski: no output produced — a tool required the "…" permission` | agy 1.3.x print mode auto-denies tools; JSON output lists `denied_actions` | Tell the model to answer in text without tools, or add a `permissions.allow` rule; treat empty output as a failed relay |
| agy: `--effort is not supported for model "Gemini 4 Neon (High)"` | `--effort` only works with a base model id | Use `--model gemini-4-neon --effort high`, or `--model gemini-4-neon-high` without `--effort` |
| agy: `invalid model selection … Gemini 4 Neon (High) is not recognized as a known model` | agy 1.6.3 renamed the display strings (`Gemini Neon (High)`); the ids did not change | Use the id: `--model gemini-4-neon-high` |
| agy video run ends empty: `a tool required the "read_file" permission` | Gemini tried to open a skill from `~/.agents/skills` (for example a video skill), which is outside the workspace; on agy 1.6.3 this ended 7 of 13 test runs with your own home | Run it from `agy_home`, as `watch_clip` does, and name `clip.mp4` in the prompt |
| agy modifies files you only wanted reviewed | agy 1.5.7+ starts headless runs in Auto mode, which edits workspace files without asking (1.1.x also ran tools unprompted; 1.3.x auto-denied them) | Pass `--settings "$AGY_RO"` (or use `agy_answer`, which adds it), and do not pass `--dangerously-skip-permissions` for reviews. `--mode plan` is not a substitute on 1.5.13 |
| agy: `jetski: no output produced — a tool required the "mcp" permission …` | The prompt made agy reach for a tool that headless mode auto-denies (e.g. listing a directory), or a global rule in `~/.gemini/GEMINI.md` told the model to call an MCP tool first (seen 2026-10-14 with a memory server) | Keep the prompt to the task (e.g. watch only `clip.mp4`), add "do not call MCP or memory tools", and rerun; do not reach for `--dangerously-skip-permissions` |
| agy image prompt ("call your generate_image tool") exits 0 with no image | agy 1.3.x: the root agent called no `generate_image` tool, made a shell call instead, and print mode denied it | Use `agy_image` (built-in image-generator subagent; the file is copied out of `~/.gemini/antigravity-cli/brain/<conversation_id>/` after a path check) |
| agy `-p` hangs forever inside a parallel multi-CLI burst | agy 1.1.0 timing/load bug when 3+ other model CLIs run concurrently (solo/pairwise reliable; stagger insufficient) | Run the Gemini lane sequentially around the burst; always cap agy with a timeout. agy-only lanes for independent jobs are a separate observed case (SKILL.md, "Batch jobs: parallel agy lanes"), not a retest of this hang |
| CLI missing or "not authenticated" | Not installed / logged out | Report it, skip that model; run `codex login` / `opencode auth login` / `kimi login` / `grok login` as needed — do not substitute another model silently. Exception: Grok's "not authenticated" from `grok models` is not conclusive — walk the Grok availability ladder first |
| Long run hangs the shell tool | Tool-level timeout | Set an explicit timeout, or run in background and poll |
