# Brief — T-07 · Codex native status line — worker `dev-voicehud-t07`

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `00-snapshot.md` (`~/.codex` row), `02-existing-flow.md` §2 Codex row, `03-implementation-plan.md` §3 (backup convention) + §4 T-07.
2. **Task:**
   - [ ] Backup: `TS=$(date +%Y%m%d-%H%M%S); mkdir -p ~/.ai-voice/backups/$TS/.codex && cp -a ~/.codex/config.toml ~/.ai-voice/backups/$TS/.codex/`. Record `$TS`.
   - [ ] Add `status_line = ["model-with-reasoning", "git-branch", "context-used", "five-hour-limit", "weekly-limit"]` **inside the existing `[tui]` table** (directly after `screen_reader_detection_done = true`). Do not add a second `[tui]` header. Do not change any other line. If `status_line` already exists, stop and report.
   - [ ] Validate: `python3 -c "import tomllib,os;d=tomllib.load(open(os.path.expanduser('~/.codex/config.toml'),'rb'));print(d['tui'])"`; `grep -c '^\[tui\]' ~/.codex/config.toml` = 1; `diff` vs backup shows only the one added line.
   - [ ] Live check: start Codex in a short-lived Herdr terminal (`hc run --bg --name cap-voicehud-codex --cwd /home/adroitminds/agent-workspace-kit-voice codex`), `hc read --lines 15 cap-voicehud-codex` to capture the bottom status line, then `hc kill` + `hc rm` it. Paste the captured lines. Do not send it any prompt.
3. **Inputs:** `handoff-gitsync-voicehud-t00.md`.
4. **Code pointers:** `~/.codex/config.toml` (392 bytes; `[tui]` table at the end). Item names were verified in the codex 0.171.0 binary.
5. **Output:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-dev-voicehud-t07.md` (herdr-protocol §3) with backup path, diff, TOML parse output and captured status line.
6. **Done when:** TOML parses, exactly one `[tui]`, diff is one added line, and the live Codex status line shows the configured items (or the handoff records exactly what it showed).
7. **Scope:** may write only `~/.codex/config.toml`, `~/.ai-voice/backups/<TS>/`, and the handoff. Must NOT touch `~/.codex/auth.json`, other `~/.codex` files, any repo file, or other home configs. Kill + rm the capture terminal.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "dev-voicehud-t07: <status>"`.
