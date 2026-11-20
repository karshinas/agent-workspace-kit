# Review: T-06, wiring the HUD into Claude and agy (rev-voicehud-t06)

**Verdict: APPROVE**. Two nits below; neither blocks.

What I read: `brief-T-06.md`, `handoff-dev-voicehud-t06.md`, both live settings files, and backup `~/.ai-voice/backups/20261120-221411/`. Nothing outside the scratchpad was modified.

## Verified
- **Claude `~/.claude/settings.json`:** it has the same 13 top-level keys in the same order. Only `statusLine` changed (`node …/statusline.js` became `python3 ~/.ai-voice/hud.py --engine claude`). Mode stays 664 and the trailing newline is still there.
- **agy `~/.gemini/antigravity-cli/settings.json`:** it had 5 keys and now has 6. The only addition is `statusLine`, and no existing value changed. The order of the other keys is preserved. A text diff shows 4 added lines and nothing else. Mode stays 600.
- **HUD output:** both cached payloads render to exactly 2 lines with exit 0, and the values match the handoff (Claude CTX 6 / 5H 64 / WK 92 plus `[PONYTAIL]`; agy CTX 2 / 5H 32 / WK 89). The installed `~/.ai-voice/hud.py` is byte-identical to `core/voice/hud.py` in the worktree.
- **Restore dry run:** I copied the backup into a scratch temp dir, never into `~`. It holds just the 2 files, with the original sizes (7425 / 2140) and modes (664 / 600). Both match the backup byte for byte and both parse. So `cp -a <backup>/. ~/` would overwrite only those 2 files.

## Findings
### 1. [Nit · formatting] The Claude file now has 12 em-dashes written as `—` escapes
`json.dump` uses `ensure_ascii=True` by default, so every `—` in the `permissions.allow` comment and in the `autoMode`-style prose strings became `—`. The JSON is equivalent and Claude reads it the same way, but `diff` shows about 7 extra changed lines beyond `statusLine`. The user's other settings are intact. Future home-config edits (T-08's restore notes, any re-wiring) should use `json.dump(..., indent=2, ensure_ascii=False)`. No fix is needed now.

### 2. [Info · Tech Lead question] agy has `type: ""` and no `stack_with_default`
- The agy binary has a Go struct for the statusline config (`store.StatusLineRunner`) and a "persist statusline config" code path. Its changelog says `stack_with_default` was added to render the default and custom lines *stacked*. The flag's default is off, so `false` is the zero value. A Go marshal with `omitempty` drops it, and an untagged `type` string serializes as `""`. That fits a re-save by agy.
- **What I couldn't prove:** who wrote the file. Its mtime (22:14:15) is 4 s after the Claude write and *before* the agy capture payload (22:15:10). So it may have been the dev's second script run, not agy. Either way the result is the same.
- **Does it matter? No.** The custom line renders alone (no stacking), and the live agy capture and my pipe test both show the HUD. One risk: if a later agy version requires `type: "command"`, the status line would go blank. Re-check this in T-09's live QA.

### 3. [Info] Out of scope, already recorded
`~/.claude/statusline.js` is still a dangling symlink, left in place on purpose. The `~/.ai-voice/cache/last-*.json` files hold session IDs and an email; T-08 should say the user can delete them.

## Checks (actually run)
```
== .claude/settings.json
 old keys: 13  new keys: 13
 added: []  removed: []
 changed: ['statusLine']
 order of other keys preserved: True
 old statusLine: {'type': 'command', 'command': 'node /home/adroitminds/.claude/statusline.js'}
 new statusLine: {'type': 'command', 'command': 'python3 ~/.ai-voice/hud.py --engine claude'}
== .gemini/antigravity-cli/settings.json
 old keys: 5  new keys: 6
 added: ['statusLine']  removed: []
 changed: []
 order of other keys preserved: True
 old statusLine: None
 new statusLine: {'type': '', 'command': 'python3 /home/adroitminds/.ai-voice/hud.py --engine agy'}

$ diff <backup>/.gemini/antigravity-cli/settings.json ~/.gemini/antigravity-cli/settings.json
26a27,30
>   "statusLine": {
>     "type": "",
>     "command": "python3 /home/adroitminds/.ai-voice/hud.py --engine agy"
>   },
$ grep -c '\\u2014' ~/.claude/settings.json   → 12   (backup: 12 literal '—')

== claude payload top-level keys
['session_id', 'transcript_path', 'cwd', 'scratchpad_dir', 'prompt_id', 'effort', 'session_name', 'model', 'workspace', 'version', 'output_style', 'cost', 'context_window', 'exceeds_200k_tokens', 'prompt_cache', 'fast_mode', 'thinking', 'rate_limits']
$ python3 ~/.ai-voice/hud.py --engine claude < ~/.ai-voice/cache/last-claude.json   (ANSI stripped)
Opus 5.5 · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud
CTX ▰▱▱▱▱▱▱▱▱▱ 6%  5H ▰▰▰▰▰▰▱▱▱▱ 64%  WK ▰▰▰▰▰▰▰▰▰▱ 92% [PONYTAIL]
[exit 0 ; lines: 2]

== agy payload top-level keys
['cwd', 'session_id', 'conversation_id', 'transcript_path', 'model', 'workspace', 'version', 'context_window', 'exceeds_200k_tokens', 'product', 'quota', 'agent_state', 'vcs', 'cycle_mode', 'sandbox', 'plan_tier', 'email', 'terminal_width']
$ python3 ~/.ai-voice/hud.py --engine agy < ~/.ai-voice/cache/last-agy.json   (ANSI stripped)
Gemini 3.8 Flash (Medium) · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud
CTX ▱▱▱▱▱▱▱▱▱▱ 2%  5H ▰▰▰▱▱▱▱▱▱▱ 32%  WK ▰▰▰▰▰▰▰▰▰▱ 89%
[exit 0 ; lines: 2]

$ cmp ~/.ai-voice/hud.py core/voice/hud.py → installed hud.py == core/voice/hud.py

Restore dry run (cp -a <backup>/. <scratch tmp>/, then rm):
664 7425 .claude/settings.json
600 2140 .gemini/antigravity-cli/settings.json
.claude/settings.json parses; statusLine = {'type': 'command', 'command': 'node /home/adroitminds/.claude/statusline.js'}
.gemini/antigravity-cli/settings.json parses; statusLine = None
```
Not run: the repo check commands (this ticket has no repo changes) and a live re-launch of either CLI (the dev's captures cover that).
