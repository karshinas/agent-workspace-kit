# Review — T-07 Codex native status line — rev-voicehud-t01-t05

**Verdict: APPROVE**

Scope read: `brief-T-07.md`, `handoff-dev-voicehud-t07.md`, `~/.codex/config.toml` and its backup (read-only).

## Verified
- Backup exists: `~/.ai-voice/backups/20261120-213935/.codex/config.toml` (392 bytes, mode 600, mtime 13:38, i.e. before the edit). Live file is 496 bytes, still mode 600.
- The diff is exactly one added line, inside `[tui]`, which is the last table in the file (line 19). Nothing else changed.
- The TOML parses, and `[tui]` appears exactly once.
- Item names: the dev verified them against the codex 0.171.0 binary. I didn't re-verify that.
- Side effect of the dev's live check: a Codex instance received the hc preamble and ran ~20 s with bypass in the voice worktree. The worktree has **no tracked modifications** (`git diff --stat HEAD` empty; `git status` shows only T-02's two untracked files). So it changed no repo file.

## Findings
### 1. [Nit · informational] The limit items render as one "monthly 96% left" segment
The captured live line shows `monthly 96% left` instead of separate 5-hour/weekly segments. This most likely depends on the account plan (Codex shows the window the plan has). It isn't a config defect. T-08's cheat sheet / HUD legend should describe it as the "plan limit window", not promise "5H/WK" for Codex, and T-09 should accept that.

### 2. [Nit · process] The `hc run … codex` template auto-sends a prompt
That made Codex start working during a "don't prompt it" check. It caused no harm (see above). For T-09's live checks, launch Codex without the worker template, or expect the preamble. A session record may exist under `~/.codex/sessions/` (not inspected; out of scope).

## Checks (actually run)
```
$ diff ~/.ai-voice/backups/20261120-213935/.codex/config.toml ~/.codex/config.toml
20a21
> status_line = ["model-with-reasoning", "git-branch", "context-used", "five-hour-limit", "weekly-limit"]

$ python3 -c "import pip._vendor.tomli as t;print(t.loads(open('$HOME/.codex/config.toml').read())['tui'])"
{'screen_reader_detection_done': True, 'status_line': ['model-with-reasoning', 'git-branch', 'context-used', 'five-hour-limit', 'weekly-limit']}

$ grep -c '^\[tui\]' ~/.codex/config.toml
1
$ grep -n '^\[' ~/.codex/config.toml | tail -1
19:[tui]
```
Worktree checks: see review-T-02.md (test_autofill 13 OK, test_bootstrap OK, test_map_workspace OK).
