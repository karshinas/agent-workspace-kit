# 01 · Understanding — Cross-CLI Voice Cleanup + Autofill & Jarvis HUD

## The requirement, in my words
The user dictates prompts by voice into three coding CLIs: Claude Code, Antigravity (`agy`) and Codex. Dictated text comes out messy: misheard terms ("fast if I" → Fastify), lowercase acronyms, fillers ("uh", "like"), and vague file references ("the bootstrap test file"). They want:
1. **One shared voice layer** in `~/.ai-voice/`: a vocabulary of deterministic fixes, a short rules file the agents follow, and an `autofill.py` that cleans the text and resolves spoken file or symbol names against the current repo.
2. **A `/v <dictated text>` entry point** in all three CLIs that runs this layer.
3. **A two-line "Jarvis" status HUD** at the bottom of each CLI: model, repo/branch, and 10-block bars for context used, 5-hour limit and weekly limit.
4. **Safety:** never clobber existing config (especially `~/.gemini/config/GEMINI.md`), and never let a voice cleanup quietly turn into a destructive command.

## Objective
Same voice cleanup and same at-a-glance HUD, whichever engine is open.

## Inputs → outputs
| Piece | Input | Output |
|---|---|---|
| `autofill.py` | dictated text (argv or stdin), cwd = repo | cleaned text, then a `[Resolved Context]` block listing matched paths (path + match score), on stdout. Exit 0. |
| `/v` skill | `/v <text>` | agent runs `autofill.py`, then acts on the cleaned prompt. A destructive intent (rm, reset --hard, push --force, drop, delete branch) is restated and confirmed first, never run straight from dictation. |
| HUD (Claude, agy) | engine's status-line JSON on stdin | 2 lines with ANSI colour. L1: model · repo · branch. L2: `CTX ▰▰▰▱▱▱▱▱▱▱ 30%  5H … WK …`. |
| HUD (Codex) | native | `[tui] status_line` items. |

## Validations & edge cases
- Vocabulary replacements are whole-word and case-insensitive, and they never change text inside backticks or quotes the speaker intended literally.
- The repo walk respects `.gitignore` (uses `git ls-files` when inside a repo, else a plain walk skipping `.git`, `node_modules`, `.venv`). Max depth 4. Hard cap on file count so large repos stay fast (< 300 ms target).
- No match → no `[Resolved Context]` block. Never invent a path.
- Outside a git repo → cleanup still runs, autofill section skipped.
- Missing or invalid `vocabulary.json` → warn on stderr, pass the text through unchanged, exit 0. Dictation must never be lost.
- HUD: missing fields (no rate limits on API-key auth, no git) render `--`, never crash. Values are clamped to 0–100. Narrow terminals are not handled in v1 (noted in the plan).
- Config edits are idempotent (re-running adds nothing twice) and back up the original first.

## Acceptance criteria
1. `python3 ~/.ai-voice/autofill.py "uh run the boot strap test with pie test"` prints the corrected text and a `[Resolved Context]` with `scripts/test_bootstrap.py` when run in this repo.
2. `/v …` is available and works in Claude Code, agy and Codex (manual check in each, recorded with a screenshot or terminal capture).
3. Claude and agy show the 2-line HUD with live values. Codex shows its native items.
4. `~/.gemini/config/GEMINI.md` keeps its first 52 lines byte-identical (verified by diff against the backup).
5. Every touched home config has a timestamped backup, and a documented one-command restore exists.
6. Unit tests for `autofill.py` and the HUD renderer pass. Repo check commands still pass.
7. A one-page vocabulary cheat sheet exists.

## Design reference
None (AGENTS.md: "Design reference: none"). The HUD layout is defined in text above. No screenshots to map.

## Assumptions (to confirm at the go gate, not silently taken)
- A1: "Jarvis-style" means the 2-line ANSI layout described above, not voice output or animation.
- A2: The always-on cleanup rules (loaded in every session) are wanted, not only behind `/v`. They cost context tokens on every turn, so RULES.md stays under ~40 lines.
- A3: The current broken Claude status line (`/fcm/scripts/statusline.js`, missing) can be replaced. The ponytail badge is kept on the HUD.
