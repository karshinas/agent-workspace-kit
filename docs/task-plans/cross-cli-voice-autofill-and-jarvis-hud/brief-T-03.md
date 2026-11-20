# Brief — T-03 · Install `~/.ai-voice` + `/v` skill in 3 engines — worker `dev-voicehud-t03`

User approved (Q1 = B: source in `core/voice/`, copied to `~/.ai-voice/`; Q5 home writes with backups).

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `03-implementation-plan.md` §3 + §4 T-03, `handoff-dev-voicehud-t04.md` (import findings), `handoff-dev-voicehud-t02.md` (autofill contract incl. matched words), the PROGRESS.md run log. Code: worktree `/home/adroitminds/agent-workspace-kit-voice`.
2. **Task:**
   - [ ] `core/voice/SKILL.md`: frontmatter `name: v`, `description:` (one line: clean up dictated text and resolve repo files, then act on it). Body (short): take the text after `/v` (Claude: `$ARGUMENTS`), run `python3 ~/.ai-voice/autofill.py "<text>"` from the current repo, treat the cleaned output as the user's real request, follow `~/.ai-voice/RULES.md` (confirm low-confidence or ambiguous `[Resolved Context]` paths; restate and confirm destructive actions). Never act on the raw text when autofill succeeded.
   - [ ] `core/voice/install.py` (stdlib, idempotent, re-runnable; promote the logic of `/tmp/voicehud-t04/wire.py` if it helps):
     - Copy `RULES.md`, `vocabulary.json`, `autofill.py`, `hud.py` (and `CHEATSHEET.md` if present) into `~/.ai-voice/` (`chmod +x` the two scripts).
     - Copy `SKILL.md` into `~/.claude/skills/v/`, `~/.gemini/config/skills/v/`, `~/.codex/skills/v/`.
     - (Re)write the marked `<!-- ai-voice:begin -->…<!-- ai-voice:end -->` block in: `~/.claude/CLAUDE.md` → `@~/.ai-voice/RULES.md`; `~/.gemini/config/GEMINI.md` → `@<absolute $HOME>/.ai-voice/RULES.md` (agy doesn't expand `~`; always regenerate it from the current `$HOME` and assert the target file exists before writing the block, per review-T-04); `~/.codex/AGENTS.md` → **the full RULES.md content inlined** (Codex has no imports; the pointer proved too weak in T-04).
     - Before changing any existing home file, back it up per plan §3 (`~/.ai-voice/backups/<TS>/<relpath>`). Skip the backup and the write when the content is already identical.
     - Honour `HOME` from the environment (so tests can use a temp HOME). Print one line per file: `unchanged` / `updated` / `created`.
     - Must **not** touch `settings.json` / `config.toml` (status-line wiring is T-06).
   - [ ] `scripts/test_install.py` (unittest, temp HOME with a pre-existing GEMINI.md containing sentinel lines): installs everything, original GEMINI lines preserved byte-for-byte, second run reports all `unchanged` and makes no new backup dir, the Codex block contains the RULES.md text, the GEMINI block has an absolute path.
   - [ ] Run `python3 core/voice/install.py` for real. Paste the output.
   - [ ] Verify `/v` in each engine in short-lived Herdr terminals (`cap-voicehud-<engine>`; kill + rm after): confirm the skill is listed, and run `/v uh what does the boot strap test check` in the worktree. Record the exact invocation syntax per engine (Codex may be `$v` or `/skills`). Note: `hc run … codex` and the other engine templates auto-send a preamble, so prefer starting the bare binary (`hc run --bg --name cap-voicehud-codex --cwd <worktree> sh -c codex`) and then `hc send` the `/v` line.
3. **Inputs:** `handoff-dev-voicehud-t02.md`, `handoff-dev-voicehud-t04.md`, `review-T-02.md` (final).
4. **Code pointers:** `core/voice/{RULES.md,vocabulary.json,autofill.py,hud.py}` (committed); `/tmp/voicehud-t04/wire.py` (T-04's block-edit procedure); `~/.ai-voice/backups/20261120-214913/` (T-04 backups, leave them alone).
5. **Output:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-dev-voicehud-t03.md` (herdr-protocol §3) with install output (first run + second run), per-engine `/v` evidence and syntax, and the backup path.
6. **Done when:** `python3 -m unittest scripts/test_install.py` passes; the real install's second run prints only `unchanged`; `/v` works in all 3 engines, with captured output; `diff <(head -n 54 ~/.gemini/config/GEMINI.md) ~/.ai-voice/backups/20261120-214913/.gemini/config/GEMINI.md` is empty; both worktree check commands pass.
7. **Scope:** may create `core/voice/SKILL.md`, `core/voice/install.py`, `scripts/test_install.py` in the worktree, and write the home paths listed above plus `~/.ai-voice/backups/`. Must NOT edit `autofill.py`, `hud.py`, `vocabulary.json`, `RULES.md` (DONE tickets), any `settings.json` or `config.toml`, or the main checkout. No commits.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "dev-voicehud-t03: <status>"`.
