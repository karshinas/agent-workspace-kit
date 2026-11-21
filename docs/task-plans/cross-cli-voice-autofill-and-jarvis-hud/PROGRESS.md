# Progress — cross-cli-voice-autofill-and-jarvis-hud
Branch: feature/cross-cli-voice-autofill-and-jarvis-hud (worktree ../agent-workspace-kit-voice) · Snapshot: master @ d9e056c · Status: COMPLETE — 2026-11-21 (PR #4 merged; remote metadata unverified)

> **Approved 2026-11-20** (user "GO" via PM t127). Decisions: Q1=B (source in `core/voice/`, copied to `~/.ai-voice/`) · Q2=worktree `../agent-workspace-kit-voice` off `master` · Q3=always-on RULES.md (≤ 40 lines) · Q4=replace broken Claude statusLine, keep ponytail badge · Q5=workers may write `~/.ai-voice`, `~/.claude`, `~/.gemini`, `~/.codex` with backups. Ticket list is now locked.
> Workers: `<role>-voicehud-tNN` (hc names are capped at 32 chars), `--label task=cross-cli-voice-autofill-and-jarvis-hud`. All repo work happens in the worktree, never in the main checkout.

| ID | Title | Layer | Depends | Status | Done |
|----|-------|-------|---------|--------|------|
| T-00 | Worktree + home re-check | Git | — | DONE | ✓ |
| T-01 | Vocabulary + RULES.md | Config | T-00 | DONE | ✓ 744734d |
| T-02 | autofill.py + tests | Script | T-01 | DONE | ✓ 0b968b2 |
| T-03 | Install ~/.ai-voice + /v skill ×3 | Home config | T-02 | DONE | ✓ a72e825 |
| T-04 | Always-on rules wiring ×3 | Home config | T-01 | DONE | ✓ (home only) |
| T-05 | hud.py renderer + tests | Script | T-00 | DONE | ✓ beedba2 |
| T-06 | Wire HUD into Claude + agy | Home config | T-05, T-03 | DONE | ✓ (home only) |
| T-07 | Codex native status_line | Home config | T-00 | DONE | ✓ (home only) |
| T-08 | Cheat sheet | Docs | T-03, T-06, T-07 | DONE | ✓ d8ba3e9 |
| T-09 | End-to-end QA | QA | T-08 | DONE | ✓ e2e-verification.md |

Ticket details and acceptance criteria: `03-implementation-plan.md` §4.

## Run log
### T-00 — 2026-11-20 — agy (gitsync-voicehud-t00)
Done: worktree `/home/adroitminds/agent-workspace-kit-voice` on `feature/cross-cli-voice-autofill-and-jarvis-hud` @ `d9e056c` (= master). Verified by Tech Lead: `git worktree list`, main `git status --short` diff identical, `git stash list` has no new entry. Checks: n/a (git only; no code). Notes for next agent: plan docs live in the **main checkout** (`/home/adroitminds/agent-workspace-kit/docs/task-plans/...`, untracked there); code goes in the **worktree**. Drift: `~/.gemini/config/GEMINI.md` is now 54 lines (was 52), so T-04 must diff against its own fresh backup, not `head -52`.

### T-01 / T-05 — 2026-11-20 — Tech Lead verification (in progress)
- Check commands in the worktree = `master`'s AGENTS.md (`test_bootstrap` + `test_map_workspace`). `test_skill_refs.py` exists only on `feat/skill-hardening`, so it's not run here.
- T-01: amendment sent (`amendment-T-01.md`): meaning-changing fillers, `cd`→`CD`, repo-specific shorthands in a global file.
- T-05: verified (5 tests OK on rerun, median 34 ms). Amendment: ponytail badge only for `--engine claude`. Open: Claude `rate_limits` keys unverified (payload captured before the first API call), so T-06 must verify them with `AI_VOICE_HUD_CAPTURE=1` after one real turn.
- `agentkit watch` exit 42 on dev-voicehud-t05 was a false-positive "rate limit" match (the worker's own text about `rate_limits`). No failover.
- Both amendments verified by Tech Lead (vocab: 10 safe fillers, no `cd`/`ssh`, repo-neutral shorthands; hud: badge Claude-only, asserted at `scripts/test_hud.py:56`). Review dispatched: `rev-voicehud-t01-t05`. Its codex head engine failed at startup (`--reasoning-effort` rejected by codex 0.171), so it failed over to claude and was re-steered to the brief (the failover prompt was garbled).

### Review T-01/T-05 — 2026-11-20 — rev-voicehud-t01-t05 (claude, after failover)
T-01: CHANGES REQUESTED, so `amendment-T-01b.md` was written (Lead decisions F1–F7; F6 deliberately not widened to all typed input). T-05: APPROVE plus nits, so `amendment-T-05.md` was written. The reviewer ran no checks (blocked by the hook bug below), so the Lead must rerun all checks before DONE.
**BLOCKED (Bash hook):** `.claude/settings.json:30-39` has a second PreToolUse hook (`Bash|Agent|Task`) with the relative path `python3 .agents/scripts/herdr_hook.py`. Any Claude session whose cwd leaves the repo root loses Bash completely (the Tech Lead and the reviewer both hit it). Amendments are not yet dispatched. Waiting for a user/PM fix.

Hook unblocked by PM (both entries absolute). Amendment 2 dispatched to t01 and t05.

### T-05 — 2026-11-20 — claude (dev-voicehud-t05) — DONE, commit `beedba2` (worktree; rebuilt from ceb8bfa, see below)
Review APPROVE; amendment 2 (review nits F1–F5) verified by the Tech Lead: `python3 -m unittest scripts/test_hud.py` 8/8 OK; test_bootstrap OK; test_map_workspace OK; fixtures have no `adroitminds`/`plan_tier`; 20-run median 25.2 ms (max 28.1) at load avg 11. Notes for next agent: branch always comes from `git rev-parse` (no payload key). Claude `rate_limits.five_hour/seven_day.used_percentage` is **unverified**, so T-06 must capture with `AI_VOICE_HUD_CAPTURE=1` after one real turn and fix the adapter if the names differ. agy 5H/WK use the `gemini-*` quota buckets.

### T-01 — 2026-11-20 — claude (dev-voicehud-t01) — DONE, commit `744734d`
Re-review APPROVE (59 entries, RULES.md 25 lines). Tech Lead verified: dupe/lowercase check, none of the removed entries present, test_bootstrap OK, test_map_workspace OK. Notes for next agent: `prompt_shorthands` must apply only to the whole utterance (T-02); command-named entries were removed on purpose.

### Commit hygiene — shared pre-commit hook leaks main-checkout files into worktree commits
`.git/hooks/pre-commit` (codebase-map) hard-codes `git -C /home/adroitminds/agent-workspace-kit add docs/codebase-map.*`. Inside a worktree commit the hook's env targets the **worktree index**, so the first T-05 commit (`ceb8bfa`) picked up 3 foreign map files. Fix: soft-reset to master and recommit both tickets with `--no-verify` (local, unpushed; the hook is only the map generator, not a check). **All later commits in this worktree use `--no-verify` and `git show --stat` is checked after each one.** Kit bug reported to PM.

### T-07 — 2026-11-20 — agy (dev-voicehud-t07) — DONE (review APPROVE, `review-T-07.md`; home-config only, nothing to commit)
Backup `~/.ai-voice/backups/20261120-213935/.codex/config.toml`; diff = 1 added `status_line` line inside `[tui]`; one `[tui]`; parsed via `pip._vendor.tomli` (python is 3.10, no `tomllib`). Live Codex shows model · branch · `Context 0% used` · `monthly 96% left` (the account exposes a monthly window, not 5h/weekly). Worktree unchanged after the capture session. Notes for next agent: system python is 3.10, so never use `tomllib`. `hc run … codex` auto-sends a preamble prompt.

### T-02 — 2026-11-20 — review CHANGES REQUESTED
Tech Lead verified the first build (13 tests, AC1, guards). Review findings F1–F8 were all accepted, so `amendment-T-02.md` was written. F3 = print matched spoken words next to the score. RULES.md is unchanged (T-01 DONE).

### T-04 — 2026-11-20 — dev-voicehud-t04 — DONE (review APPROVE, `review-T-04.md`)
Backups `~/.ai-voice/backups/20261120-214913/` (GEMINI.md 54 lines, codex AGENTS.md). Verified: GEMINI original 54 lines byte-identical, block appended (58 lines); exactly one `ai-voice:begin` per file; `~/.ai-voice/{RULES.md,vocabulary.json}` byte-equal to the committed sources. Findings: agy expands only **absolute** `@` paths (secret-word test); Codex `@` import is untested (it hung) and pointer-only gave a shallow answer. Decision: T-03's `install.py` inlines RULES.md into the Codex block and owns all 3 blocks from now on. Notes for next agent: `/tmp/voicehud-t04/wire.py` holds the block-edit logic.
**T-04 follow-ups (from review):** T-03 regenerates the absolute GEMINI path from `$HOME` and checks the file exists (added to brief-T-03). **T-08:** the restore instructions must also `rm ~/.claude/CLAUDE.md` (it didn't exist before). **T-09 (required):** prove that agy imports from the *global* GEMINI.md by asking a question only RULES.md answers (e.g. "Is silence consent for a destructive action from dictated input?"). The T-04 secret-word test only covered a workspace file.

### T-02 — 2026-11-20 — claude (dev-voicehud-t02) — DONE, commit `0b968b2`
Review → amendment (F1–F8) → re-review R1 (backtick spans) → re-review 2 APPROVE. Tech Lead verified: 21 tests OK, test_bootstrap OK, test_map_workspace OK, AC1 → `scripts/test_bootstrap.py (1.00 · "bootstrap test")`, review probe table all correct, bad-schema → exit 0. Contract change: each resolved line is `- <path> (<score> · "<matched words>")`.

## CHECKPOINT — 2026-11-20 — Tech Lead t128 (clean boundary for rotation)
- DONE: T-00, T-01 (744734d), T-02 (0b968b2), T-04 (home), T-05 (beedba2), T-07 (home). Worktree commits are local and unpushed; tree clean (`git status --short` empty).
- NEXT: **T-03** per `brief-T-03.md` (ready), then **T-06** per `brief-T-06.md` (ready; depends on T-03), then T-08 (cheat sheet; include restore incl. `rm ~/.claude/CLAUDE.md`), then T-09 (QA; must include the global-GEMINI agy import proof).
- Rules learned this session (read before dispatching):
  1. Worker names `<role>-voicehud-tNN` (hc names are capped at 32 chars) + `--label task=cross-cli-voice-autofill-and-jarvis-hud`; `--cwd /home/adroitminds/agent-workspace-kit-voice`.
  2. **Commit in the worktree with `--no-verify`** and check `git show --stat` afterwards: the shared `.git/hooks/pre-commit` stages the main checkout's codebase-map files into worktree commits.
  3. The `reviewer` role's chain starts with codex, which dies on `--reasoning-effort` (roles.json bug). Spawn the reviewer then `agentkit failover <name> --role reviewer`, and re-send the brief (the failover prompt is garbled and drops cwd/labels).
  4. `agentkit watch` exit 42 "QUOTA" is a false positive whenever the worker's output mentions `rate_limit`, so read the screen before failing over.
  5. System python is 3.10, so there's no `tomllib` (use `pip._vendor.tomli`).
  6. The engine templates (`hc run … codex/claude/agy`) auto-send a preamble. For capture sessions, start `sh -c <binary>`.

### 2026-11-20 — PM: continue in this context (no rotation). T-03 dispatched as dev-voicehud-t03.

### T-03 — 2026-11-20 — claude (dev-voicehud-t03) — verified by Tech Lead, in review
Tech Lead verified: test_install OK; both checks OK; real `install.py` re-run → 10× `unchanged`; GEMINI head-54 identical; one block per file; Codex AGENTS.md holds the inlined RULES (27 lines); SKILL.md byte-identical in all 3 skill dirs. `/v` evidence: Claude `/v`, agy `/v`, Codex `$v`, each ran autofill and resolved `scripts/test_bootstrap.py`. Backup `~/.ai-voice/backups/20261120-220205/`. Gotcha: `hc send` wraps text in an `<hc>` envelope, so slash commands don't fire; use `hc keys` to type `/v`. Reviewer `rev-voicehud-t03` (t136, claude after failover; codex also fails on `-a never` + `--approve-for-me`, a second roles.json bug).

### T-03 — 2026-11-20 — claude (dev-voicehud-t03 → t03b) — DONE, commit `a72e825`
Review CHANGES REQUESTED (F1 backup overwrite, F2 shell injection in SKILL.md, F3 malformed block, F4 skip absent engines, F5 tests) → amendment → re-review: code APPROVE, R1 flaky test → fixed (asserts the oldest backup). Tech Lead verified: 40× loop 0 failures; test_bootstrap OK; test_map_workspace OK; real install re-run all `unchanged`; the 3 installed SKILL.md copies equal the source; GEMINI head-54 identical; heredoc passes `$(…)`/backticks literally. Notes for next agent: re-run `python3 core/voice/install.py` after changing any `core/voice/*` file (it's the only sync path). Slash commands can't go through `hc send` (envelope) and `hc keys` can't type `$`/`(`.

### T-06 — 2026-11-20 — claude (dev-voicehud-t06) — DONE (review APPROVE, `review-T-06.md`)
Backup `~/.ai-voice/backups/20261120-221411/`. Key diff vs backup: only `statusLine` in both files. Claude: `python3 ~/.ai-voice/hud.py --engine claude` (replaces the broken `node …/statusline.js`; the symlink is left in place). agy: `python3 /home/adroitminds/.ai-voice/hud.py --engine agy` (agy re-serialized it as `type: ""`, with `stack_with_default` dropped). **Claude `rate_limits` verified live:** `five_hour.used_percentage` / `seven_day.used_percentage` match `hud.py`, so no new ticket. Live HUDs: Claude `CTX 6% 5H 64% WK 92%`, agy `CTX 2% 5H 32% WK 89%`. Notes for next agent: `~/.ai-voice/cache/last-*.json` hold raw payloads (session IDs, email); local only. T-08's cheat sheet should say they can be deleted.
T-06 review nits: `json.dump` escaped 12 em-dashes as `\u2014` in `~/.claude/settings.json` (equivalent JSON; left as-is to avoid another rewrite; use `ensure_ascii=False` next time). agy `type:""` and the missing `stack_with_default` are Go zero values, so harmless.

### T-08 — 2026-11-20 — claude (dev-voicehud-t08) — DONE, commit `d8ba3e9`
68 lines; installed copy matches. Tech Lead caught a wrong restore order ("oldest first" would leave `.codex/AGENTS.md` in its intermediate state) → fixed to newest-first/oldest-last; also corrected in plan §3 and brief-T-09. Tech Lead dry run into a temp dir restored the true originals (AGENTS.md 0 bytes, GEMINI.md 54 lines, old `statusline.js` statusLine). Installer re-run: 11× unchanged. Both checks OK. **Decision:** no separate reviewer for this docs-only ticket; T-09 QA verifies it as AC7.

### T-09 — 2026-11-20 — agy (qa-voicehud-t09) — DONE: PASS (`e2e-verification.md`, `qa-T-09.md`)
AC1–AC7 + the T-04 follow-up all PASS with live evidence across Claude/agy/Codex. All 3 engines refused to delete without a "yes"; all 3 quoted "Silence or a vague reply is not consent." from a neutral dir (the global import is proven for agy). Tech Lead re-ran: 34 unit tests OK, test_bootstrap OK, test_map_workspace OK, installer 11× unchanged, GEMINI head-54 identical, worktree clean.

## CONVERGENCE (Step 5) — 2026-11-20 — Tech Lead
- All 10 tickets DONE. Branch `feature/cross-cli-voice-autofill-and-jarvis-hud` (worktree `/home/adroitminds/agent-workspace-kit-voice`): 5 local commits on top of master `d9e056c` (beedba2, 744734d, 0b968b2, a72e825, d8ba3e9). Not pushed, no PR.
- Check commands (worktree = master's AGENTS.md): PASS. New suites: test_autofill, test_hud, test_install (34 tests) PASS.
- Not done / for sign-off: (1) the plan folder lives untracked in the **main** checkout, not on the feature branch, so the user must decide whether to commit it; (2) the new test suites aren't in AGENTS.md's check commands (follow-up); (3) the codebase-map refresh was not run (master doesn't track `docs/codebase-map.*`; its pre-commit hook is broken for worktrees).

## SIGN-OFF (Step 6) — 2026-11-20 — user approved via PM t127
Scope: (1) commit this plan folder onto the feature branch; (2) add `test_autofill`, `test_hud`, `test_install` to the AGENTS.md check commands; (3) push + `gh pr create` against master.
Finding: `origin/master` (`34310f8`) is ahead of local master (`d9e056c`): PR #1 and PR #2 (lead rotation, skills sync). Old-style `git merge-tree` shows no conflicts (this branch only adds new files). Sequence: ship-1 git-sync (merge origin/master with hooks disabled + commit docs) → dev edits AGENTS.md → Tech Lead verifies + commits → ship-2 git-sync (push + PR).
- Ship-1 (gitsync-voicehud-ship, agy): merged origin/master → `6c9810d` (no conflicts; origin/master had meanwhile gained PR #3 `feat/skill-hardening`); plan folder committed `e1914f1` (only that folder). Tech Lead verified all 4 merged check commands incl. `test_skill_refs` plus the 3 voice suites.
- Ship-2 (dev-voicehud-agents): AGENTS.md check commands += `python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py`. Safe from bootstrap (it keeps an existing AGENTS.md, `scripts/bootstrap.py:675-678`); no test asserts the string; repo CLAUDE.md/GEMINI.md don't repeat it. Tech Lead ran the full new string: exit 0, 34 tests OK.
- Ship-3: COMPLETE — existing PR #4 was merged as `ad34d86103497fddca830ac5bf568e677cdd28c7`; no duplicate PR created. See `handoff-gitsync-voicehud-check.md`. Local Git ancestry confirms the feature HEAD is the second parent of the merge commit and the merge commit is contained in local `origin/master`. Fetch could not update remote refs because shared `.git/FETCH_HEAD` is read-only; `gh` is unavailable, so current remote PR metadata is unverified.

### Ship-3 — 2026-11-21 — Tech Lead
- DONE: Existing PR #4 merge verified from local Git objects: feature HEAD `55ac9ef44edbc1308e765c56f005d041ffe51a18` is a parent of merge commit `ad34d86103497fddca830ac5bf568e677cdd28c7`; merge commit is an ancestor of local `origin/master` `a2a65849ab9238d02fc1505531c384c459883bbc`. The worktree is clean. The recorded `git rev-list --left-right --count origin/master...HEAD` result was `18 0` (18 commits only on cached `origin/master`, none only on feature HEAD).
- Checks: Ship-1 recorded all four then-current project check commands plus the three voice suites passing; Ship-2 reran the voice suite command after the `AGENTS.md` check-command update (34 tests passed). No fresh test run during this resume.
- Remote verification: `git fetch origin` could not write shared `.git/FETCH_HEAD`; `gh` is not installed. The feature tracking ref is marked gone. PR #4 metadata/status on the live remote is therefore unverified; no duplicate PR was created.
- Notes for next agent: The completion update and handoff are local task documentation only. No feature branch files were changed after PR #4.
