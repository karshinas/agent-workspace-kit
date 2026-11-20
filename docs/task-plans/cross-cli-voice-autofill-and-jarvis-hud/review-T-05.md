# Review — T-05 hud.py renderer + tests — rev-voicehud-t01-t05

**Verdict: APPROVE** (no blocking defects; the nits below are optional and can be folded into T-06)

Scope read: `core/voice/hud.py` (115 lines), `scripts/test_hud.py`, `scripts/fixtures/hud/{claude,agy}.json`, `handoff-dev-voicehud-t05.md`, plan §3–§4. Accepted limit, not flagged: Claude `rate_limits` keys are unverified until T-06.

## Correctness against the fixtures (traced by hand)
- claude: model `Opus 5.5`, cwd basename `agent-workspace-kit-voice`, branch via git, CTX `used_percentage: null` → `--`, 5H/WK `--`. Matches the handoff output. ✓
- agy: 5H = 100 − 83.13 = 16.87 → `17%` green; WK = 100 − 15.02 = 84.98 → `85%` → red (≥ 85); CTX `0%`. Test asserts `17%`. ✓
- Thresholds match plan §4 (green < 60 ≤ amber < 85 ≤ red). ✓
- `{}`, `null`, `[1,2]`, garbage and empty stdin all reach `render` with a dict and give 2 lines. ✓
- Ponytail badge only for `--engine claude` (Lead amendment), and tested. ✓

## Findings (most severe first)

### 1. [Low] A newline in a payload string breaks the 2-line guarantee — `core/voice/hud.py:80`
`model.display_name` and the cwd basename go into line 1 unsanitized. A `\n` (or raw ESC sequence) in either gives 3+ lines or injected ANSI. Unlikely with today's payloads, but the guarantee in plan §3 is stated as absolute.
**Fix:** `l1 = " ".join(l1.split())` (or `.replace("\n", " ")`) before returning. Add one test with `"display_name": "a\nb"`.

### 2. [Low · simplification] Dead branch lookups — `core/voice/hud.py:43`
`worktree.branch` / `workspace.branch` appear in neither captured payload (the handoff says "no branch key in either payload"). That cuts against the plan's "No guessing field names".
**Fix:** delete the `"branch"` key from `adapt` and always use `git_branch(cwd)`. If T-06's capture after a real turn shows a branch key, add it back then.

### 3. [Nit] `Infinity` in the payload hides every field — `core/voice/hud.py:11-13`
`json.loads` accepts `Infinity`. `round(float('inf'))` raises `OverflowError`, which `clamp` doesn't catch, so `render` falls back to the all-`--` output. It still exits 0 with 2 lines, so this is safe, just lossy.
**Fix:** add `OverflowError` to the `except` tuple.

### 4. [Nit] A bad `--engine` exits 2 with no output — `core/voice/hud.py:89`
argparse raises `SystemExit(2)`, which isn't an `Exception`, so the `__main__` guard doesn't catch it. That only happens with a mistyped settings value, but it breaks "exit 0 always".
**Fix:** `except BaseException` in `__main__`, or `parse_known_args` with a default. Optional.

### 5. [Nit] Fixtures still carry the local username and plan tier — `scripts/fixtures/hud/claude.json:4,13-14`, `agy.json:2,12-13,56`
There are no emails, tokens or session IDs (✓ sanitized). The home path `/home/adroitminds/...` and `plan_tier: "Google AI Pro"` remain. The tests assert only the basename, so `/home/user/agent-workspace-kit-voice` would work. Optional.

### 6. [Nit] Each `run()` leaks a temp dir — `scripts/test_hud.py:13`
`tempfile.mkdtemp()` is never removed. Harmless.

## Performance
Every render does a Python startup plus one `git rev-parse` subprocess, because neither payload has a branch. The dev reports a 34 ms median and 70 ms max over 20 runs, which meets the < 50 ms median target. I didn't re-time it (see Checks). There's no network and the 0.5 s git timeout bounds the worst case. ✓

## Checks
Not run by this reviewer. The `PreToolUse:Bash` hook calls `python3 .agents/scripts/herdr_hook.py` by a relative path. After this session's cwd moved into the plan folder, every Bash call failed (`can't open file '.../cross-cli-voice-autofill-and-jarvis-hud/.agents/scripts/herdr_hook.py'`), and `cd` couldn't recover it.
- `python3 -m unittest scripts/test_hud.py` (worktree): **not run** (dev and Lead both report 5/5 OK)
- `python3 scripts/test_bootstrap.py`: **not run**
- `python3 scripts/test_map_workspace.py`: **not run**
- 20-run timing: **not run**
Approval rests on reading the code. The Lead should rerun the three commands before marking T-05 DONE.
