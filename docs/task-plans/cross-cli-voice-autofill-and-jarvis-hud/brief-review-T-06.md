# Brief — Review T-06 — worker `rev-voicehud-t06`

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `brief-T-06.md`, `handoff-dev-voicehud-t06.md`.
2. **Task:** review the home-config changes, read-only:
   - [ ] For `~/.claude/settings.json` and `~/.gemini/antigravity-cli/settings.json`: compare against `~/.ai-voice/backups/20261120-221411/` with a Python key-by-key diff. Only `statusLine` may differ. Check formatting and key order are preserved well enough that the user's other settings are intact.
   - [ ] Tech Lead observation to weigh: the live agy file now has `statusLine = {"type": "", "command": …}` and no `stack_with_default`, although the handoff says `stack_with_default: false` was written. Did agy normalize it on save (omitempty), and does it matter?
   - [ ] Pipe both cached live payloads (`~/.ai-voice/cache/last-{claude,agy}.json`) through `python3 ~/.ai-voice/hud.py --engine <e>` and confirm 2 lines with sane values. **Do not paste the payload contents** (they contain session IDs/email); paste only the HUD output and the top-level key list.
   - [ ] Restore dry run: copy the backups into a temp dir, never into `~`.
3. **Inputs:** `handoff-dev-voicehud-t06.md`.
4. **Code pointers:** `core/voice/hud.py` (DONE, read-only).
5. **Output:** `review-T-06.md`: `APPROVE` | `CHANGES REQUESTED`, findings, pasted command output.
6. **Done when:** the review is written and the commands have actually run.
7. **Scope:** read-only everywhere except `review-T-06.md` and temp dirs.

When finished, run `hc send t128 "rev-voicehud-t06: <verdict>"`.
