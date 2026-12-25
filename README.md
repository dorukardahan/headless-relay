# headless-relay

headless-relay is an [Agent Skill](https://agentskills.io) that lets your coding agent use
the other AI models installed on your machine, without you leaving the session. You say
"ask Codex what it thinks of this function", "get a second opinion on this bug from GLM and
Grok", "have Gemini generate an image for this post", or "have Gemini watch this clip and
transcribe it". Your agent quietly runs the right
tool in the background, reads the answer, and reports back to you. No new accounts, no API
juggling: it drives the AI tools you already have, with the logins you already use.

It works in any coding agent that reads Agent Skills and can run shell commands: Claude
Code, OpenAI Codex CLI, xAI Grok, Cursor, OpenClaw, Nous Research Hermes and friends.
Six model lanes ship ready to use (GPT, GLM, Kimi, Grok, Gemini, Claude), and you can plug in your
own, including local models running through Ollama, LM Studio, or Apple MLX. Installation
is a single `git clone`; everything else on this page is detail for when you need it.

## Security and privacy

The hosted model lanes send the brief and any supplied context to their provider;
only a separately configured local target can keep inference on your machine.
For Grok, use `grok_relay` / `grok_media`: they limit inherited environment and
local context with an empty synthetic `HOME`, a clean temporary `GROK_HOME`, a
non-git working directory, restricted tools and a watchdog. This is defense in
depth, **not a full OS sandbox** or a guarantee about provider-side retention.
Subscription auth grants read/write access to the credential's whole parent directory;
use a dedicated auth-only directory outside repository trees. This is a recommendation,
not a complete enforced repository-access boundary. Personal/consumer auth is supported;
team/enterprise managed-policy parity is unverified.
[Historical Grok Build repo-upload evidence, dated audits and hardening details](SECURITY.md)
are separate from today's model-turn traffic; the old incident is not a claim
that current Grok versions automatically upload your entire repository.

## What it can do

- **Second opinions**: hand a diff, a bug, a PR review, or a design question to GPT, GLM,
  Kimi, Grok, Gemini, or Claude
- **Independent by design**: a second opinion from GPT, GLM, Gemini or Claude sees your brief, not your
  global rules, skills or MCP tools, and still uses the login you already have
- **Consensus**: send the same prompt to several models in parallel and compare answers
- **Party / Council Mode**: explicitly ask every safely available built-in and custom lane the
  same canonical user brief, including independent native subagents for same-provider lanes;
  preserve dissent and record receipts/skips. A skill/protocol, not an executable council engine;
  complete bookkeeping is separate from useful success. Contributed by [@AytuncYildizli](https://github.com/AytuncYildizli).
- **Image / video generation**: headless, through Codex, Gemini, or Grok (Grok under a hermetic
  `env -i` + empty HOME + clean temp GROK_HOME, only the four media tools allowed, media published
  atomically); Grok is
  the only lane that also does video. The skill documents each CLI's quirks
- **Video understanding**: which lane can actually *watch* a local clip (Gemini 4 Neon via agy:
  frames plus a speech transcript; GLM-5.3-Flash: frames only, via the Coding Plan API; Grok: no),
  with recipes
- **Scripting**: JSON output parsing and session resume for multi-turn work
- **Safety rails**: a preflight gate (installed + logged in?), a provider-terms compliance gate
  for non-native harnesses, and a **hardened, tool-restricted helper for Grok (hermetic `env -i` + empty
  HOME + clean temp GROK_HOME, personal-scope auth)** (see the security note above and [SECURITY.md](SECURITY.md))
- **Custom targets**: add any one-shot CLI as a lane (local models included) via a small
  JSON registry, contributed by [@AytuncYildizli](https://github.com/AytuncYildizli)

The native Kimi lane was contributed by [@AytuncYildizli](https://github.com/AytuncYildizli).
Its lifecycle/path guards are regression-tested with synthetic CLIs only.

## Pairs well with RePrompter

A lazy prompt relayed to another model is still a lazy prompt.
[RePrompter](https://github.com/AytuncYildizli/reprompter) structures your prompt first,
then hands it to headless-relay for delivery. Quality in, quality out. The pairing recipe
lives in `references/reprompter-relay.md`.

## What's inside

| File | Purpose |
|------|---------|
| `SKILL.md` | Core instructions (loaded by the agent) |
| `SECURITY.md` | Grok's historical whole-repo upload: primary sources, xAI's 2026-07-15 open-source response, the source audit, and migration notes for anyone who ran an old Grok Build version |
| `references/cli-reference.md` | Per-CLI flag tables, ZCode setup recipes, output shapes, troubleshooting |
| `references/anthropic-terms.md` | Provider-terms compliance detail with citations |
| `references/custom-targets.md` | Connect your own targets (local models via Ollama, LM Studio/MLX, any one-shot CLI) through `~/.agents/relay-targets.json` |
| `references/party-mode.md` | Party/Council protocol: native/CLI roster, canonical user brief, private receipts, scheduling guidance, dissent, separate bookkeeping and useful outcomes |
| `references/reprompter-relay.md` | Pairing recipe for [RePrompter](https://github.com/AytuncYildizli/reprompter): structure the prompt first, then relay it |
| `scripts/regression-grok-safety.sh` | Static text tripwire: fails if the Grok isolation safeguard or its security anchors regress |
| `scripts/regression-party-mode.sh` | Shell entrypoint for the Party documentation tripwire (Python 3 stdlib); no model calls or runtime council guarantees |
| `scripts/test-party-contract.py` | Anchored visible-clause checks, negative mutations (native/receipt/timeout/privacy/private directory), and explicitly test-only record-rule fixtures; not a provider executor |
| `scripts/test-grok-runtime.sh` | Runtime counterpart to the tripwire: extracts the shipped `grok_relay` / `grok_media` from `SKILL.md` and exercises the isolation, process-lifecycle, and fail-closed publish matrix under sh/bash/zsh against a fake `grok` (real grok / network never touched), with mutation red-green checks |
| `scripts/print-model-catalog.sh` | Machine-local catalog: asks installed CLIs which model ids they serve *today*. Not a published menu. |
| `scripts/catalog_watchdog.py` | Process-group watchdog used by the catalog (timeout / INT / TERM / HUP). After a normal CLI exit it does not `killpg` — that pgid could already be reused. Secrets stay out of argv. |
| `scripts/regression-model-pins.sh` | Static tripwire: fails if docs teach `codex models` as a catalog (that starts a session on 0.144) |
| `scripts/regression-kimi-target.sh` | Static tripwire for native Kimi routing/auth separation; not runtime proof |
| `scripts/regression-agy-readonly.sh` | Offline bash regression for the Gemini lane: runs the shipped `agy_answer` with an `agy` argv stub (the `AGY_RO` rules come first; `--settings`, `--mode`, `--output-format` and `--` are refused) and checks that `watch_clip`, Party Mode and the agy batch pass `AGY_RO`; no model calls |
| `scripts/kimi_relay.py` | Kimi-only external watchdog, physical non-git cwd and empty skills; native CLI retains auth ownership |
| `scripts/test-kimi-runtime.py` | Synthetic sh/bash lifecycle, path and argv regressions; no real Kimi/network |
| `scripts/regression-claude-target.sh` / `scripts/test-claude-target.py` | Offline stdlib Python regression: executes the shipped Claude helper with a stream-json stub under sh/bash, synthetic settings/profiles, and missing/poisoned jq. Tests native delegation (no effort sent), opaque overrides (including printable `[1m]`), the Opus `xhigh` default and its override, billing-aware caps, the deadline argument, the accounting line, a deadline that returns 124, resume/error propagation, the caller's setup (`CLAUDE_CONFIG_DIR`) surviving a shell function named `claude` under sh/bash/zsh, and negative mutations; no real Claude or network. |
| `scripts/regression-fable-target.sh` / `scripts/test-fable-target.py` | Offline stdlib Python regression for the shipped `fable_relay` / `fable_relay_deep` helpers under sh/bash with a stream-json `claude` stub: council mode (`high`, no `ultrathink`, 600 s; `xhigh` for an Opus model) and deep mode (`max` + `ultrathink`, 1200 s), billing-aware caps (none on a subscription login, $2 / $5 with an API key, an explicit budget always wins), env overrides, isolation flags, `CLAUDE_CODE_EFFORT_LEVEL` forced for the child, a deadline that kills a grandchild and returns 124, a budget-cap stop that returns 4, and negative mutations; no real Claude or network. |
| `scripts/relay_run.py` | Bounded lane runner behind `claude_relay`, `fable_relay` and `lane_run`: own process group, deadline kill (124), empty output is a failure (3), stream-json heartbeat and an accounting line for Claude runs |
| `scripts/opinion.py` | Second opinions from a clean home under `~/.headless-relay`: no global rules, skills, MCP servers or repo files, tools off, your existing login. Runs on macOS, Linux and Windows |
| `scripts/test-opinion.py` | Offline regression for `opinion.py` and the runner's deadline, exit codes and UTF-8 output with stub CLIs; no shell needed, runs on macOS, Linux and Windows in CI (`.github/workflows/test.yml`) |
| `scripts/regression-lane-run.sh` / `scripts/test-lane-run.py` | Offline regression for `lane_run` and `glm_answer` with stub CLIs: deadline kill, empty-output rule, status passthrough, `--stdin`, and the single OpenCode-to-ZCode GLM fallback, which must pass `--mode plan` (never yolo) and run from an empty non-git temp directory |
| `scripts/regression-agy-batch.sh` / `scripts/test-agy-batch.py` | Offline regression for the agy batch sketch in SKILL.md with a stub `agy_run`, under `/bin/bash`, `bash` on PATH and any shell in `HEADLESS_RELAY_TEST_SHELLS` (e.g. a bash 3.2 build): agy runs from the item folder with `--add-dir "$PWD"` and a prompt naming `clip.mp4`; refusals, `NO CLIP`, empty and failed answers are never published; a failed item is tried twice per launch; stale claims are reclaimed by one lane; the lane PID is recorded without `$BASHPID`; negative mutations |
| `LICENSE.txt` | MIT license |

## Install

headless-relay is a plain [Agent Skill](https://agentskills.io): one `SKILL.md` plus
references. It runs in **any agent that reads Agent Skills and can execute shell commands**,
not just the ones named below. Copy (or clone) the `headless-relay/` directory into your
agent's skills directory:

| Platform | User-wide skills directory |
|----------|---------------------------|
| Claude Code | `~/.claude/skills/headless-relay/` (project: `.claude/skills/`) |
| OpenAI Codex CLI | `~/.agents/skills/headless-relay/` (repo: `.agents/skills/`; legacy `~/.codex/skills/` still works) |
| xAI Grok Build CLI | `~/.grok/skills/headless-relay/`. Grok also auto-loads `~/.claude/skills/` via its Claude compatibility path, so a Claude Code install covers Grok too |
| OpenClaw | `~/.openclaw/skills/headless-relay/` (or `<workspace>/skills/`; also scans `~/.agents/skills/`) |
| Nous Research Hermes | `~/.hermes/skills/headless-relay/` (also scans `~/.agents/skills/`) |
| Cursor, ZCode, and other agentskills.io-compatible runtimes | check your agent's skills directory convention; the skill has no platform-specific syntax |

This README describes v3.8.2. See [CHANGELOG.md](CHANGELOG.md) for changes, verification and
limitations, and the [Releases](https://github.com/dorukardahan/headless-relay/releases) page for
published tags.

Example (default branch, including all helper scripts; works whether or not a tag exists):

```bash
git clone --depth 1 https://github.com/dorukardahan/headless-relay.git ~/.claude/skills/headless-relay
```

To pin a release instead, add `--branch <tag>` with a tag listed on the Releases page, for
example `--branch v3.8.1`. **`--branch v3.8.2` needs the v3.8.2 release:** until that tag is
published, the command fails with "Remote branch v3.8.2 not found".

## Requirements

At least one target-model CLI installed and authenticated:

- `codex` (OpenAI Codex CLI) with a ChatGPT plan or API key. Check the account's
  `codex debug models` JSON catalog, not the CLI version. If `gpt-6.3-astra` is absent,
  skip the GPT lane; there is no older-model fallback.
- `opencode` with a Z.ai Coding Plan credential (the headless CLI in `~/.opencode/bin` is
  updated separately from the OpenCode desktop app), and/or the ZCode desktop app (its bundled
  `zcode` command works headlessly after a one-time setup; app 3.14.5 also needs a small
  symlink shim, see `references/cli-reference.md`)
- `kimi` (Kimi Code CLI) with its own Kimi Code device-code OAuth (`kimi login`). This login is
  independent of OpenCode/Z.AI auth. The relay defaults to `kimi-code/k3.1-pro` unless you name
  a model or set `HEADLESS_RELAY_KIMI_MODEL`. [Confirm the native alias](references/cli-reference.md#kimi-k3--kimi-print-mode)
  before use.
  Requires Python 3/POSIX `waitid(WNOWAIT)` and an absolute `HEADLESS_RELAY_ROOT` pointing at the
  whole installed skill directory. **Opt-in agentic lane, not a sandbox:** global MCP/hooks,
  inherited environment, instructions and real-home session/log retention remain active.
  Obtain consent before use; see the Kimi section in `SKILL.md`
- `grok` (xAI Grok Build) with a SuperGrok login (or `XAI_API_KEY`). Note: the skill runs Grok
  under a hermetic `env -i` + empty `HOME` + a clean temp `GROK_HOME` with its tool use locked down — belt-and-suspenders now
  that xAI has open-sourced Grok Build and a source audit found the old whole-repo upload path gone.
  See [SECURITY.md](SECURITY.md)
- `agy` (Google Antigravity CLI, the default Gemini lane) with a Google login.
  Install: download Google's installer from <https://antigravity.google/cli/install.sh>, read it,
  then run it with `bash install.sh`
- `claude` (Claude Code), only usable as a TARGET when the orchestrator is first-party
  Claude Code; see the compliance gate in `SKILL.md`
- Optional: `ffmpeg`, to re-encode clips before a video-understanding run

The skill degrades gracefully: unavailable models are reported and skipped, never silently
substituted.

## Current models on this machine

Example ids in SKILL.md / `references/cli-reference.md` are copy-paste pins, not a live
menu. They go stale. To see what *this* login currently serves:

```bash
sh scripts/print-model-catalog.sh
```

That script reads catalogs only (`codex debug models`, `agy models`, `grok models`). It does
not start a model turn. Do **not** run `codex models` — on the 0.144 series that starts an
interactive session. Grok helpers keep the previously supported 4.6 default; set
`GROK_RELAY_MODEL=grok-4.7` only if this login's `Available models:` block lists that exact id.
If neither 4.7 nor 4.6 is listed, choose an explicitly listed 4.5 or skip Grok.

## Compliance note

Handing off to another provider's model is governed by that provider's terms. The skill embeds
a two-check gate (orchestrator identity, target-provider terms) and a citations file. Read
`references/anthropic-terms.md` before wiring this into a non-Anthropic harness.

## License

MIT, see `LICENSE.txt`. Command behavior was live-verified 2026-07-02 against codex-cli
0.142.5, opencode 1.14.31, claude 2.1.198, and ZCode 3.2.2 (CLI 0.15.0); the Grok lane was
re-verified 2026-07-08 on grok 0.2.91 with grok-4.5, then 2026-07-13 on grok 0.2.99 (two things
that day: the availability check was reworked because `grok models` can print "not authenticated"
on a merely-expired cached token while still listing models in the same output; and a data-egress
wire-test drove the v2.0.0 Grok isolation policy, see [SECURITY.md](SECURITY.md)), then
re-assessed again 2026-07-15 after xAI open-sourced Grok Build — a source audit of the released
code (commit `c68e39f`) found the whole-repo bundle path gone, see [SECURITY.md](SECURITY.md);
the Gemini lane was verified 2026-07-08 on Antigravity agy 1.1.0. A 2026-08-14 refresh: on grok 1.0.3 the
helper flags were confirmed present and one live subscription `grok_relay` call was smoke-verified
(`grok_media`, the API-key branch, and refresh persistence were not live-exercised) — grok-4.6 became
the CLI default 2026-08-12; helpers can pin `grok-4.7` (Grok 4.7, 2026-09-21) only after exact login-catalog verification; the GLM lane re-verified on
GLM-5.3 (`zai-coding-plan/glm-5.3`, launched that day, smoke-verified via opencode); and the Claude lane verified headless with Opus 5
(`claude -p --model claude-opus-5`). v3.1.1 then bounded the seatbelt grant to the credential's own
directory, after seven review rounds (Codex, GPT 5.6 Sol, GLM 5.3) whose findings were each reproduced
locally before being fixed. A 2026-09-21 docs refresh pins current example models:
`gpt-6-astra` (Codex CLI id; replaced by `gpt-6.3-astra` on 2026-12-13),
`zai-coding-plan/glm-5.3` / `zai/glm-5.3` (ZCode recipes no longer default to GLM-5.2),
`grok-4.7` (catalog-gated Grok helper opt-in; launched 2026-09-21),
and `Gemini 3.8 Flash (High)` (live `agy models` on agy 1.1.1). CLIs drift fast, so re-verify
flags when something errors.

2026-12-25 model update (v3.8.2): Anthropic's `claude-opus-5-6` and `claude-sonnet-5-6` (released
2026-12-21) require Claude Code **2.1.354+**. On that version the `opus` alias and most accounts'
default are Opus 5.6. `claude_relay` and `fable_relay` send `xhigh` for any Opus id, 5.6 included.
A generic Claude call names no model and sends no effort: Opus 5.6 then runs at an exported
`CLAUDE_CODE_EFFORT_LEVEL`, at the level you saved for it in Claude Code, or at `medium`.

2026-12-13 correction (v3.6.1): every `codex exec` recipe pins GPT-6.3 Astra
(`gpt-6.3-astra`), including the image recipe. The [0.177.3 release](https://github.com/openai/codex/releases/tag/rust-v0.177.3)
shipped it in the bundled catalog ([openai/codex#67276](https://github.com/openai/codex/pull/67276)).
Even 0.177.1 ran it via the refreshed account catalog. The bundled catalog (0.177.3 onward)
lists a 272K context and `low` effort; a refreshed account catalog listed `medium` on 2026-12-13.
Answer recipes explicitly request `high` unless overridden, so neither default decides the effort.
The Kimi default is now K3.1 Pro because [K3 and K3 256K retire from the Kimi Code Plan](https://www.kimi.com/code/docs/en/kimi-code/models.html)
on 2026-12-18 20:00 UTC+8 (12:00 UTC). Highspeed remains opt-in. Explicit K3 requests are never silently upgraded.

2026-09-24 model update: Anthropic's `claude-opus-5-5` (released 2026-09-22) requires
Claude Code **2.1.280+**. An installed 2.1.260 rejects it with HTTP 400, so do not assume
`--model` means the requested model actually ran: verify `modelUsage` in the CLI's JSON result.
Neither the local Claude Code installation nor subscription auth is changed by this docs update.

2026-11-20 model refresh: Antigravity adds Gemini 4 Hydrogen and Neon (paid Pro/Ultra, `xhigh` effort) and
Carbon (Ultra/Enterprise). The Claude lane notes the Sonnet 5.5, Haiku 5.5 and Fable 5.2 version
gates and the safety-classifier fallback that can swap the served model. Kimi K3.1 Pro is
documented, but the relay default stays `kimi-code/k3` until a K3.1 CLI alias is verified.

v3.5.0 makes the council lanes finish near each other without losing findings. `fable_relay`
runs Fable 5.2 at `high` without `ultrathink` (a benchmark, two real review prompts and the
Artificial Analysis index all show `high` keeping the findings at a fraction of `xhigh`/`max`
time) with a 600 s deadline; `fable_relay_deep` keeps `max` + `ultrathink` for narrow follow-ups.
Claude and Fable calls run under `scripts/relay_run.py`: a deadline that kills the process group
(124), a dollar cap only when the child bills metered credentials (none on a subscription login),
a stream-json heartbeat, a list-price cost estimate per run, and isolation from CLAUDE.md,
settings (including a user-level `language`), hooks and memory without `--bare`. Opus defaults to
`xhigh`, every codex answer recipe passes `high` reasoning explicitly (GPT otherwise runs at
`low`), and every agy recipe uses Gemini 4 Neon (High). `lane_run` and `glm_answer` bring the
deadline and the empty-output rule to the other lanes, with one OpenCode-to-ZCode GLM fallback
that runs ZCode in `plan` mode, never yolo.

2026-11-25 model refresh (v3.4.0): the GLM lane pins `zai-coding-plan/glm-5.4` (Z.ai's first
Loop Transformer, launched 2026-11-23, Coding Plan only for now), and the Gemini lane moves to
`Gemini 4 Hydrogen (High)` because Gemini 4 Argon and Gemini 3.8 Flash leave Antigravity on
2026-11-30. Hydrogen passed the video and image checks on agy 1.5.17. Since agy 1.5.16, every
Gemini run also loads the skills in `~/.agents/skills`, so their names and descriptions travel
with the prompt.

v3.3.0 also re-verifies the Gemini lane on agy 1.5.13. Since agy 1.5.7 a headless `agy -p` run
starts in Auto mode and edits workspace files without asking, so every answer-only Gemini example
now passes `--settings "$AGY_RO"` (deny rules for file writes, shell commands, URL fetches and MCP
tools; file reads still work), and `watch_clip` no longer uses `--mode plan`.

2026-10-09 update: a live test of video understanding on the same phone clips. Gemini 3.8 Flash
through `agy` watched them (about one frame per second plus a speech transcript); GLM-5.3-Flash
saw frames but no speech, and only through the Coding Plan API's `video_url` part, because
`opencode` 1.18.35 (its provider rejects video parts, and `run` exits 0 with empty output) and
`zcode` 0.16.9 (`--attach` forwards an empty placeholder) cannot pass the clip; Grok 4.7 on grok
1.0.50 cannot read video at all. Two CLI fixes were recorded: the OpenCode desktop app does not
update the headless CLI (an old CLI was killed at launch by macOS, which looked like a hang), and
ZCode app 3.14.5 needs a small symlink shim before its bundled CLI finds its provider config.
