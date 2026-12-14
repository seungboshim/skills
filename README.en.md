# Claude Code Skills

[한국어](README.md) | [English](README.en.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

A collection of Claude Code skills by [@seungboshim](https://github.com/seungboshim).

<p align="center">
  <strong>korean-tone has moved to its own repository →
  <a href="https://github.com/fromshim/korean-tone">fromshim/korean-tone</a></strong><br>
  <code>/plugin install korean-tone@fromshim</code>
</p>

---

## Skills

### korean-tone → [fromshim/korean-tone](https://github.com/fromshim/korean-tone)

Makes Claude sound fluent in Korean without translating away the identifiers you need to
grep. Ships a writing skill plus a non-blocking `tone-linter` hook. Now maintained in its
own repository; still listed in this marketplace for convenience.

### shimmy-tone

A personal dev-blog writing voice — everyday analogies, bait-and-switch titles, memes and
emoji to teach hard concepts. Layers on top of korean-tone: the translationese ban stays,
but the "go easy on emoji" guard is deliberately lifted.

### feature-flow

Full-cycle guide for building a single screen/feature — from scope and planning through execution, review, commits, and documentation.

- 9 steps with explicit human checkpoints at each transition
- Karpathy 4-principle self-monitoring during execution (Think / Simple / Surgical / Goal-driven)
- Optional documentation step with `_inbox/{research,spec,patch,scratch}` → `research-notes/`/`feature-specs/` promotion flow
- Project-agnostic — adapts to your existing conventions

### feature-flow-superpowers

Superpowers-extended variant of feature-flow. Same step structure but each step explicitly calls matching superpowers skills.

- Requires the [superpowers](https://github.com/obra/superpowers) plugin
- TDD-first execution via `superpowers:test-driven-development`
- Evidence-based completion via `superpowers:verification-before-completion`
- Explicit resolution of 4-principle ↔ TDD overlap

### daily

Session orientation + work recommendation — reads the backlog, recent patch notes, and git state to produce a quick "where am I" map and a prioritized "what to work on" list.

- Read-only — orients and recommends, never edits files
- Discovers your backlog/patch conventions (project-agnostic)
- Pairs with feature-flow as the cycle entry point

### worklog

Post-work documentation ritual — a concise release-note patch note + feature-spec update (when behavior changed) + backlog tick, in one pass.

- Decoupled from the full cycle — call it after any chunk of work
- Project-agnostic — discovers your doc conventions
- Pairs with feature-flow as the cycle exit point

### handoff

Quietly prepares a short handoff document from 100k tokens every 50k (also at the idle-compaction threshold and auto-compact window -10/-5 points) into `.claude/handoff.local.md`, and recommends `/clear` from 80%. Hands the document to the next session after compact or `/clear`.

- Keeps the document under 40 lines / 3,000 chars, so injecting it after a compact doesn't refill the context
- Reads the compact window from env and `autoCompactWindow` settings, assuming 400k when unset; with auto-compact off, keeps preparing below 80% without the window limit
- The preparation is silent; the user is only notified at 80% and above
- Past 80%, rewrites the document every time you cross 85%, 90%, or 95% — a late cleanup still leaves it current
- If you return after over an hour with 100k+ context, blocks the prompt once and suggests `/clear` (cache expired); resend the same message to continue, or set `HANDOFF_IDLE_BLOCK=0`
- Logs what the hooks did to `~/.claude/handoff-events.jsonl`; `python3 hooks/handoff.py audit` shows directives, write-through rate, injections and blocks
- Refreshes on demand via `/handoff`
- Ships with Stop, SessionStart and UserPromptSubmit hooks — automatic detection only works when installed as a Claude Code plugin

### tailwind-design-system

Design system builder and refactorer for Tailwind CSS + Next.js projects.

- Guides from initial design prompting through style audit, semantic token definition, shared component extraction, migration, and ongoing compliance review
- Supports new projects (Phase 0: design prompting) and existing projects (Phase 1: style audit)
- Ongoing audit mode for design token compliance

### refined-ui

Takes one key color and a one-line concept, and turns them into a UI that reads as refined.

- Does not pick the theme for you. It is the rule set for carrying a given theme into tokens, surfaces, type, and motion
- Ships a stdlib-only script that derives key / key-on / key-ink / key-soft and dark values from the key color against WCAG contrast (4.5:1 text, 3:1 large text and icons)
- Covers key-tinted neutral ink steps, semantic color discipline, veil / glass / paper surfaces, and empty, loading, and error patterns

### truman

Turns today's development trail into a third-person observational-documentary episode.

- Collects commits, reflog, the prompts you typed in Claude sessions, and shell history, then edits them into a script
- Seasons and episode numbers accumulate; whatever you left unfinished becomes the next-episode teaser, tagged "third episode in a row" when it keeps showing up
- The closing two blocks (production notes, next-episode teaser) stick to observed signals, so they work as a real retro
- Collection is read-only and entirely local. No network calls

### date-sim

Runs one mock date from start to finish in chat, as conversation-habit training.

- Pick difficulty, venue, and who you're meeting; it runs 8–12 turns with an affinity delta and a one-line note each turn
- Your date has one landmine and one hidden need. The need stays hidden until the report
- Ends with an autopsy report: how much you talked about yourself, how many questions you asked, three turning points, and exactly one thing to practice next
- Across sessions it compares runs and flags a recurring note as a chronic habit after three appearances
- Bland answers do not score well. A date who carries the conversation for you teaches nothing

### prompt-mbti

Counts everything you have ever typed at the agent and reads your prompting habits back to you.

- Four axes — instruction length, working hours, how often you ask for verification, and how concentrated your repos are — resolve to one of 16 types
- Every claim is backed by a real number. You answer no questionnaire; it counts what you already said
- Also ranks your verbal tics, including the Korean jamo shorthand (`ㄱㄱ`, `ㅇㅋ`)
- A metric within three points of a threshold is reported as borderline rather than forced to one side
- Never prints your raw prompts, only counts and word frequencies. No network calls

### harness-audit

Counts every skill and plugin installed on your machine, then finds what is broken or inconsistent.

- Scans four scopes: `~/.claude/skills`, `~/.claude/plugins`, marketplace repos, and per-project `.claude`.
- Catches dangling symlinks, installs missing from their catalog, and bundles that only take up space.
- A script does the counting, deterministically. When an agent's report disagrees, the script wins.
- The audit only reads. Nothing is deleted or repaired until you pick from the proposals.
- Diffs against the previous run so you see only what changed.

See [skills/harness-audit/SKILL.md](skills/harness-audit/SKILL.md) for details.

### korean-landing

Fills the three gaps other design skills leave on a landing page that is mostly Korean text.

- Korean typography: `word-break: keep-all`, breaking on word boundaries, font stacks and weights.
- Token and light/dark contract: both themes share one set of token names and differ only in values.
- State: announces off-screen results with `aria-live` and keeps focus accounted for.
- Everything else is handed off — `impeccable` to design, `web-design-guidelines` to review, `humanize-korean` for copy.
- Stack-agnostic. It fixes the rules; the project's own styling approach implements them.

See [skills/korean-landing/SKILL.md](skills/korean-landing/SKILL.md) for details.

### creative-web

Plans and builds interaction-led pages — personal sites, portfolios, event landings — where a memorable scene matters.

- Picks one signature scene instead of piling up effects; everything else stays short and quiet.
- Reads reference sites as scenes and separates what the source confirms from what the screen only suggests.
- Builds two or three candidates on real content and lets you compare them hands-on.
- Uses verified recipes: poster wordmark, curtain cover, typographic index, gallery wall, detail transition, explainer controls.
- Keeps a plain path next to every scene, so touch, keyboard and reduced-motion users get the same content.
- Follows `korean-landing` for Korean typography, tokens and state; owns the range of expression and motion.

See [skills/creative-web/SKILL.md](skills/creative-web/SKILL.md) for details.

### session-move

After you move or rename a repo folder, carries the Claude, Codex, and opencode conversations stored under the old path over to the new one.

- All three tools key conversations by folder path, so `--continue` and `resume` lose them once the folder changes.
- `scan` pairs old and new paths by origin URL and first commit hash.
- `move --dry-run` shows what will change before anything is touched.
- Claude conversations are copied; Codex and opencode records are rewritten to the new path. Originals are backed up first.
- Ships a regression test (`test-session-move.sh`) that fakes all three tools' stores in a throwaway HOME.

See [skills/session-move/SKILL.md](skills/session-move/SKILL.md) for details.

---

## Installation

### Install as a plugin

Claude Code only. Pick skills individually and toggle them with `/plugin`.

```bash
/plugin marketplace add seungboshim/skills
/plugin install shimmy-tone@seungboshim-skills
/plugin install feature-flow@seungboshim-skills
/plugin install feature-flow-superpowers@seungboshim-skills
/plugin install daily@seungboshim-skills
/plugin install worklog@seungboshim-skills
/plugin install handoff@seungboshim-skills
/plugin install tailwind-design-system@seungboshim-skills
/plugin install refined-ui@seungboshim-skills
/plugin install truman@seungboshim-skills
/plugin install date-sim@seungboshim-skills
/plugin install prompt-mbti@seungboshim-skills
/plugin install harness-audit@seungboshim-skills
/plugin install korean-landing@seungboshim-skills
/plugin install creative-web@seungboshim-skills
/plugin install session-move@seungboshim-skills
```

### Install via skills.sh

Installs to Codex, Cursor, Antigravity, Amp, Gemini CLI, and others besides Claude Code.
The command below pulls every skill in this repository at once.

```bash
npx skills add seungboshim/skills
```

> korean-tone lives in [fromshim/korean-tone](https://github.com/fromshim/korean-tone).

## License

MIT
