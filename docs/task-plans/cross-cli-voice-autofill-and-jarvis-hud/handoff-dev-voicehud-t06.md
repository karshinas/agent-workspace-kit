# Handoff — dev-voicehud-t06 (T-06) — DONE

No repo files edited, no commits. Home files written: `~/.claude/settings.json`, `~/.gemini/antigravity-cli/settings.json`, `~/.ai-voice/cache/` (new, holds the captures), backup dir.

## Verified
- **Backup:** `/home/adroitminds/.ai-voice/backups/20261120-221411/` (`.claude/settings.json`, `.gemini/antigravity-cli/settings.json`). Restore: `cp -a /home/adroitminds/.ai-voice/backups/20261120-221411/. ~/`.
- **Edit:** python load → set `statusLine` only → `json.dump(indent=2)`.
  - Claude: `{"type":"command","command":"python3 ~/.ai-voice/hud.py --engine claude"}`. Replaced the broken `node /home/adroitminds/.claude/statusline.js`.
  - agy: `{"command":"python3 /home/adroitminds/.ai-voice/hud.py --engine agy","stack_with_default":false}` (`stack_with_default` placed inside the `statusLine` object).
- **Key-diff proof (script output):** Claude `set(keys)` equal, key order equal, only `statusLine` value changed. agy had no `statusLine` before, so the key set differs by exactly `statusLine` (added); every other value equals the backup. Both files parse (`json.load`).
- **Broken symlink left in place:** `~/.claude/statusline.js -> /fcm/scripts/statusline.js` (target missing; not ours to delete).

## rate_limits verdict (Claude v2.1.328, Claude Pro login)
After one real turn (`say hi`), `last-claude.json` **has** `rate_limits`: `{five_hour:{used_percentage,resets_at}, seven_day:{used_percentage,resets_at}}`. Names **match** what `hud.py` reads, so no new ticket is needed. The HUD matches the payload: 5H 64%, WK 92%, CTX 6%.
- Claude payload top-level keys: session_id, transcript_path, cwd, scratchpad_dir, prompt_id, effort, session_name, model, workspace, version, output_style, cost, context_window, exceeds_200k_tokens, prompt_cache, fast_mode, thinking, rate_limits. (Values not copied: session IDs, paths.)
- agy (v1.5.13) payload keys: cwd, session_id, conversation_id, transcript_path, model, workspace, version, context_window, exceeds_200k_tokens, product, quota, agent_state, vcs, cycle_mode, sandbox, plan_tier, email, terminal_width. `quota.gemini-5h.remaining_fraction`=0.677 → 5H 32%; `gemini-weekly`=0.106 → WK 89%; HUD shows exactly those.

## HUD screen captures (`hc read --lines 6`, 2 lines each, live values)
Claude:
```
  Opus 5.5 · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud
  CTX ▰▱▱▱▱▱▱▱▱▱ 6%  5H ▰▰▰▰▰▰▱▱▱▱ 64%  WK ▰▰▰▰▰▰▰▰▰▱ 92% [PONYTAIL]
```
agy:
```
Gemini 3.8 Flash (Medium) · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud
CTX ▱▱▱▱▱▱▱▱▱▱ 2%  5H ▰▰▰▱▱▱▱▱▱▱ 32%  WK ▰▰▰▰▰▰▰▰▰▱ 89%
```
At session start (before any turn) both rendered `--`/0% as expected; the Claude 5H/WK fill in after the first reply.

## Notes
- The `hc send` envelope made agy run `hc list`/`hc ls` on its own (harmless, capture terminal only; no side effects).
- Capture terminals `cap-voicehud-claude`, `cap-voicehud-agy` killed and removed (`hc list | grep -c cap-voicehud` → 0).
- `~/.ai-voice/cache/last-{claude,agy}.json` remain (raw payloads, agy one contains an email; keep out of the repo).

## Checks: not run
Repo check commands (no repo changes). The <50 ms HUD timing was not re-measured on an idle host.
