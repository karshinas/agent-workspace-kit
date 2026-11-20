# Amendment 2 — T-01 — Tech Lead decisions on `review-T-01.md` (2026-11-20)

Apply all of these. Scope: `core/voice/vocabulary.json` and `core/voice/RULES.md` (RULES.md stays ≤ 40 lines).

1. **F1 (accept):** remove `"you know"` from `fillers`.
2. **F2 (accept, option a + trim):** `prompt_shorthands` will be applied by T-02 **only when the whole cleaned utterance equals the key** (recorded in brief-T-02). Also remove `"run the tests"`, because tests ≠ check commands. Keep `run the checks`, `check the diff`, `show status`.
3. **F3 (accept):** remove `"jason"` and `"codecs"` from `phonetic_fixes`. Keep `herder` (the main reason for the entry is mishearing the kit name; rare in dev talk) and `play right`.
4. **F4 (option a):** remove the command-named entries `claude`, `codex`, `gemini`, `herdr`, `vitest`, `playwright` from `acronyms_and_names`. Keep `claude code` (two words, never a command). The `phonetic_fixes` that produce these names stay, since they fix *misheard* words, not correctly spelled commands.
5. **F5 (accept):** in RULES.md, change the vocabulary line to: apply corrections only to dictated prose, never inside code, backticks, paths, filenames, URLs or commands, and don't open the vocabulary file unless the input looks dictated.
6. **F6 (modified):** do **not** extend the guard to all typed input. RULES.md is loaded in every session, including autonomous Herdr workers running with skip-permissions, and a global "confirm every destructive op" rule would stall them and goes beyond what the user asked for. Instead, give it a concrete trigger: *"input that came through `/v`, or contains a `[Resolved Context]` block, or that you judge to be dictated."* Extend the example list with `git branch -D`, `git checkout -- .` / `git restore .`, `git stash drop/clear`, `git rebase` of pushed history, overwriting redirects (`>`), `docker system prune`, deploy/publish. Mark it "for example".
7. **F7 (accept):** RULES.md filler line: add "when used as filler".

Done when: JSON + dupe-check rerun, `wc -l RULES.md` ≤ 40, both worktree check commands pass, and the handoff gets an "Amendment 2" section listing every removed/changed entry with command output.
