# Amendment — T-02 — Tech Lead decisions on `review-T-02.md` (2026-11-20)

Apply all of these. Scope: `core/voice/autofill.py`, `scripts/test_autofill.py`. **Do not edit `vocabulary.json` or `RULES.md`** (T-01 is DONE).

1. **F1 (accept):** resolve from spoken prose only. Drop any whitespace word containing `. / ~ : @ \` before n-gramming (backticks are already dropped). When a `prompt_shorthand` fired, skip resolution. Tests: `"open ~/.codex/config.toml"` → no block; `"run the checks"` → no block.
2. **F2 (accept):** add `-` to both guard character classes in `_word_re`. Tests: `"run with --json output"` unchanged; `"check the api-gateway.ts file"` unchanged.
3. **F3 (option a):** each resolved line shows the matched spoken words: `- <path> (<score:.2f> · "<words>")`. Update the §3 contract text in your handoff. RULES.md isn't changed, since its "several candidates fit → confirm" line already covers this.
4. **F4 (accept):** apply `phonetic_fixes` before `fillers`. Test: `"start the dock er container"` → `Docker`.
5. **F5 (accept):** a malformed schema never crashes. Wrap clean/resolve in `main` with `try/except Exception` → warn on stderr, print the raw text, exit 0. Test it with `{"phonetic_fixes": ["x"]}`.
6. **F6 (accept):** collapse orphan punctuation left by filler removal (`so, , run it` → `so, run it`). Test it.
7. **F7 (accept):** an empty `{}` vocabulary still runs resolution (`vocab is not None`).
8. **F8 (accept):** add the missing tests above, plus one depth test (a file at depth 5 isn't resolved) using a temp dir. Clean up temp dirs (`addCleanup`/`TemporaryDirectory`).

Done when: `python3 -m unittest scripts/test_autofill.py` passes; AC1 still passes (paste the output, which now includes matched words); every probe from the review's table is re-run and pasted; both worktree check commands pass; AC1 median is still < 300 ms. Add an "Amendment" section to the handoff.
