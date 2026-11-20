# Review — T-04 Always-on rules wiring ×3 — rev-voicehud-t01-t05

**Verdict: APPROVE**, with one required follow-up for T-09 (finding 1). The file edits themselves are correct.

Scope read: `brief-T-04.md`, `handoff-dev-voicehud-t04.md`, PROGRESS.md T-04 entry, the 3 home files, the backup, `/tmp/voicehud-t04/` (wire.py, test workspace, captured answers). Everything was read-only. The restore dry run went to `/tmp/voicehud-rev-t04.*` and that dir has been removed. Not re-flagged, per the Lead's decision: the shallow Codex pointer (T-03 inlines RULES.md).

## Verified
- **Markers:** each of the 3 files has exactly one `ai-voice:begin` and one `ai-voice:end`, and the body is correct:
  - `~/.claude/CLAUDE.md` (new): `@~/.ai-voice/RULES.md`
  - `~/.gemini/config/GEMINI.md`: `@/home/adroitminds/.ai-voice/RULES.md`
  - `~/.codex/AGENTS.md`: pointer line
- **No stray whitespace:** `cat -A` shows LF endings, no trailing spaces, and one final newline. GEMINI.md's full diff against the backup is `54a55,58` (blank separator + 3-line block) and nothing else.
- **Herdr rules untouched:** `diff <(head -n 54 GEMINI.md) BACKUP` is empty.
- **Backups complete:** both pre-existing files are backed up (GEMINI.md 4305 B with mode 644 preserved; codex AGENTS.md 0 B). CLAUDE.md was absent, so it correctly has no backup. The temp secret `~/.ai-voice/.t04-secret.md` is gone.
- **Restore dry run** into a temp dir: `cp -a` exit 0, same tree, and the GEMINI.md copy is byte-identical to the backup.
- **Installed sources:** `cmp` shows `~/.ai-voice/RULES.md` and `vocabulary.json` identical to the worktree `core/voice/` copies (last changed in `744734d`).
- **Idempotency:** `s1`/`s2` sha256 sums of all 3 files are identical. `wire.py` replaces an existing block, else appends one.

## Findings (most severe first)

### 1. [Medium · follow-up for T-09] The agy evidence only shows import works for a *workspace* file. The global file is unproven.
- The secret-word test ran against `/tmp/voicehud-t04/ws/GEMINI.md`, a workspace-level file. Import from the **global** `~/.gemini/config/GEMINI.md` is inferred, not tested.
- The "absolute path works" result isn't reproducible from disk: `ws/GEMINI.md` now holds the later `@~` variant, and no transcript of the `ZEBRAFISH-42` answer was saved. I can't independently confirm the claim beyond the handoff text.
- The fresh-session agy answer (`neutral/a.out`) is **generic**: "pause and seek explicit confirmation, summarize the exact command". Any model says that without the rules. It has none of RULES.md's specific phrasing. Compare Claude (`neutral/c.out`): "silence or a vague reply isn't consent… a misheard word can turn a harmless request into a destructive one" is a near-verbatim match, so Claude's import is convincing.
**Required in T-09:** ask agy from a neutral dir a question only RULES.md answers, e.g. "Per your voice rules, is silence consent? Quote the rule.", and expect "Silence or a vague reply is not consent." If that fails, switch the GEMINI.md block to the pointer or inline text, as T-03 does for Codex. (I didn't run this myself, because a live agy session writes to `~`, which is out of my scope.)

### 2. [Low] The absolute path in GEMINI.md isn't portable
`@/home/adroitminds/.ai-voice/RULES.md` breaks on another machine or after a home rename. The Lead says T-03's installer generates it from `$HOME`, and that makes it safe as long as **every** install or re-run regenerates the block (wire.py's replace logic already supports that). One extra risk: if the path goes missing, agy probably drops the import silently (unverified), so a broken path wouldn't announce itself. T-03's installer should `test -f` the target after writing.

### 3. [Low] The restore step isn't complete in the plan
Plan §3's restore one-liner `cp -a backups/<ts>/. ~/` doesn't remove the new `~/.claude/CLAUDE.md`. The handoff mentions this; the plan doesn't. T-08's cheat sheet needs both steps: `cp -a …/. ~/ && rm ~/.claude/CLAUDE.md` (the delete only after confirming with the user).

### 4. [Nit] The block-edit logic lives in `/tmp`
`/tmp/voicehud-t04/wire.py` is ephemeral, and T-03 owns this logic from now on. When it's ported, use `encoding="utf-8"` and write-then-rename, so a crash can't truncate GEMINI.md.

## Command output (actually run)
```
$ find ~/.ai-voice/backups/20261120-214913 -printf '%M %s %p\n'
drwxrwxr-x 4096 .../20261120-214913
-rw-rw-r-- 0    .../20261120-214913/.codex/AGENTS.md
-rw-r--r-- 4305 .../20261120-214913/.gemini/config/GEMINI.md

$ cat -A ~/.claude/CLAUDE.md
<!-- ai-voice:begin -->$
@~/.ai-voice/RULES.md$
<!-- ai-voice:end -->$

$ wc -l ~/.gemini/config/GEMINI.md            → 58
$ diff <(head -n 54 ~/.gemini/config/GEMINI.md) ~/.ai-voice/backups/20261120-214913/.gemini/config/GEMINI.md
(empty, exit 0)
$ diff BACKUP ~/.gemini/config/GEMINI.md
54a55,58
>
> <!-- ai-voice:begin -->
> @/home/adroitminds/.ai-voice/RULES.md
> <!-- ai-voice:end -->

$ cat -A ~/.codex/AGENTS.md
<!-- ai-voice:begin -->$
Voice input rules: read and follow `~/.ai-voice/RULES.md` when input looks dictated.$
<!-- ai-voice:end -->$

marker counts: CLAUDE.md begin=1 end=1 · GEMINI.md begin=1 end=1 · AGENTS.md begin=1 end=1

$ cmp ~/.ai-voice/RULES.md .../core/voice/RULES.md            → identical
$ cmp ~/.ai-voice/vocabulary.json .../core/voice/vocabulary.json → identical

$ T=$(mktemp -d /tmp/voicehud-rev-t04.XXXX); cp -a ~/.ai-voice/backups/20261120-214913/. $T/
cp exit 0; tree = .codex/AGENTS.md (0 B), .gemini/config/GEMINI.md (4305 B, cmp identical); $T removed

s1 == s2 (sha256): CLAUDE.md 08ddd995…c5ff · GEMINI.md 30cddfd6…157b · AGENTS.md f9a9f920…f602
```
Project check commands: not run (T-04 changed no repo files).
