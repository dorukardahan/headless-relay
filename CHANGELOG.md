# Changelog

## [Unreleased]

## [3.8.2] - 2026-12-25

Claude Opus 5.6 and Sonnet 5.6 (released 2026-12-21). The helpers do not change: they already send `xhigh` for any model id that contains `opus`.

### Changed

- Minimum Claude Code versions: `claude-opus-5-6` and `claude-sonnet-5-6` need 2.1.354+. The `opus` and `sonnet` aliases now resolve to them on the Anthropic API.
- The served-model probe, the examples and the offline tests use `claude-opus-5-6`. One test case keeps `claude-opus-5-5` at `xhigh`.
- "Effort per lane" explains the Opus 5.6 default. `xhigh` stays: 62.1 against 61.2 at `high` on Artificial Analysis Intelligence Index v5.1.1, for 9.1 against 6.0 minutes per task. These figures are from a newer index version than the table, so they have their own.
- SKILL.md says what a generic Claude call does on Opus 5.6: no effort is sent, so an exported `CLAUDE_CODE_EFFORT_LEVEL` applies, then the level saved for that model, then `medium`. Claude Code 2.1.354 does not carry over a level saved for Opus 5.5.
- The safety-classifier fallback list is now a table with Opus 5.6, Sonnet 5.6 and the cryptanalysis and LLM-research categories.
- When to stay on `claude-opus-5-5`: Enterprise plans where an admin has not allowed the 5.6 models, and zero data retention.

### Fixed

- `references/cli-reference.md` said `fable_relay` sends `max`. Since 3.5.0 it sends `high`, and `max` only in deep mode.

### Verification

- Live on 2026-12-25 (macOS, Claude Code 2.1.358, subscription login): the documented probe confirmed `claude-opus-5-6` in `modelUsage`. `claude_relay` with that id answered a 26 KB review prompt at `xhigh` in 68 s with 8,628 output tokens, inside the 600 s deadline. One run.

## [3.8.1] - 2026-12-23

### Fixed

- Every agy recipe names its model by id (`gemini-4-neon-high`, fallback `gemini-4-hydrogen-high`). agy 1.6.3 dropped the "4" from the Gemini 4 display strings, so `--model "Gemini 4 Neon (High)"` failed before the run with `is not recognized as a known model`. That broke `watch_clip`, `agy_image` and the `agy_answer` examples; `gemini_answer` and the batch recipe already used the id.
- `watch_clip` and the agy batch sketch run from a clean home (`agy_home`, the folder `gemini_answer` already uses). With your own home, Gemini could first open a video skill in `~/.agents/skills`; that read is outside the workspace, agy refuses it, and the run ended with no answer. On agy 1.6.3 this happened in 7 of 13 test runs; from the clean home, with the clip named in the prompt, 7 of 7 runs answered. `agy_home` stops with exit 5 when that home has no login, because a headless agy that is not signed in opens a Google sign-in window in the browser. Both recipes now need agy 1.6.0 or later (`--no-server`).
- `regression-agy-readonly.sh` fails when an agy recipe names its model by display string, or when `watch_clip` or the batch sketch does not use `agy_home`.

## [3.8.0] - 2026-12-22

A second opinion now sees your brief and nothing else of yours. Before this, GPT, GLM and Gemini also got your global rules, skills and MCP tools with every call, and the rules changed their answers.

### Added

- `scripts/opinion.py` and the helpers `gpt_answer` and `gemini_answer`: the CLI runs from a clean home under `~/.headless-relay` (`HEADLESS_RELAY_HOME`) and an empty temp directory, with file, shell and MCP tools off and the brief on stdin. The directories are created on first use.
- The existing login is used. The clean `CODEX_HOME` links to your `auth.json` (one clean home per Codex setup), OpenCode's login is in a directory that is not replaced, and on macOS agy's login is in the Keychain. A lane without a login runs nothing, prints the command to sign in and returns 5.
- Windows: `scripts/relay_run.py` runs natively, with a job object in place of the process group. This covers `gpt_answer`, `glm_answer`, `gemini_answer`, `claude_relay`, `fable_relay` and `lane_run` from Git Bash, and `opinion.py` from PowerShell. `HEADLESS_RELAY_PYTHON` names the interpreter (for example `py`).
- `HEADLESS_RELAY_CLAUDE_ISOLATE=1` also works with `claude_relay` (still off by default there).
- CI (`.github/workflows/test.yml`) runs the offline tests on Linux, macOS and Windows.
- SKILL.md: "Second opinion or delegated work" says which call to use and what a brief must carry.

### Changed

- `glm_answer` runs OpenCode from the clean home. If your Z.ai key or `HEADLESS_RELAY_GLM_MODEL` is defined in your own OpenCode config, set `HEADLESS_RELAY_GLM_ISOLATE=0`.
- The consensus recipe and the Party Mode table use `gpt_answer` and `gemini_answer`.

### Verification and limits

- Live on 2026-12-22 (macOS; codex-cli 0.177.4, opencode 1.19.5, agy 1.6.1), called from a repo whose `AGENTS.md` says "Answer in Spanish" and asks for a marker line. With the plain CLI calls Gemini answered an English question in Spanish, and GPT and GLM added the marker. With the new helpers all three answered in English without it and reported no rule file and no MCP server. GPT and Gemini could not read a file named in the prompt.
- Windows and Linux: stub CLIs in CI only, no live model call. Whether agy finds its login from a clean home there is not verified; if it does not, `gemini_answer` prints the login command.
- This separates configuration. It is not an OS sandbox.
- Kimi is unchanged: its global `AGENTS.md`, MCP servers and hooks stay active.

## [3.7.0] - 2026-12-22

For people with more than one Claude Code setup: a Claude lane runs in the setup of the session that called it.

### Added

- The `claude_relay` / `fable_relay` accounting line shows `config_dir=<path>` when `CLAUDE_CONFIG_DIR` is set (home as `~`), and the JSON receipt has `config_dir` (`null` for the default setup).
- SKILL.md documents the rule: the child uses the caller's config directory, so its login, limits and session history. It also shows how to pick another setup on purpose, and has a troubleshooting row.
- `scripts/test-claude-target.py` wraps `claude` in a shell function that resets `CLAUDE_CONFIG_DIR` and checks both helpers under sh, bash and zsh. The bare call in the same shell does lose the setup, which the test uses as its control.

### Changed

- `references/role-routing.md` routes the Claude lane through `claude_relay`. It showed a bare `claude -p`, which such a shell function sends to another setup.

### Unchanged

- The helpers already started the `claude` binary directly and passed the environment on, so their behavior does not change. `fable_relay` isolation still skips CLAUDE.md, settings and memory by default.

### Verification and limits

- Offline: all nine `scripts/regression-*.sh` pass; the 27 new same-setup cases run under sh, bash and zsh, and dropping `CLAUDE_CONFIG_DIR` in either helper fails them. `scripts/test-grok-runtime.sh` was not run, because the Grok helpers did not change.
- Live on 2026-12-22 (macOS, Claude Code 2.1.352, two setups on different accounts, zsh with a `claude` function that unsets `CLAUDE_CONFIG_DIR`): from a session in the second setup, `claude_relay` and `fable_relay` wrote their session to that setup, and `claude_relay` with the variable unset wrote to the default one. A bare `claude -p` from the same shell went to the default setup.

## [3.6.1] - 2026-12-13

### Fixed

- Use `kimi_aliases` in the Kimi preflight: `aliases` is a special associative array in zsh and could make even a successful lookup fail.
- Removed the incorrect codex-cli 0.177.4 minimum. Require `gpt-6.3-astra` in the account's `codex debug models` JSON catalog, not a particular CLI version. Skip the GPT lane if absent; never substitute an older model.
- [openai/codex#67276](https://github.com/openai/codex/pull/67276) added Astra to `codex-rs/models-manager/models.json`. It is absent at `rust-v0.177.0` and `rust-v0.177.1`, present at `rust-v0.177.3` and `rust-v0.177.4`. The [0.177.3 release notes](https://github.com/openai/codex/releases/tag/rust-v0.177.3) announce it; 0.177.4 did not change the catalog.
- On 2026-12-13 (macOS, Homebrew codex-cli 0.177.1, ChatGPT login), `codex debug models --bundled` lacked Astra but the refreshed account catalog listed it first. A read-only `codex exec` pinned to Astra with explicit `low` effort returned `RELAY_OK` (exit 0). That account catalog listed `medium`, while the 0.177.3 and 0.177.4 bundles list `low`. The run did not test default precedence. Answer recipes explicitly request `high` unless overridden.

### Changed

- Default to `kimi-code/k3.1-pro` unless a model is named or `HEADLESS_RELAY_KIMI_MODEL` is set. [Moonshot retires K3 and K3 256K from the Kimi Code Plan](https://www.kimi.com/code/docs/en/kimi-code/models.html) on 2026-12-18 20:00 UTC+8 (12:00 UTC). Never silently upgrade an explicit K3 request.

### Added

- Native Kimi K3.1 Pro and optional K3.1 Pro Highspeed recipes. Offline tests cover argument forwarding, not plan access.
- Headless Kimi preflight checks only configured model alias keys, without exposing provider settings. Skip on failure or a missing exact alias; `/model` remains a human option.

## [3.6.0] - 2026-12-13

The GPT lane now uses one model: GPT-6.3 Astra (`gpt-6.3-astra`, released 2026-12-11).

### Changed

- Every `codex exec` recipe pins `-c model="gpt-6.3-astra"`: the answer, stdin and Party Mode recipes, Scenario D (sandboxed and network-profile runs), `codex exec review`, the image recipe and the role-routing alias (`-m gpt-6.3-astra`). Before this, the answer recipes used whatever model `~/.codex/config.toml` selected, and the image recipe pinned `gpt-5.6-sol`.
- GPT preflight: codex-cli 0.177.4 or newer, and `gpt-6.3-astra` must be in the account's `codex debug models` catalog. If it is not, the GPT lane is skipped. The old fallback ladder (6.2 Sol/Astra, then older 6.x ids, then `gpt-5.6-sol`) is removed, together with the other GPT model notes in SKILL.md, README and `references/`.
- Effort table: GPT-6.3 Astra Xhigh (62, $2.74 per task) and Max (64, $6.13) from the Artificial Analysis free endpoint, read 2026-12-13. It has no High row and no end-to-end response times yet. The default stays `high`.
- `references/cli-reference.md`: a new GPT-6.3 Astra note covering CLI version, account rollout, the 272K Codex context, `low` default effort and the new `persistent` effort, which can run for hours and must not be used in a relay with a deadline.
- `scripts/regression-model-pins.sh` fails when a code line starting `codex exec` (other than `resume`) lacks the `gpt-6.3-astra` pin, or when SKILL.md, a reference or a script names any other GPT model id.

### Verification and limits

- codex-cli 0.177.4 (installed in a temporary prefix, Linux): `codex debug models` lists `gpt-6.3-astra` first, with a 272K context, `low` default and efforts `low` to `ultra` plus `persistent`. The 0.177.0 bundled catalog does not list it.
- Live-verified 2026-12-13 on codex-cli 0.177.4 (Linux, ChatGPT login): the account's `codex debug models` lists `gpt-6.3-astra`; `codex exec` answered on it at `high` and `xhigh`, and the run header named `model: gpt-6.3-astra`. The image recipe made a 1254×1254 PNG with `image_gen` at `max`.
- Image recipe: it now passes `--skip-git-repo-check`, because in an output dir that is not a git repo the run stopped at once with "Not inside a trusted directory". `references/cli-reference.md` notes that on a Linux host without unprivileged user namespaces the sandboxed copy into the output dir fails, and the file stays in `$CODEX_HOME/generated_images/`.

## [3.5.1] - 2026-12-11

Documentation only; no helper, recipe or default changed.

### Changed

- README and `references/cli-reference.md`: the Antigravity install hint no longer shows a pipe-to-shell one-liner. It says to download Google's installer, read it, then run it. The old line matched the pipe-to-shell pattern of skill-content scanners: on an OpenClaw host the daily ClawHub IOC scan had ended with findings every day since the skill was installed there, and those two lines were its only hits. Nothing else in the tree matches that scan's pattern list (checked with the scan's own patterns).
- README: the pinned-clone example names `v3.5.0`, and the note about a tag that is not published yet now refers to `v3.5.1`.

## [3.5.0] - 2026-12-04

Council-sized lanes. In a five-model council on a 25 KB review prompt the Fable lane, then at `max` effort with `ultrathink`, ran 33 minutes, produced 216K output tokens and an estimated $9.73 while the other lanes finished in under 6 minutes; a first attempt hit the caller's 20-minute deadline with no answer, its JSON output stayed empty until the end, and it answered in another language than the prompt's. OpenCode's GLM lane exited 0 with empty output after 5.5 minutes. The `max` answer did hold one valid finding the others missed, so deep mode stays, behind an explicit switch.

### Changed

- `fable_relay` defaults to council mode: `--effort high`, no `ultrathink`, a 600 s deadline (`HEADLESS_RELAY_FABLE_TIMEOUT`). Evidence: a benchmark (Claude Code 2.1.325, one 7.4 KB review prompt with six planted defects, two of them cross-reference defects, `--tools ""`, 900 s deadline, $4 cap per run): `high` 57 s / 5,265 output tokens / est. $0.22 / 6 of 6; `xhigh` 82 s / 8,335 / $0.39 / 6 of 6; `xhigh` + `ultrathink` 207 s / 20,647 / $0.83 / 6 of 6; `max` + `ultrathink` 239 s / 24,873 / $1.05 / 6 of 6; no false positives; every run served `claude-fable-5-2`. On two real 11-12 KB code-review prompts `high` took 119 s and 97 s against 543 s and 386 s for `xhigh`, with the same key findings. The Artificial Analysis Intelligence Index v5 (free v2 endpoint, read 2026-12-03) scores Fable 5.2 `high` and `xhigh` both 62 (40 s vs 94 s median response). `ultrathink` did not raise recall, so council mode leaves it out and warns when a prompt contains it. `HEADLESS_RELAY_FABLE_EFFORT=xhigh` is the documented opt-in for long prompts.
- Effort defaults per council lane, with an "Effort per lane" table in SKILL.md: `fable_relay` is model-aware (`high` for Fable, `xhigh` for an Opus `HEADLESS_RELAY_FABLE_MODEL`); `claude_relay` sends `xhigh` for an Opus `HEADLESS_RELAY_CLAUDE_MODEL` and no effort with native model selection (`HEADLESS_RELAY_CLAUDE_EFFORT` overrides both); every codex answer and council recipe passes `-c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"`, because codex-cli 0.167.2's model cache lists `low` as the default for `gpt-6.2-astra` and `gpt-6.2-sol`; GLM stays at `--variant max`.
- Every agy recipe (answer, council, `watch_clip`, `agy_image`, the parallel batch sketch) defaults to `"Gemini 4 Neon (High)"` / `gemini-4-neon-high`; Hydrogen stays documented as the fallback. Since 2026-12-02 the video lane (`watch_clip`, Scenario I) already used Neon: on agy 1.5.21 (macOS) Neon read both on-screen lines and the two spoken sentences of a 4.5 s test clip word for word, with times, in 24 s. Hydrogen was the default from 2026-11-25 to 2026-12-02. One Neon run each on 2026-12-03 (agy 1.5.23, macOS): `agy_image` exited 0 in 41 s and saved a 199 KB JPEG matching the prompt; the reworked batch sketch got 3 of 3 clips right (on-screen text and speech word for word) in 33 s with three lanes.
- `claude_relay` and `fable_relay` run under the new `scripts/relay_run.py` (so they need `HEADLESS_RELAY_ROOT`): Claude leads its own process group and the deadline (`HEADLESS_RELAY_CLAUDE_TIMEOUT`, default 600 s) kills the whole group and returns 124; exit 0 with an empty answer returns 3; the caller's `--output-format` (text, json, stream-json) is still honoured. The deadline also holds while a lane keeps stdout busy: the runner checks its time limit on every read, not only when the pipe is idle (review finding: a stub that kept stdout full with valid stream-json events ran past a 1 s deadline to the 64 MiB capture limit and returned 1).
- Budget caps follow billing. Claude Code's dollar figure is a local list-price estimate, and for Pro, Max and Ultra "the session cost figure isn't relevant for billing purposes" (code.claude.com/docs/en/costs). So there is no default cap on a subscription login, and a default `--max-budget-usd` (Claude $5, Fable council $2, deep $5) only when the child bills metered credentials (`ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`/`_VERTEX`/`_FOUNDRY`, per the authentication precedence in code.claude.com/docs/en/authentication, or `HEADLESS_RELAY_CLAUDE_BILLING=api` for an `apiKeyHelper`). `HEADLESS_RELAY_CLAUDE_BUDGET_USD`, `HEADLESS_RELAY_FABLE_BUDGET_USD` and `HEADLESS_RELAY_FABLE_DEEP_BUDGET_USD` always apply (`0`/`none` = off). A stop on the cap is reported on stderr and returns 4. SKILL.md tells users whose `/model` picker shows "Requires usage credits" on the Fable row to set a Fable budget, because `claude -p` bills usage credits without the consent prompt (code.claude.com/docs/en/model-config).
- Every Claude and Fable run prints one accounting line on stderr (served model from `modelUsage`, duration, output tokens, `est_cost_usd` labelled as a list-price estimate, stop reason), plus a JSON receipt when `HEADLESS_RELAY_RECEIPT` is set, and a heartbeat every `HEADLESS_RELAY_HEARTBEAT` seconds (default 30) built from the `thinking_tokens` stream events, so a thinking lane can be told from a stuck one.
- `fable_relay` adds `--setting-sources ""` and `--safe-mode` by default (`HEADLESS_RELAY_CLAUDE_ISOLATE=0` turns this off). On Claude Code 2.1.325 (Linux, project/local settings) `--setting-sources ""` alone kept out CLAUDE.md, `language` and hooks but not auto-memory; `--safe-mode` alone kept out CLAUDE.md, hooks and auto-memory but still applied `language`; together they kept out all four, and subscription OAuth kept working. On macOS with Claude Code 2.1.335 the isolated helper also kept out a user-level `language` key, which made the non-isolated run answer an English prompt in another language. `--bare` is documented as unusable for subscription logins. The RePrompter rules pin the answer language in the prompt.
- ZCode answer recipes pass `--mode plan`: `zcode --prompt` defaults to yolo, which auto-approves tools.
- Batch sketch ("Batch jobs: parallel agy lanes"): on agy 1.5.23 with Neon the old layout (`--add-dir items/NN` from the batch root, a prompt that did not name the file) made every lane answer that it could not find the clip, and the runner published those refusals and listed them in `index.txt`. The sketch now keeps one `clip.mp4` per item folder, reads `prompt.md` before any `cd`, runs agy from the item folder with `--add-dir "$PWD"` and a prompt that names `clip.mp4` (the `watch_clip` pattern), and publishes `out/NN.md` only when the answer's first non-empty line is `WATCHED clip.mp4`; anything else returns 5, is retried once and is not published. It also fixes three lane races found by the new offline test: an item that failed was retried by every other lane of the same launch (now a `failed/NN` marker per launch), the output check ran before the claim (now re-checked under it), and two lanes could both take over a dead claim (now under a second `mkdir locks/NN.take`). One run of the sketch as shipped (2026-12-04, agy 1.5.23, Neon, macOS, the example `prompt.md`, `LANES=5`): three real 3 s clips plus one item whose `clip.mp4` was a text file. After 38 s the three real clips were published, each with the first line `WATCHED clip.mp4` and correct text and speech; the fake item was tried twice and not published, `failed/04` held the launch PID, and `locks/` and `inflight/` were empty.
- Batch sketch on macOS: `setsid` is Linux-only, so the sketch gives a `python3` detach (fork, `setsid`, exec) next to the Linux line. macOS `/bin/bash` 3.2 has no `$BASHPID` (it expands to an empty string), so a lane recorded an empty PID and a crashed lane's claim was never reclaimed; the lane PID now comes from a child's `$PPID`, which works on bash 3.2 and later (tested offline under bash 3.2.57 and 5.2). One run on macOS (2026-12-04, agy 1.5.23, `/bin/bash` 3.2.57, the sketch as shipped): after the `python3` detach line the runner had parent PID 1 and its own process group and outlived the launching shell.
- `relay_run.py` warns once on stderr when `ANTHROPIC_BASE_URL` points at a host other than `api.anthropic.com`, names only the host (never the rest of the URL), and adds `via=<host>` to the accounting line and `base_url_host` to the receipt. On macOS with Claude Code 2.1.335, `claude -p --model claude-fable-5-2` behind an Anthropic-compatible third-party endpoint (Z.ai's) was answered by that endpoint (the answer said it was GLM) while `modelUsage` listed `claude-fable-5-2`, so the docs now say that `served=` echoes the requested id and cannot prove the provider. The model's own answer is no proof either: in a later run behind a third-party endpoint the answer claimed to be Claude Fable 5.2, trained by Anthropic. `HEADLESS_RELAY_CLAUDE_REQUIRE_ANTHROPIC=1` refuses such a run (exit 2); refusal is opt-in because LLM gateways and proxies set `ANTHROPIC_BASE_URL` legitimately. One run against a real gateway (2026-12-04, Claude Code 2.1.335, macOS, `fable_relay` through Z.ai's Anthropic-compatible endpoint): the warning named only `api.z.ai` and the accounting line showed `via=api.z.ai`; with a URL carrying `user:password@` and `?token=`, the refusal exited 2 before any model call and printed only the host, and the warning without the refusal also printed only the host.
- `claude_relay`: when the caller passes `--effort`, the helper now unsets `CLAUDE_CODE_EFFORT_LEVEL` for that call, because the variable outranks the flag and a parent shell's value used to beat the caller.
- The network-proxy PR review recipe and `codex exec review --uncommitted` pass `-c model_reasoning_effort="${HEADLESS_RELAY_GPT_EFFORT:-high}"` too (`codex exec review` accepts `-c`, checked with `--help` on codex-cli 0.171.0).
- README: the install example clones the default branch, which works before any tag exists; pinning `--branch v3.5.0` is documented as needing the v3.5.0 release.
- Party Mode example: GLM and Fable start first, every lane goes through a bounded helper and writes a status file, and the Gemini example deadline is 600 s.

### Added

- `fable_relay_deep` (or `HEADLESS_RELAY_FABLE_EFFORT=max`): `max` effort with `ultrathink` on the first line, 1200 s (`HEADLESS_RELAY_FABLE_DEEP_TIMEOUT`), documented for narrow follow-ups after the fast council (only the disputed or uncovered claims, under about 5 KB); it warns on larger prompts.
- `lane_run SECS [--stdin FILE] CMD...`: the same deadline and empty-output rule for any other one-shot lane.
- `glm_answer PROMPT-FILE`: GLM through `opencode run`, with one fallback to `zcode --mode plan --prompt` (never yolo, from a fresh empty non-git temp directory that is removed afterwards) when OpenCode fails or answers empty. The fallback answers on GLM-5.3 (ZCode 3.14.5) and says so on stderr. Checked on macOS with the real CLIs before the `--mode plan` change: OpenCode answered in 5.7 s; with a broken model OpenCode failed in 1.1 s and the ZCode fallback answered in 8.0 s. The `--mode plan` fallback itself is not yet live-verified.
- `references/party-mode.md`: per-lane deadlines with observed times, slowest lanes first, exit 0 with empty output is a failure, a timed-out lane is reported as "no answer" with its cost, and tools-off lanes answer in text only (an "I ran it and got X" claim from a tools-off lane is unverified).
- `scripts/test-agy-batch.py` / `scripts/regression-agy-batch.sh`: offline test of the batch sketch with a stub `agy_run` under every bash it is given (`HEADLESS_RELAY_TEST_SHELLS` adds e.g. a bash 3.2 build), covering the item-folder run, the `WATCHED` check, retries, claims and the lane PID, with negative mutations.
- `scripts/test-agy-batch.py` and `scripts/test-lane-run.py` compare resolved temp paths. On macOS `mkdtemp()` returns `/var/folders/...` while the stub records `$PWD` as `/private/var/folders/...` (`/var` is a symlink), so the agy batch test failed 13 item-folder checks there with every mutation check still passing.
- `scripts/test-lane-run.py` / `scripts/regression-lane-run.sh`; `scripts/test-fable-target.py` and `scripts/test-claude-target.py` cover the deadline (grandchild killed, 124; still 124 while stdout stays busy), the budget-cap stop, the billing-aware caps, the two modes, the model-aware Opus default, the `ANTHROPIC_BASE_URL` warning and opt-in refusal, the caller's `--effort` beating a parent `CLAUDE_CODE_EFFORT_LEVEL`, and new mutations; `scripts/regression-agy-readonly.sh` checks the Neon defaults; `scripts/regression-model-pins.sh` checks the explicit GPT effort in every codex answer recipe, multi-line calls included.

### Documentation

- `references/cli-reference.md`: `--max-budget-usd` is checked after each model turn against a list-price estimate, so a tools-off relay overshoots it and its JSON `result` is empty (2.1.325: a $0.0012 cap ended at an estimated $0.0056); the stream-json events the runner relies on; what `--setting-sources`, `--safe-mode` and `--bare` keep out of a child; the Neon notes; the GPT-6.2 low default on codex-cli 0.167.2.

## [3.4.0] - 2026-11-25

Model refresh for GLM-5.4 and the Gemini 4 line, ahead of Gemini 4 Argon and Gemini 3.8 Flash leaving Antigravity.

### Changed

- GLM lane: every OpenCode example now pins `zai-coding-plan/glm-5.4`. GLM-5.4 (2026-11-23) is Z.ai's first Loop Transformer, Coding-Plan-only for now (the Model API follows after Z.ai's safety review), with text, image, video and file input, 1M context and up to 128K output. Z.ai warns it can run very long thinking loops, so give it a generous deadline. Live-verified 2026-11-25 on OpenCode 1.19.5: `opencode models zai-coding-plan` lists `glm-5.4` and `opencode run -m zai-coding-plan/glm-5.4 --variant max` answered.
- Gemini lane: the answer, Party Mode, batch, `watch_clip` and `agy_image` recipes move from `Gemini 3.8 Flash (High)` / `gemini-4-argon-high` to `Gemini 4 Hydrogen (High)` / `gemini-4-hydrogen-high`. Per 9to5Google (2026-11-23), Argon and 3.8 Flash leave Antigravity on 2026-11-30. Live-verified 2026-11-25 on agy 1.5.17: on a 4 s test clip Hydrogen read the on-screen text and the speech correctly in 21 s (Neon 34 s, 3.8 Flash 51 s, Carbon 216 s, all correct), and `agy_image` saved the requested image with Hydrogen in 48 s; Neon returned no `SAVED:` path in one image run.
- `scripts/regression-agy-readonly.sh` checks the consensus and batch examples for the Hydrogen pins.

### Documentation and safety

- agy 1.5.16+ loads user-global skills from `~/.agents/skills` (often the Codex skill home) as well as `~/.gemini/skills` in every run, headless included. Verified on 1.5.17 from an empty workspace, also with `--disable-slash-commands`; there is no documented switch to turn it off and a temporary `HOME` loses the sign-in. SKILL.md and the CLI reference now say that skill names and descriptions are sent with every Gemini relay call.
- `AGY_RO` re-checked on agy 1.5.17: a request to create a file, append to one and run `touch` changed nothing.
- ZCode lane: CLI 0.16.9 (app 3.14.5) still answers on GLM-5.3 even with `ZCODE_MODEL=zai/glm-5.4` and a `glm-5.4` config entry, so the ZCode recipes keep `zai/glm-5.3` until the app is updated; use OpenCode for GLM-5.4.
- Gemini model table: Carbon reached paid AI Pro on 2026-11-23 (per 9to5Google), Hydrogen is the default lane, and the `--model` / `--effort` examples use Hydrogen ids.

## [3.3.0] - 2026-11-20

This minor release includes the accumulated changes since v3.2.0.

### Added

- Fable 5.2 lane: the new `fable_relay PROMPT-FILE` helper sends every Claude Fable 5.2 handoff as `claude-fable-5-2` at `max` effort (Fable 5.2 defaults to `medium`) and makes sure the prompt starts with the `ultrathink` keyword. It also sets `CLAUDE_CODE_EFFORT_LEVEL` for the child, because that variable outranks `--effort`. Prompts for this lane are always built with RePrompter first (`references/reprompter-relay.md`). Live-verified on Claude Code 2.1.322: a print-mode prompt containing `ultrathink` gets an `ultrathink_effort` attachment in its transcript, and the same prompt without it does not. `scripts/test-fable-target.py` covers the helper offline. The lane section warns that on plans where Fable bills to usage credits, `claude -p` bills without the consent prompt an interactive session shows.
- `references/role-routing.md`: a generic, configurable template for routing roles (coding, judgment, exploration, review, swarm) to lanes, with a primary/fallback/third table, example invocations for the Codex, Claude, GLM (as a custom target) and Gemini lanes, the rule that reviewers and judges must come from a different provider family than the writer, and a general fallback order. Linked from the SKILL.md reference table.

### Changed

- Gemini lane for agy 1.5.x: since agy 1.5.7 a headless `agy -p` run starts in Auto mode, which edits workspace files without asking. A new `AGY_RO` settings value (deny rules for `write_file(*)`, `command(*)`, `execute_url(*)` and `mcp(*)`) is passed by every answer-only Gemini example: `agy_answer` puts it before the caller's arguments and refuses (exit 2) a caller's `--settings` (a second `--settings` replaces the first), `--mode` (plan mode returns a plan, not an answer), `--output-format` (the empty-answer check needs text) and a bare `--`; option values such as the prompt are skipped by that check. `scripts/regression-agy-readonly.sh` checks this offline with a stub `agy`. The Party Mode Gemini lane, the parallel agy batch and `watch_clip` pass it too. `watch_clip` drops `--mode plan`, which on agy 1.5.13 ended its prompt empty. `agy_image` is unchanged, because its subagent writes the image in a temp folder.

### Fixed

- Kimi relay on macOS: every run ended with `kimi-relay: refusing: [Errno 3] No such process`, which also hid Kimi's real exit status. macOS answers `getpgid` with ESRCH for an exited-but-unreaped leader and `killpg` with EPERM when that zombie is the only member left; the old code treated both as ownership loss. The relay now proves ownership with `waitid(P_PID, WNOWAIT)`, which only succeeds for its own unreaped child, and accepts EPERM only when `ps` shows no live member in the group. A live member it cannot signal still refuses.

### Documentation and safety

- Model refresh (2026-11-20). Helper defaults and runnable examples are unchanged; only the model notes and preflight guidance move.
  - Codex: `gpt-6.2-astra` and `gpt-6.2-sol` (released 2026-11-17) are documented as the newest catalog-gated ids. Codex added them in codex-cli 0.169.1. In the 0.171.0 bundled catalog both default to `low` effort, and the Codex context is 500K for 6.2 Sol and 272K for 6.2 Astra. In the API the 6.2 models do not accept `none` effort. GPT-6.1 Sol/Terra are listed too. Live-verified 2026-11-20 on codex-cli 0.171.0 (Linux, ChatGPT login): `codex debug models` lists both ids (6.2 Sol 500K, 6.2 Astra 272K, both `low`), and `codex exec` answered on each at `high` and `xhigh` effort.
  - Antigravity: Gemini 4 Carbon (Ultra/Enterprise), Hydrogen and Neon (paid Pro/Ultra, `low|medium|high|xhigh`). Neon and Hydrogen answered one-shot print probes on agy 1.5.13 (an earlier draft of this entry said 1.2.7, which was wrong); agy's JSON has no served-model field. The media recipes keep the tested Gemini 3.8 Flash pin.
  - Claude: minimum Claude Code versions for Sonnet 5.5 (2.1.284), Haiku 5.5 (2.1.293) and Fable 5.2 (2.1.321), and the safety-classifier fallback that can serve a flagged request on Opus 4.8, Opus 5 or Sonnet 5. The Fable lane says to report the model `modelUsage` names.
  - Kimi: K3.1 Pro (2026-10-23) and the remapped `kimi-for-coding` aliases are documented. The default stays `kimi-code/k3`, because the CLI docs publish no K3.1 alias and a mistyped id falls back to K2.8 Preview without thinking.
  - GLM: GLM-5.3 is still the newest Coding Plan flagship; `glm-5.2`/`glm-5.1` requests are routed to 5.3.
- Codex Scenario D: a new note for runs that read untrusted text with the network on. Verified on codex-cli 0.167.2 (macOS) with a canary file:
  - `--sandbox workspace-write` replaces the `default_permissions` profile from `config.toml`, so a `.env` file and a shell rc file that the profile denied became readable.
  - Under a profile, `sandbox_workspace_write.network_access` has no effect. The profile's own `network.enabled` opens the network.
  - The profile's domain allowlist is enforced only with `--enable network_proxy`.

  Scenario D now shows a profile that denies key files and allows only GitHub hosts. It runs with `-c approval_policy="never"`, so an auto-reviewer cannot re-run a blocked command outside the sandbox. The example profile was tested as written: `.env` and `~/.zshrc` were denied, `gh` worked, and example.com was blocked. The troubleshooting row and `references/cli-reference.md` point to it.
- Fable 5.2 lane: the prompt-only example now adds `--strict-mcp-config`. On Claude Code 2.1.322, a `--tools ""` child still listed 33 MCP tools from the user config, including a memory store's delete and import tools. With `--strict-mcp-config` it had none.
- Claude lane: the `--model` full-name example is now `claude-fable-5-2` (Fable 5.2), replacing `claude-fable-5-1`. Live-verified 2026-11-12: `claude -p --model claude-fable-5-2 --effort max` answered, and `modelUsage` named that model.
- Kimi preflight: the archived Python `kimi-cli` prints `kimi, version 1.x` and fails this lane with `Output format is only supported for print UI`; the Kimi Code CLI prints a bare version.
- Kimi's free Adagio plan has no Kimi Code access, so native OAuth needs a paid membership; the metered Open Platform API key is the other login.
- Kimi `auto` permissions are the "Never Ask" mode: sensitive-file access and dangerous commands are approved without asking. Only static deny rules still apply.
- Gemini lane refreshed for agy 1.3.4 (live-verified 2026-10-13). Print mode now auto-denies tools (shell, file write, URL read, MCP), but the run still exits 0 with an empty answer, so the examples and the `watch_clip` recipe now treat empty output as a failure. JSON output (`--output-format json`, with `denied_actions`), stdin prompts, the `0s` default `--print-timeout` and the `--effort` rule (base model id only) are documented.
- The model menu is per account: 3.7/3.6 Flash and 3.1 Pro are gone from a personal account, and Gemini 4 Argon (announced 2026-10-13) is for Google AI Ultra and eligible Gemini Enterprise subscriptions only. On an Ultra account, `agy models` lists `gemini-4-argon-high|medium|low`; Argon takes `--effort low|medium|high` only, and 3.1 Pro is missing there too.
- Scenario I adds Gemini 4 Argon as a video lane: in one test it timed speech by sentence, but it also invented on-screen names, so on-screen text needs a frame check.
- The documented agy deadline did not work. agy is a Go binary and Go programs ignore SIGALRM, so `perl -e 'alarm …; exec agy …'` let a run with a 3 s alarm finish after 60 s with exit 0, and agy's own `--print-timeout` returns partial output with exit 0. The new `agy_run SECS …` helper (python3 3.9+) runs agy in a process group led by a small keeper process and, at the deadline, on Ctrl+C, or when agy exits and leaves a child behind, sends the group TERM, then KILL, and exits 124 (130 on an interrupt), so no child process keeps the output pipe open. The keeper is reaped last, so the group id is never signalled after it could be reused; this needs no `waitid`, which the macOS system Python 3.9 lacks. Like the Kimi relay, it resets an inherited ignored SIGCHLD, measures time with a monotonic clock and runs the system `ps` (found on `os.defpath`, not the caller's PATH); if `ps` cannot run or exits nonzero, it still sends the group TERM and KILL; its signal handlers are installed before any child exists; a signal that arrives during that cleanup still makes it exit 130; the baseline, long-prompt and Party Mode Gemini commands, `agy_image` and `watch_clip` now use it (review follow-up: the baseline command had no deadline at all).
- Party Mode: the Gemini lane now writes `/tmp/ans-gemini.status` (0, 124 for the deadline, 3 for an empty answer from a denied tool) and keeps stderr in `/tmp/ans-gemini.err`, so a silent agy failure is reported instead of leaving an empty answer file. The baseline and long-prompt Gemini examples use the new `agy_answer`, which fails with exit 3 on an empty answer, keeps `agy_run`'s status otherwise (124 for the deadline) and does not print the partial text of a failed run. The reference's image-helper summary no longer says agy writes straight into the output folder; on 1.3.x it needs `agy_image`.
- Gemini CLI wording corrected: it is still released, but its free individual tier rejects the CLI with `UNSUPPORTED_CLIENT`. It needs `GOOGLE_CLOUD_PROJECT` with a Code Assist Standard or Enterprise license, and `--skip-trust` for headless runs in untrusted folders. A Google AI Ultra subscription does not help: a personal Ultra account got the same `UNSUPPORTED_CLIENT` on 0.64.0.
- Video timing limits: a 1-fps watching lane cannot judge sub-second subtitle timing. Use a speech-to-text API with word timestamps for that.
- Gemini image recipe updated for agy 1.3.x: the 1.1.0 `generate_image` prompt now exits 0 with no image, because print mode denies the shell call the model makes instead. The new `agy_image` function uses agy's built-in image-generator subagent, which needs no permission rule. The image lands in agy's own conversation folder, and the function copies it out only after checking that the reported path is inside this run's folder. It never overwrites: after the image exists, Python creates a temporary file in the output folder exclusively through a descriptor on that folder, writes it through its own descriptor, hard-links it to the final name with link(2) (not `ln`, which would put the link inside an existing directory of that name) and checks that the name holds the same inode, so an existing file, directory or symlink with the same name makes it stop with exit 4 and no pathname is reused (known limit: OUTPUT-DIR itself is opened again after generation, so a folder that another process renames or replaces during the run is not protected) (review follow-up; the first version's plain `cp` replaced such a file and wrote through such a symlink). It also checks for `jq` and probes the output folder with a throwaway file before calling agy, so a missing dependency or a missing or unwritable folder stops it with exit 2 instead of after a generated image. The folder check also resolves symlinks: a reported path that leaves the run's folder through a symlinked directory stops with exit 3, where the textual prefix check alone would have let it through. A global rule that triggers an MCP call (for example a memory server in `~/.gemini/GEMINI.md`) also ends a print run empty, so the prompt rules MCP calls out.
- Batch jobs: parallel agy lanes. The multi-CLI warning stays: agy 1.1.0 still wedges inside a burst of 3+ other model CLIs, and that hang was not retested. A separate agy-only case is now documented from one run on 2026-11-01 (agy 1.3.x, one account, model `gemini-4-argon-high`): 4 to 6 parallel agy lanes watched 65 short vertical clips, one clip per call, with no other model CLI in the burst. 65 of 65 finished, 0 failures, about 5.7 minutes per clip on average. Each call used an `agy_run`-style 900 s deadline and one retry. Lanes claimed work with an atomic `mkdir locks/NN` plus an `inflight/NN` file holding the lane PID, skipped items whose output already existed or whose inflight PID was alive, and removed both markers when done. The runner was `setsid nohup bash runner.sh &`. The aggregate index was built once, after all lanes finished. This is one observation, not a guarantee. SKILL.md has the sketch; the Antigravity parallelism note in `references/cli-reference.md` points at it.

### Verification

- agy 1.5.13 (Linux x64, 2026-11-20, one account): `agy models` (Neon, Hydrogen, Argon, two Orchestrator ids, 3.8 Flash, Claude Opus/Sonnet 5.5, GPT-OSS; no Carbon). Print runs answered with Neon and Hydrogen ids, a display string, `--effort xhigh` and the Neon Orchestrator; `--effort max` on Neon, `xhigh` on Argon, a display string with `--effort`, and a Carbon id were rejected before the run. Permissions in a temp workspace: a plain run and Default mode created and edited files; `toolPermission: strict` also blocked reads; `AGY_RO` blocked a new file, an edit, an outside write, a shell command and a URL fetch while a read answered; `--mode plan` returned a plan instead of an answer; a second `--settings` replaced the first. `agy_answer` from SKILL.md in bash: a read answered, an edit was refused with the file unchanged, and `--settings`, `--mode plan`, `--output-format json` and `--` exited 2 (zsh not available on that host). A GPT-6.2 Sol review of the diff found the flag-order, plan-mode and wording problems fixed above. `watch_clip` on a generated 4 s clip: with `AGY_RO` it read the on-screen text and colour; with `--mode plan --sandbox` it ended empty. `agy_image`: a JPEG copied out in 49 s. `agy_run 5` on a long prompt: exit 124 after 7.5 s, no agy process left. One agy run started beside three concurrent `codex exec` lanes finished in 3 of 3 rounds.
- `scripts/test-kimi-runtime.py`: 22 tests pass on macOS 27 (Darwin), including 4 new tests that emulate the macOS answers on any POSIX host. Before the fix, 26 subtests failed on the same machine, and the 4 new tests fail against the old relay. The other regression scripts and the Grok runtime matrix (228 passed, 0 failed) still pass. No real Kimi inference was run.
- Live agy 1.3.4 runs on 2026-10-13: tool denial for a command, a file write and a URL read (exit 0, empty `response`, `denied_actions`); JSON and stdin prompts; `--effort` with an id and with a display string; the updated `watch_clip` in bash and zsh, including the empty-answer exit 3. The agy parallel-burst hang was not retested.
- `agy_image` on agy 1.3.4 (2026-10-14): live in bash and zsh, 1024×1024 JPEGs copied out; the path checks in an earlier script form ran against a stubbed `agy` in bash and `zsh -f` (empty answer, outside path, `..`, symlink, missing `conversation_id` → exit 3, nothing copied).
- `agy_image` hardening (2026-10-14): checks against a stubbed `agy` pass in bash and `zsh -f` (existing file, directory, symlink, symlink to a directory and dangling symlink at the destination → exit 4 with nothing changed or written inside or through them; missing or unwritable output folder or no `jq` on PATH → exit 2 before `agy` runs; the five earlier failure cases and a symlinked directory inside the run's folder → exit 3; a `$HOME` reached through a symlink still works; no temporary files left; 20 checks plus a no-`jq` case). The overwrite checks fail 9 times against the first version, and the symlinked-directory check fails against the second. One live run each in bash and zsh saved a 1024×1024 JPEG with mode 644.
- `agy_run` on agy 1.3.4 (2026-10-14), bash and `zsh -f`: a 5 s deadline on a long essay prompt exits 124 after about 6 s with no output and no agy process left, also with a real terminal on stdin (agy outside the terminal's foreground group was not stopped by it); Ctrl+C under `zsh -f` ended agy within about a second with nothing left behind; the keeper-based helper passes the stubbed checks with both the macOS system Python 3.9.6 and Python 3.14, and the group leader is still alive during cleanup and gone afterwards; with SIGCHLD ignored by the parent process, exit codes still pass through (on macOS the inherited setting did not auto-reap even before the reset); with a PATH that has `python3` and `agy` but no `ps`, a timeout still exits 124 and a normal run 0 (the previous version exited 1), and with `ps` made unrunnable the group is still killed (124 after about 5 s, nothing left); an INT sent while a TERM-ignoring child is being cleaned up after a normal exit gives 130 (the previous version gave 0); with a `ps` that exits nonzero, a timed-out run leaves nothing behind (the previous version left the agy stub running); stubbed process trees (a child holding stdout, a child left after a normal exit, a process that ignores TERM) all return by the deadline in bash and `zsh -f`, where the previous helper waited 30 s, and a TERM-ignoring child left after a normal exit is gone after about 2 s; the Party Mode block, run under `set -eu` in sh and bash with stubbed lanes, records Gemini status 0, 3 and 124 for an answer, an empty answer and a timeout; `agy_answer` with a stubbed `agy_run` in bash and `zsh -f` returns 0 with the answer, 3 for an empty answer and 124 for a timeout without printing its partial text; a normal prompt returns its answer with exit 0; agy's own error exit (unknown model, 1) passes through. The final `agy_image` and `watch_clip` (with `agy_run`) ran live in both shells: a 1024×1024 JPEG each and a timestamped transcript of a 20 s clip.
- Gemini 4 Argon on agy 1.3.4 with a Google AI Ultra account (2026-10-14): `agy models`; print runs with the `-high` id, the display string and `--effort low|medium|high` (answered), `xhigh` and `max` (rejected); one 20 s clip watched by Argon and 3.8 Flash, checked against extracted frames and word-level STT cue times. Gemini CLI 0.64.0 sign-in with the same Ultra account: `IneligibleTierError` `UNSUPPORTED_CLIENT`, tier `free-tier`.
- The parallel agy-only batch above is a report of that 2026-11-01 run (agy 1.3.x, one account, 65 of 65 clips, 0 failures). It is not a retest of the 1.1.0 multi-CLI wedge. No new inference was run for this docs change.

## [3.2.0] - 2026-10-13

This minor release includes the accumulated changes since v3.1.1.

### Added

- Native Kimi K3 lane using the first-party Kimi CLI and its own OAuth login, separate from GLM/OpenCode credentials. The wrapper provides an external watchdog, process-group cleanup, physical non-git working-directory checks and an empty skills directory.
- Party / Council Mode instructions for consulting every safely available built-in and custom lane, including independent native subagents. The protocol records replies, failures and skips, preserves dissent, and distinguishes complete bookkeeping from useful success. This is a skill/protocol, not an executable council engine.
- Machine-local model catalog script with a process-group watchdog. It queries installed CLI catalogs rather than maintaining a published account-independent model menu.
- Video-understanding guidance: Gemini through Antigravity can use frames and speech transcription; the documented GLM-5.3-Flash API route uses frames only. The documented Grok route cannot read video. These are prior observations, not fresh inference verification for this release.

### Fixed

- Claude relays leave native model selection to Claude unless an explicit override is supplied. Full model identifiers and printable `[1m]` suffixes remain opaque single arguments; resume and error statuses are preserved.
- Kimi timeout, descendant cleanup, inherited signal handling, cancellation during temporary-directory cleanup, relative paths and PATH/interpreter resolution are guarded. File handoffs accept regular UTF-8 files up to 32 KiB, reject NUL and oversized input before invoking Kimi, and never silently truncate.
- Consensus examples preserve each lane's exit status rather than treating nonempty output as success.

### Documentation and safety

- Updated account-catalog gates and examples for GPT-6 Astra/Sol/Luna, GLM-5.3, Gemini 3.8 Flash and opt-in Grok 4.7. The Grok helper retains its 4.6 default; newer models require per-login catalog verification.
- Documented Claude Opus 5.5 CLI compatibility and served-model verification, separate OpenCode headless-CLI updates, and the ZCode 3.14.5 setup shim.
- Kimi is an explicitly opt-in agentic lane, not a sandbox: global instructions, MCP/hooks, inherited environment and native session/log retention remain active. Subscription handoffs must be direct user-triggered turns, not unattended cron or batch jobs.
- Payload-only Council requests skip lanes whose repository/tool access cannot be safely restricted; asking every model does not grant broader access.

### Verification and limitations

- Offline release gates passed: 356 shipped Claude argv cases and negative mutations; 11 Council documentation/record-rule tests; 18 synthetic Kimi runtime tests; Grok safety and model-pin documentation tripwires.
- The serial Grok synthetic runtime matrix passed 152 cells with zero failures, 82 documented skips and all 43 negative mutations caught. Missing zsh and platform/privilege prerequisites limit coverage; this is not a full three-shell pass.
- No fresh real-provider inference, auth-refresh or egress verification was performed for this release. The unchanged Grok helpers previously had an intermittent cancellation/publication test failure during concurrent testing; serial reruns passed, but its root cause remains undetermined. This release does not claim to fix that observation.

### Contributors

Thanks to [@AytuncYildizli](https://github.com/AytuncYildizli) for the native Kimi lane, Claude model-selection contribution and Party / Council Mode. Their original contribution commits and authorship are retained in the repository history.

[3.3.0]: https://github.com/dorukardahan/headless-relay/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/dorukardahan/headless-relay/compare/v3.1.1...v3.2.0
