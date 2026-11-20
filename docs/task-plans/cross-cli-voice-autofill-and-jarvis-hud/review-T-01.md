# Review — T-01 Vocabulary + RULES.md — rev-voicehud-t01-t05

**Verdict: CHANGES REQUESTED**

Scope read: `core/voice/vocabulary.json` (post-amendment, 69 entries), `core/voice/RULES.md` (24 lines), `amendment-T-01.md`, `handoff-dev-voicehud-t01.md`, plan §3–§4.
The amendment items 1–3 were applied correctly (`like/right/actually/kind of/sort of/i mean`, `cd`, `ssh` removed; repo-specific check commands replaced). The findings below are what's still left.

The test applied to every entry: if this is replaced as a whole word, case-insensitively, in any sentence in any repo, can it corrupt correct text?

## Findings (most severe first)

### 1. [Important] `fillers: "you know"` deletes real words — `core/voice/vocabulary.json:74`
Same class as the `i mean` entry the amendment removed. "do you know why the build fails" → "do why the build fails"; "you know the config file we added" → "the config file we added".
**Fix:** remove `you know`. Leave it to the agent's in-context stripping (RULES.md:7).

### 2. [Important] `prompt_shorthands` rewrite phrases mid-sentence and change the request — `core/voice/vocabulary.json:62-65`
These are applied whole-phrase anywhere in the text:
- "run the tests in test_hud.py" → "run the project's check commands (AGENTS.md → Project facts) in test_hud.py". The scope gets widened, and "tests" ≠ "check commands".
- "show status of the deploy" → "git status of the deploy".
- "check the diff between A and B" → "git diff between A and B" (mostly harmless).
**Fix (pick one, Lead's call):** (a) T-02 applies `prompt_shorthands` only when the *whole* cleaned utterance equals the key (record that in brief-T-02), or (b) drop `run the tests` and `show status`. Either way, `run the tests` shouldn't map to the check commands.

### 3. [Important] `phonetic_fixes` hit common real words — `core/voice/vocabulary.json:13,16`
- `"jason": "JSON"` corrupts a person's name ("ask Jason to review" → "ask JSON to review"). Names come up often in dictated PR/review/commit prompts.
- `"codecs": "Codex"` is a real word (audio/video codecs). In any media repo it turns "update the codecs list" into "update the Codex list".
**Fix:** remove both. `json` (the acronym entry) already covers the correctly transcribed word. Lower risk, but worth a look while you're in there: `herder` (a real English word, rare in dev talk), `play right`.

### 4. [Medium — needs a Lead decision] `acronyms_and_names` breaks the amendment's own rule for command names — `core/voice/vocabulary.json:50-57`
Amendment item 2: an entry is allowed only if the lowercase form "is never a real command or token by itself". `claude`, `codex`, `gemini`, `herdr`, `vitest`, `playwright` are all CLI command names. "run vitest on the voice folder" → "run Vitest …", and if the agent then copies that literally, the command is wrong. Amendment item 4 keeps `claude`/`codex`/`github` on purpose, so the amendment contradicts itself here. The dev flagged the same risk (handoff line 25).
**Fix options:** (a) remove the command-named entries, since recasing them adds nothing an LLM agent needs, or (b) keep them and have T-02 skip a token that follows `run`/`npx`/`hc run` or starts the line. (a) is less code.

### 5. [Medium] RULES.md applies the vocabulary to code and paths, with no limits — `core/voice/RULES.md:8`
RULES.md is always-on in every session of all 3 CLIs (Q3), so it applies to typed input too, not just `/v`. As written, "Apply the corrections in `~/.ai-voice/vocabulary.json`" tells the agent to recase `settings.json` → `settings.JSON` or `~/.claude/` → `~/.Claude/`. T-02 adds that protection to the script, but nothing protects the agent itself. The line also pushes the agent to open the vocabulary file on every turn.
**Fix (one line):** "Apply them only to dictated prose — never inside code, backticks, paths, filenames, URLs or commands. Don't read the file unless the input looks dictated."

### 6. [Medium] The destructive-action guard depends on a condition the agent can't check, and the list reads as complete — `core/voice/RULES.md:17-21`
- "originates from dictated text": the agent has no reliable signal for whether input was dictated or typed. That makes the guard ambiguous, which is exactly what the brief asked me to check.
- The list looks exhaustive but leaves out common destructive commands: `git branch -D`, `git checkout -- .` / `git restore .`, `git stash drop/clear`, `git rebase` on shared history, `>` redirect overwrites, `docker system prune`, deploy/publish.
**Fix:** "Before any destructive or irreversible action, whether dictated or typed, restate it and get explicit confirmation. For example:" + list. That's shorter and has no ambiguity. Treat this as non-blocking if the user wants the guard limited to voice input on purpose, but then the rule needs a concrete signal (e.g. "input that came through `/v` or contains a `[Resolved Context]` block").

### 7. [Nit] RULES.md:7 still gives `like` as an example filler
That's fine, since agent stripping is contextual, but add "when used as filler", so the agent doesn't delete "make it look like the header". (The same applies to removing `you know` per finding 1.)

## Checks
Not run by this reviewer. The `PreToolUse:Bash` hook calls `python3 .agents/scripts/herdr_hook.py` by a **relative path**. When this session's cwd moved into the plan folder, every Bash call failed (`can't open file '.../cross-cli-voice-autofill-and-jarvis-hud/.agents/scripts/herdr_hook.py'`), including `cd` back to the root. So:
- JSON load + dupe check: **not run** (Read shows well-formed JSON, all keys lowercase, no visible dupes; dev and Lead both report passing)
- `wc -l RULES.md`: **not run** (Read shows 24 lines, ≤ 40 ✓)
- `python3 scripts/test_bootstrap.py`: **not run**
- `python3 scripts/test_map_workspace.py`: **not run**
The Lead or a fresh reviewer needs to rerun these. Separate kit bug: the hook path in `hooks.json` should be absolute or `$CLAUDE_PROJECT_DIR`-relative.

---

## Re-review — 2026-11-20 — after amendment-T-01b.md

**Verdict: APPROVE**

Each Tech Lead decision checked against the files in the worktree (`/home/adroitminds/agent-workspace-kit-voice`):

| Finding | Decision | Status in files |
|---|---|---|
| F1 `you know` | remove | ✓ gone from `fillers` (9 left) |
| F2 shorthands | whole-utterance only (T-02) + drop `run the tests` | ✓ `run the tests` gone; 3 kept. Whole-utterance matching belongs to T-02 (brief-T-02) |
| F3 `jason`, `codecs` | remove | ✓ both gone (25 `phonetic_fixes`) |
| F4 command names | option a | ✓ `claude`, `codex`, `gemini`, `herdr`, `vitest`, `playwright` gone; `claude code` kept (22) |
| F5 vocab scope | limit to dictated prose | ✓ `RULES.md:8` |
| F6 guard | concrete trigger, not all typed input | ✓ `RULES.md:17` trigger = `/v` · `[Resolved Context]` · judged dictated; list extended and marked "For example". Accepted as scoped, no concrete hole found |
| F7 `like` | "when used as filler" | ✓ `RULES.md:7` |

I found no new defects. The `you know` and `like` examples in `RULES.md:7` are fine, because there the agent strips in context (the "when used as filler" qualifier), not by mechanical replacement.

### Checks (run in the worktree)
```
json+dupes+lowercase: OK {'phonetic_fixes': 25, 'acronyms_and_names': 22, 'prompt_shorthands': 3, 'fillers': 9}
25 core/voice/RULES.md                         (≤ 40 ✓)
python3 scripts/test_bootstrap.py      → bootstrap self-check: OK      (exit 0)
python3 scripts/test_map_workspace.py  → codebase-map self-check: OK   (exit 0)
git status --short → ?? core/voice/  ?? scripts/fixtures/  ?? scripts/test_hud.py
```
