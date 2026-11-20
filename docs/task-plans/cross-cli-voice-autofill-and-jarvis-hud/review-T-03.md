# Review — T-03 · rev-voicehud-t03

**Verdict: CHANGES REQUESTED.** Two findings must be fixed (F1, F2). The rest is small and the code is already minimal.

Scope: `core/voice/install.py`, `core/voice/SKILL.md`, `scripts/test_install.py` (untracked in the worktree), plus `brief-T-03.md`, `handoff-dev-voicehud-t03.md`, `review-T-04.md` follow-ups and the PROGRESS CHECKPOINT. This was read-only. The probes ran a **copy** of `core/voice/` against temp HOMEs under the session scratchpad, so the real `~` was never touched.

## What checks out
- **Idempotent:** a second run prints all `unchanged` and creates no backup dir. The unit test covers this, and so did my probe.
- **Backup before write, none when unchanged:** `put()` at `install.py:22-36` only backs up when `old != data`.
- **Block replace vs append:** I changed RULES.md in the copy and re-ran. The Codex block was replaced in place, with one `ai-voice:begin` and the user's `mine` line kept. RULES.md changes reach the inlined Codex block.
- **GEMINI path** is generated from `$HOME` (`:61`). The target-exists check (`:53`) runs before the block is written, so the review-T-04 follow-up is met. One caveat: it is an `assert`, which `python -O` strips.
- **`HOME` honoured** (`:16`). The script never touches `settings.json` or `config.toml`.
- **Modes:** `autofill.py` and `hud.py` are 755. An existing `~/.codex/AGENTS.md` at 600 stays 600, because `write_bytes` keeps the mode and `copy2` keeps it on the backup.
- **Test** uses only a `TemporaryDirectory` HOME through a subprocess env, so it is safe.

## Findings

### F1 · [Medium · data loss] Two changing runs in the same second overwrite the first backup — `install.py:19-20,28-30`
The backup dir name has 1-second resolution, and `shutil.copy2` overwrites a backup that is already there. In my probe, run 1 backed up the user's original `~/.codex/AGENTS.md` (`mine\n`). Runs 2–4 happened in the same second after RULES.md edits and landed in the same `backups/20261120-220709/`. The backup now holds `mine\n\n<!-- ai-voice:begin -->…`, so **the pre-install original is gone**. This is easy to hit from a script or test loop, and the backup is the only restore path in plan §3.
**Fix:** never overwrite a backup. Either skip the copy if `bk.exists()` (the first backup in a dir is the oldest state, so that is safe), or make `ts` unique (add `%f` or use `mkdir` with `exist_ok=False` plus a suffix). Add a test: run → change source → run in the same second → the backup still equals the original.

### F2 · [Medium · safety] `/v` shells the raw text inside double quotes — `SKILL.md:9`
`python3 ~/.ai-voice/autofill.py "<text>"` puts user text inside double quotes. Backticks, `$(…)`, `$VAR` and `"` in the text get expanded or executed by the shell **before** autofill sees it. That runs before any destructive-action guard. RULES.md itself expects backticks in input. Example: `/v explain $(rm -rf build)`.
**Fix:** pass the text on stdin with a quoted heredoc. `autofill.py:117` already reads stdin when there are no args:
```
python3 ~/.ai-voice/autofill.py <<'VOICE_EOF'
<text>
VOICE_EOF
```

### F3 · [Low] Malformed markers are silently reported as `unchanged` — `install.py:41-42`
If both markers exist but `end` comes before `begin` (or the file has a stray marker), `re.sub` matches nothing, so the rules are **not** wired and the line says `unchanged`. I reproduced this in a temp HOME. Fix: use `re.subn` and raise (or append) when `n != 1`. That also catches duplicate blocks.

### F4 · [Nit] It creates engine homes for engines that aren't installed — `install.py:56-63`
On an empty HOME it creates `~/.gemini/` and `~/.codex/`. That's harmless on this machine. Optional: skip an engine whose root dir is missing and print `skipped`. Don't change it unless the Lead wants portability.

### F5 · [Nit · test gap] `test_install.py` doesn't cover the replace path
There's no case with a pre-existing block, or with RULES.md changing between runs (single marker, user text kept). F1's new test can cover this too. Also assert `hud.py` is executable, not just `autofill.py` (`:29`).

`SKILL.md` is otherwise clear and short. It forbids acting on the raw text and points to the confirm/destructive guard. Optional: add a line saying what to do if autofill fails (fall back to the raw text and tell the user).

## Check output (run by me in `/home/adroitminds/agent-workspace-kit-voice`)
```
$ python3 -m unittest scripts/test_install.py
Ran 1 test in 0.113s
OK
$ python3 scripts/test_bootstrap.py
bootstrap self-check: OK
$ python3 scripts/test_map_workspace.py
codebase-map self-check: OK
$ git status --short
?? core/voice/SKILL.md
?? core/voice/install.py
?? scripts/test_install.py
```
Probe evidence (temp HOME, copied src):
```
F1: head backups/20261120-220709/.codex/AGENTS.md -> "mine" / "" / "<!-- ai-voice:begin -->"   (original was "mine\n" only)
F3: CLAUDE.md with end-before-begin -> "unchanged .../.claude/CLAUDE.md", file unchanged, no rules import
modes: AGENTS.md 600 kept; hud.py/autofill.py 755
```
**Not run:** the live `/v` sessions in the engines (that's out of my read-only scope; the handoff has the evidence).

---

## Re-review (2026-11-20, rev-voicehud-t03): CHANGES REQUESTED (test-only, 1 small fix; code APPROVED)

Re-checked `install.py`, `SKILL.md`, `test_install.py` (all still untracked) against `amendment-T-03.md`. F1–F5 are fixed correctly in the code:
- **F1** `install.py:31`: an existing backup is never overwritten. Probe: 4 changing runs in the same second leave `backups/<ts>/.codex/AGENTS.md` = `mine\n` (the original).
- **F2** `SKILL.md:9-14`: quoted `<<'VOICE_EOF'` heredoc plus the autofill-failure fallback line. The installed `~/.claude/skills/v/SKILL.md` is byte-equal to the source.
- **F3** `install.py:44-49`: probe with end-before-begin prints `error …/CLAUDE.md: malformed ai-voice block`, `rc=1`, and `cmp` shows the file is untouched. The test covers the reversed, duplicate and stray-begin cases.
- **F4** `install.py:69-72`: `skipped gemini/codex (not installed)`, and no dirs are created.
- **F5**: the replace-path test and the `hud.py` +x assert are present.

### R1 · [Medium · flaky test] `test_backup_never_overwritten` fails about 7% of runs (`scripts/test_install.py:171-172`)
When run 2 lands in a **new** second, it rightly makes a second backup dir holding the pre-run-2 state (`original\n\n<!-- ai-voice:begin -->…`). The test asserts that **every** backup equals `original\n`, so it fails. The code is right and the assertion is wrong.
Evidence: `for i in 1..40: python3 -m unittest scripts.test_install.InstallTest.test_backup_never_overwritten` → **3/40 failures**.
**Fix:** assert only the oldest backup:
```python
bks = sorted((h / ".ai-voice/backups").glob("*/.codex/AGENTS.md"))
self.assertEqual(bks[0].read_text(), "original\n")
```
That is correct in both timings. It exercises the same-second path whenever the two runs share a second, which is most runs.

### Checks (run by me, worktree)
```
$ python3 -m unittest scripts/test_install.py
Ran 5 tests in 0.543s
OK
$ python3 scripts/test_bootstrap.py
bootstrap self-check: OK
$ python3 scripts/test_map_workspace.py
codebase-map self-check: OK
$ (40× test_backup_never_overwritten)
backup test failures: 3/40
```
The probes ran only on a copied `core/voice/` with a scratchpad `HOME`, which was removed afterwards. **Not run:** the live `/v` injection probe (I relied on the handoff for it). I note that its evidence comes from Claude's own description, not from the raw tool call.
After R1 is fixed, no further review is needed: the Lead can verify it with the 40× loop.
