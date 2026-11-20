# Brief — T-06 · Wire HUD into Claude + agy — worker `dev-voicehud-t06`

User approved (Q4: replace the broken Claude statusLine, keep the ponytail badge; Q5 home writes with backups). **Depends on T-03 DONE** (`~/.ai-voice/hud.py` installed by `core/voice/install.py`).

1. **Workspace:** plan folder `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/`. Read `00-snapshot.md` (`~/.claude` row: the current statusLine `node ~/.claude/statusline.js` → missing `/fcm/scripts/statusline.js`), `handoff-dev-voicehud-t05.md` + `review-T-05.md` (payload keys, the unverified Claude `rate_limits`), `03-implementation-plan.md` §3 + §4 T-06. Code: worktree `/home/adroitminds/agent-workspace-kit-voice`.
2. **Task:**
   - [ ] Back up `~/.claude/settings.json` and `~/.gemini/antigravity-cli/settings.json` per plan §3.
   - [ ] Edit with a Python script that does load → set only `statusLine` → dump (`indent=2`, keep key order). Claude: `{"type":"command","command":"python3 ~/.ai-voice/hud.py --engine claude"}`. agy: `{"command":"python3 <abs $HOME>/.ai-voice/hud.py --engine agy"}` (absolute path; agy doesn't expand `~` in imports, so don't rely on it here either) with `stack_with_default: false`. Prove that only `statusLine` changed: compare `set(keys)` and every other value against the backup.
   - [ ] **Verify the Claude `rate_limits` field names (open since T-05):** start an interactive Claude session in a short-lived Herdr terminal with `AI_VOICE_HUD_CAPTURE=1` in its env (`hc run --bg --name cap-voicehud-claude --cwd <worktree> sh -c 'AI_VOICE_HUD_CAPTURE=1 claude'`), send one harmless prompt ("say hi"), wait for the reply, then read `~/.ai-voice/cache/last-claude.json`. If `rate_limits` is present and the names differ from `rate_limits.five_hour.used_percentage` / `seven_day.used_percentage`: **stop and report to the Tech Lead** (hud.py is DONE in T-05, so the fix becomes a new ticket). If it's absent (e.g. API-key auth), record that, since `--` is the expected render. Do the same capture for agy.
   - [ ] Screen capture of the HUD in each CLI (`hc read --lines 6 cap-voicehud-<engine>`), then kill + rm the capture terminals.
   - [ ] Leave the broken `~/.claude/statusline.js` symlink in place (not ours to delete); just record it.
3. **Inputs:** `handoff-dev-voicehud-t03.md`, `handoff-dev-voicehud-t05.md`.
4. **Code pointers:** `core/voice/hud.py` (adapters at `adapt()`), `scripts/fixtures/hud/*.json`.
5. **Output:** `/home/adroitminds/agent-workspace-kit/docs/task-plans/cross-cli-voice-autofill-and-jarvis-hud/handoff-dev-voicehud-t06.md` with backup path, key-diff proof, captured payload top-level keys (sanitized; no emails/tokens/session IDs), the `rate_limits` verdict and the HUD screen captures.
6. **Done when:** both settings files parse; only `statusLine` differs from the backup; the HUD renders 2 lines in both CLIs with live values; the `rate_limits` question is answered with evidence.
7. **Scope:** may write `~/.claude/settings.json`, `~/.gemini/antigravity-cli/settings.json`, `~/.ai-voice/backups/`, `~/.ai-voice/cache/`, and short-lived `cap-voicehud-*` terminals. Must NOT edit repo files (hud.py is DONE), `~/.codex/*`, or any other setting key. No commits.

Print `DONE: <sub-task>` after each sub-task, and when finished run `hc send t128 "dev-voicehud-t06: <status>"`.
