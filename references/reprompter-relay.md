# Reprompt before you relay

The relay carries whatever prompt you give it. Quality-in determines quality-out:
a vague prompt relayed to Codex, GLM, Grok, or Gemini comes back as a vague answer
from a different model. If the orchestrating agent has a prompt-engineering skill
installed, run it BEFORE relaying a nontrivial task.

## Known integration: RePrompter

[RePrompter](https://github.com/AytuncYildizli/reprompter) (v12.16.0+) integrates
with this skill from the other side. Its Single and Reverse lanes end with a
post-output delivery step: when headless-relay is installed in the same session,
RePrompter offers once to deliver the finished prompt through this skill, then
hands off three things:

1. the finished prompt text,
2. the target model (Codex / GLM / Grok / Gemini — never Claude, per Check 1),
3. output expectations (for example "JSON only").

Everything downstream stays owned by headless-relay: preflight availability, the
provider-terms compliance gate, CLI flags, and output parsing. RePrompter's docs
deliberately contain no CLI mechanics, so the two skills cannot drift apart.
See the "Deliver via headless-relay (post-output step)" section of RePrompter's
SKILL.md.

## Fable 5.2 lane: always reprompt first

Every prompt to Claude Fable 5.2 is built with RePrompter first, with no exceptions for short
asks, and goes out through `fable_relay` (council mode) or `fable_relay_deep` (deep mode); see the
Fable 5.2 lane section of SKILL.md. This is the orchestrating agent's own step: RePrompter's
post-output delivery step still targets non-Claude models only.

1. Run RePrompter (Improve intent) on the task and save the finished prompt to a file.
2. Pin the answer language and format in the prompt itself, for example "Answer in English" next
   to the output format, and say that the model cannot run code or tools and must answer in text.
   The helpers keep CLAUDE.md files, the `language` setting (user, project and local), hooks and
   auto-memory out of the child, but with `HEADLESS_RELAY_CLAUDE_ISOLATE=0` a user-level
   `language` key makes the child answer in that language even when the prompt is in another one
   (macOS, Claude Code 2.1.335).
3. Council mode (the default, `high` effort; `HEADLESS_RELAY_FABLE_EFFORT=xhigh` for a long
   prompt where the extra depth is worth about 2.5x the time): leave the word `ultrathink` out of
   the prompt. The
   keyword deepens the turn wherever it appears; in the benchmark it cost 2.2x the time and spend
   without finding more. `fable_relay` warns when the prompt contains it.
4. Deep mode (`fable_relay_deep`, `max` effort): only for a narrow follow-up after the fast
   council, with just the disputed or uncovered claims and their evidence, under about 5 KB. The
   helper puts `ultrathink` on the first line.

## When NOT to reprompt first

The exceptions below do not apply to the Fable 5.2 lane.

- Short factual asks ("what does this error mean") — relay directly.
- Consensus runs where the SAME prompt must go to several models — reprompt once,
  then fan out, honoring this skill's parallel rules (Gemini lane stays sequential).
- The user already supplied a structured, complete prompt.

Skill by @dorukardahan. Integration contributed by @AytuncYildizli.
