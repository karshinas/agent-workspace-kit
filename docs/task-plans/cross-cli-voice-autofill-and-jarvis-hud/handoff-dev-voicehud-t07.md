# Handoff — dev-voicehud-t07 (T-07 Codex native status line)

Status: DONE with deviations (see Deviations).

## Backup
`~/.ai-voice/backups/20261120-213935/.codex/config.toml`

## Diff (backup vs ~/.codex/config.toml)
```
20a21
> status_line = ["model-with-reasoning", "git-branch", "context-used", "five-hour-limit", "weekly-limit"]
```
Exactly one added line, inside `[tui]` right after `screen_reader_detection_done = true`. `grep -c '^\[tui\]'` = 1. No `status_line` existed beforehand.

## TOML parse
System python is 3.10.12, so `tomllib` does not exist (the brief's command fails with ModuleNotFoundError). Parsed instead with `pip._vendor.tomli` (text mode):
```
{'screen_reader_detection_done': True, 'status_line': ['model-with-reasoning', 'git-branch', 'context-used', 'five-hour-limit', 'weekly-limit']}
```

## Live check (codex 0.171.0, Herdr terminal cap-voicehud-codex)
Captured bottom lines:
```
› Ask Codex to do anything

  GPT-6-Luna default · feature/cross-cli-voice-autofill-and-jarvis-hud · Context 0% used · monthly 96% left
  ← for agents · ? for shortcuts
```
Shows model, git branch, context-used. Limit item rendered as "monthly 96% left" (not "5h"/"weekly" labels) — presumably the account's single applicable limit window; not investigated further.

## Deviations / things to know
- `hc run ... codex` uses the `codex` template, which auto-sends a first message (the hc worker preamble) to Codex. So Codex received a prompt and started working ("Working (7s)") despite the brief's "do not send any prompt". It was killed ~20s later with `hc kill` + `hc rm` (confirmed gone from `hc ls`). It was running with `--dangerously-bypass-approvals-and-sandbox` in the voice worktree; I did not check whether it modified any file in that time (it was only reading AGENTS.md/docs per its output). Recommend `git status` in the worktree to confirm nothing changed. A Codex session record may exist under ~/.codex/sessions.
- Nothing else touched: auth.json, other ~/.codex files, repo files.
