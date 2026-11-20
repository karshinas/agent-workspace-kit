# Review — T-02 autofill.py + tests — rev-voicehud-t01-t05

**Verdict: CHANGES REQUESTED** (findings 1–2 block, 3 needs a Lead decision, 4–5 are cheap fixes to make in the same pass)

Scope read: `core/voice/autofill.py` (124 lines), `scripts/test_autofill.py` (13 tests), `brief-T-02.md`, `handoff-dev-voicehud-t02.md`, `01-understanding.md` edge cases + AC1, approved `vocabulary.json`.
What works: whole-word + case-insensitive matching, backtick preservation, longest phrase first, whole-utterance shorthands, missing/invalid-file passthrough, depth ≤ 4 on both the git and walk paths (`f.count("/") < 4` and the walk's dir pruning agree), the 5000 cap, the 0.75 threshold, top 5, no match → no block, and AC1. The code is small and readable. I see nothing worth simplifying beyond the fixes below.

## The Tech Lead's questions

- **(a) Explicit paths trigger resolution. Yes, exclude them.** `resolve()` drops backticked spans (`autofill.py:83`) but then tokenizes everything else on `[a-z0-9]+`, so `~/.codex/config.toml` gives `codex`, `config`, `toml`, and that resolves to `core/templates/codex.md (1.00)`. The user already named the file. A different file shown at 1.00 actively misleads.
- **(b) Resolution runs on the shorthand expansion. Yes, that's wrong.** `main()` resolves `out` *after* expansion (`autofill.py:114-116`). So `run the checks` → `AGENTS.md (1.00)`, `core/config/AGENTS.md.template (1.00)`, from words the user never said.
- **(c) Scores of 1.00 mean "a spoken word equals a stem", not confidence.** Any single word that exactly matches a stem scores 1.00: `readme` → `README.md`, `codex` → `codex.md`, `agents` → `AGENTS.md`. Several files at 1.00 is normal, so RULES.md's "confirm when the score is low" never fires on the false positives that matter. See finding 3.

## Findings (most severe first)

### 1. [Important] Resolve from spoken prose only — `core/voice/autofill.py:82-83, 114-116`
Fix both (a) and (b):
- In `resolve`, tokenize per whitespace word and **drop any word that contains a path character** (`. / ~ : @ \`) before n-gramming. Backticks are already dropped.
- When a `prompt_shorthand` fired, **skip resolution** (the utterance was a command, not a file reference). Alternatively, resolve on the pre-expansion text. Skipping is less code.
Add tests: `"open ~/.codex/config.toml"` (in ROOT) → no `[Resolved Context]`, and `"run the checks"` → no block.

### 2. [Important] The path/flag guard misses `-` — `core/voice/autofill.py:37`
Reproduced:
```
"run with --json output"        → "run with --JSON output"      (CLI flag corrupted)
"check the api-gateway.ts file" → "check the API-gateway.ts file" (filename corrupted)
```
**Fix:** add `-` to both character classes in `_word_re`: `(?<![\w./~:@\\-])` … `(?![./~:@\\-]\S)`. One-word prose like "api-first" stays lowercase, which is harmless. Add both strings to `test_path_url_guard`.

### 3. [Medium · needs a Lead decision] The score isn't usable as a confidence signal — `core/voice/autofill.py:97-104`
Finding 1 removes the two false 1.00s found so far. Common words can still hit exact stems at 1.00 (`main`, `index`, `readme`, `config`, `setup`, `test` in other repos), and the agent can't tell "user said the file name" from "user used a common word". Options, smallest first:
- (a, recommended) Print the spoken words that matched: `- core/templates/codex.md (1.00 · "codex")`. That's about one line of code. The agent can then judge it in context, and RULES.md can say "confirm unless the matched words clearly name the file".
- (b) Cap single-word matches (e.g. × 0.85) so only multi-word or long-stem matches reach 1.00. That's more tuning and needs an AC1 recheck.

### 4. [Medium] The `er` filler eats the `dock er` phonetic fix — `core/voice/autofill.py:46-50`
Fillers are stripped first (the order brief-T-02 gives), so `"start the dock er container"` → `"start the dock container"`, and the `dock er → Docker` entry can never fire. **Fix:** apply `phonetic_fixes` before `fillers` (no filler is a substring of a phonetic *value*). Add a test.

### 5. [Low] A malformed vocabulary schema crashes the script, breaking "exit 0 always" (plan §3) — `core/voice/autofill.py:109-124`
`{"phonetic_fixes": ["x"]}` → `TypeError` traceback, exit 1 (reproduced). `load_vocab` checks only the top level. **Fix:** wrap the `clean`/`resolve` body in `main` with `try/except Exception` → warn on stderr, print the raw text. The file is ours, but it's user-edited in `~/.ai-voice/`.

### 6. [Nit] Stripping a filler leaves orphan punctuation — `autofill.py:47,53`
`"so, uh, run it"` → `"so, , run it"`. The agent copes with it. Optionally collapse `\s*,\s*,` → `,`.

### 7. [Nit] An empty `{}` vocabulary silently skips resolution with no warning — `autofill.py:114-115`
`if vocab` is false for a valid empty object. Use `vocab is not None`, or return `None` on error.

### 8. [Nit] Test gaps — `scripts/test_autofill.py`
No tests for: the `-`/flag guard, resolution excluding backticked/path words, shorthand → no block, phonetic-vs-filler order, or the depth/cap (the dev noted that last one). The `EMPTY = tempfile.mkdtemp()` at line 16 is never removed.

## Speed
I ran the AC1 command 10 times in the worktree (ms, sorted): `166 181 185 186 195 200 213 222 223 237`, median **197.5 ms** (< 300 ✓). This agrees with the dev's 201 ms. I didn't run a 5000-file benchmark (none was available).

## Checks (run in the worktree `/home/adroitminds/agent-workspace-kit-voice`)
```
python3 -m unittest scripts/test_autofill.py → Ran 13 tests in 1.051s — OK
python3 scripts/test_bootstrap.py            → bootstrap self-check: OK      (exit 0)
python3 scripts/test_map_workspace.py        → codebase-map self-check: OK   (exit 0)
git status --short                           → ?? core/voice/autofill.py  ?? scripts/test_autofill.py
```
Probe outputs (the repros above), `python3 core/voice/autofill.py "<input>"` in the worktree:
```
open ~/.codex/config.toml        → [Resolved Context] - core/templates/codex.md (1.00)
run the checks                   → run the project's check commands (AGENTS.md → Project facts)
                                   [Resolved Context] - AGENTS.md (1.00) - core/config/AGENTS.md.template (1.00)
run with --json output           → run with --JSON output
check the api-gateway.ts file    → check the API-gateway.ts file
start the dock er container      → start the dock container
so, uh, run it                   → so, , run it
fix the main bug in the readme   → [Resolved Context] - README.md (1.00)
what is the voice prompt doing   → - scripts/voice_prompt.py (1.00) - scripts/test_voice_prompt.py (0.91)   (correct)
bad schema {"phonetic_fixes":["x"]} → TypeError traceback, exit 1
```

---

## Re-review — 2026-11-20 — after amendment-T-02.md

**Verdict: CHANGES REQUESTED** (one small item, a one-line fix plus a test; everything else is approved)

### Amendment items, checked in code and by probe
| # | Decision | Status |
|---|---|---|
| F1 | prose-only resolve; skip on shorthand | ✓ `autofill.py:87-88`, `:125`. Probes: path → no block, `run the checks` → no block |
| F2 | `-` in guard | ✓ `:37`. `--json` and `api-gateway.ts` unchanged |
| F3 | matched words shown | ✓ `:113`. `(1.00 · "readme")` |
| F4 | phonetic before fillers | ✓ `:47-50`. `dock er` → `Docker` |
| F5 | bad schema never crashes | ✓ `:123-129`. stderr warning, raw text, exit 0 |
| F6 | orphan commas | ✓ `so, run it` (but see R1) |
| F7 | `{}` still resolves | ✓ `load_vocab` → `None` on error, `:120` |
| F8 | tests + depth + cleanup | ✓ 20 tests; `test_depth_limit`; `TemporaryDirectory` everywhere |

### New finding
**R1. [Important · small] The whitespace/comma cleanup rewrites text inside backticks — `core/voice/autofill.py:56`**
Both `re.sub`s run on the whole text *after* `_outside_ticks`, so they also reach backticked spans. That breaks brief-T-02's "Text inside backticks is never changed" and the 01 edge case. Reproduced:
```
keep `a  b` and `f(x,,y)` as is  →  keep `a b` and `f(x,y)` as is
```
The double-space collapse was already in round 1 (I missed it). The comma collapse is new from F6.
**Fix:** move both `re.sub`s into `run(seg)`, so they apply only outside ticks, and keep the final `.strip()` on the whole text. Add this probe to `test_backticks_untouched`.

### Remaining note (no action)
- `--json` is left untouched by cleanup, but its `json` token still feeds resolution, because the resolve filter at `:88` doesn't include `-`, unlike the guard. That's harmless here (no hit) and the `· "json"` label makes any hit visible. Optional: add `-` to the `:88` class so it matches the guard.

### Checks (run in the worktree)
```
python3 -m unittest scripts/test_autofill.py → Ran 20 tests in 1.538s — OK
python3 scripts/test_bootstrap.py            → bootstrap self-check: OK     (exit 0)
python3 scripts/test_map_workspace.py        → codebase-map self-check: OK  (exit 0)
git status --short                           → ?? core/voice/autofill.py  ?? scripts/test_autofill.py
AC1 timing x10 (ms): 68 71 72 72 78 80 92 94 94 102 → median 79 ms (< 300 ✓)
```
Probe table rerun:
```
uh run the boot strap test with pie test → run the bootstrap test with pytest
                                           - scripts/bootstrap.py (1.00 · "bootstrap")
                                           - scripts/test_bootstrap.py (1.00 · "bootstrap test")
open ~/.codex/config.toml        → unchanged, no block                     ✓
run the checks                   → expansion, no block                     ✓
run with --json output           → unchanged                               ✓
check the api-gateway.ts file    → unchanged                               ✓
start the dock er container      → start the Docker container              ✓
so, uh, run it                   → so, run it                              ✓
fix the main bug in the readme   → - README.md (1.00 · "readme")           ✓ (word now visible)
what is the voice prompt doing   → voice_prompt.py (1.00 · "voice prompt"), test_voice_prompt.py (0.91 · "the voice prompt") ✓
bad schema {"phonetic_fixes":["x"]} → stderr warning, "uh hi", exit 0      ✓
keep `a  b` and `f(x,,y)` as is  → keep `a b` and `f(x,y)` as is           ✗ R1
```

---

## Re-review 2 — 2026-11-20 — R1 only

**Verdict: APPROVE**

- **Fix:** the space-collapse and orphan-comma `re.sub`s now run inside `run(seg)` (`core/voice/autofill.py:53`), so they only reach text outside backticks. The final `.strip()` runs on the whole text (`:55`).
- **New test:** `test_backtick_whitespace_and_commas_untouched` (`scripts/test_autofill.py:108-109`) checks that ``run `a  b` and `f(x,,y)` now`` comes back unchanged.
- **Byte check** (run from an empty temp dir): input spans `` `a  b ,, uh   api` `` and `` `\t z  ` `` (double spaces, `,,`, a filler, an acronym and a tab) are **byte-identical** in the output, and the text outside them is still cleaned (the trailing `uh` is stripped).

### Checks (run in the worktree)
```
python3 -m unittest scripts/test_autofill.py → Ran 21 tests in 3.094s — OK
python3 scripts/test_bootstrap.py            → bootstrap self-check: OK     (exit 0)
python3 scripts/test_map_workspace.py        → codebase-map self-check: OK  (exit 0)

keep `a  b` and `f(x,,y)` as is   → keep `a  b` and `f(x,,y)` as is          ✓ (was ✗ R1)
uh  fix `uh  the api,,` api       → fix `uh  the api,,` API                  ✓
so, uh, run it                    → so, run it                               ✓ (F6 still holds)
uh run the boot strap test with pie test → run the bootstrap test with pytest
    - scripts/bootstrap.py (1.00 · "bootstrap") · - scripts/test_bootstrap.py (1.00 · "bootstrap test")  ✓ AC1
byte check: in spans == out spans → identical: True
```
I didn't rerun timing. The change only moves two regexes, and the last measured median was 79 ms.
