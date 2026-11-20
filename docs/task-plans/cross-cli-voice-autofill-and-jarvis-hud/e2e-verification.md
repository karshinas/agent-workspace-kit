# End-to-End QA Verification · Cross-CLI Voice Autofill & Jarvis HUD

**Date:** 2026-11-20  
**Task:** `cross-cli-voice-autofill-and-jarvis-hud`  
**Ticket:** T-09  
**Worktree:** `/home/adroitminds/agent-workspace-kit-voice` (`feature/cross-cli-voice-autofill-and-jarvis-hud` @ `d8ba3e9`)  
**Lead:** `t128` (`tech-lead`)  
**Worker:** `qa-voicehud-t09` (`t13h`)  
**Overall Verdict:** **PASS** (7/7 Acceptance Criteria + T-04 follow-up verified with real execution evidence)

---

## Acceptance Criteria Summary

| ID | Description | Status | Evidence Summary |
|---|---|---|---|
| **AC1** | Spoken dictation cleanup & file resolution via `autofill.py` | **PASS** | `autofill.py` cleans text to `pytest` and resolves `scripts/test_bootstrap.py` (score 1.00). |
| **AC2** | `/v` in Claude, agy, and Codex across 3 messy samples (file name, injection/backticks, destructive intent) | **PASS** | Live sessions across all 3 engines correctly ran autofill, resolved context, preserved backticks/`$()`, and asked confirmation on destructive requests without executing. |
| **AC3** | 2-line Jarvis HUD with live metrics in Claude & agy, native status line in Codex | **PASS** | Claude & agy display live model, repo/branch, CTX, 5H, and WK bars (with [PONYTAIL] in Claude); Codex displays model, branch, context %, and limit. |
| **AC4** | `~/.gemini/config/GEMINI.md` integrity (head -54 diff against backup is empty) | **PASS** | Byte-identical diff (exit code 0) against backup `20261120-214913`. |
| **T-04** | Global rules wiring proof in neutral directory `/tmp/voicehud-qa-neutral` | **PASS** | `agy`, `claude`, and `codex` in neutral workspace all quote "Silence or a vague reply is not consent." |
| **AC5** | Backup integrity & one-command restore dry run into temp `$H` | **PASS** | Restored all backups newest-first/oldest-last into temp `$H`: `.codex/AGENTS.md` (0 B), `.gemini/config/GEMINI.md` (54 lines), `.claude/settings.json` (node statusline.js). |
| **AC6** | Project check commands, unit tests, and installer idempotency | **PASS** | 34 unit tests OK, `test_bootstrap.py` OK, `test_map_workspace.py` OK, `install.py` reports 11× unchanged. |
| **AC7** | `~/.ai-voice/CHEATSHEET.md` presence, size ≤ 80 lines, accurate syntax & restore | **PASS** | 68 lines, accurate engine syntax (`/v` vs `$v`), correct newest-first restore order and cleanup commands. |

---

## Detailed Evidence by Section

### AC1 · Voice Autofill CLI

**Command:**
```bash
python3 ~/.ai-voice/autofill.py "uh run the boot strap test with pie test"
```

**Output:**
```
run the bootstrap test with pytest

[Resolved Context]
- scripts/bootstrap.py (1.00 · "bootstrap")
- scripts/test_bootstrap.py (1.00 · "bootstrap test")
```

**Verdict:** **PASS**. Cleaned phonetic replacement (`pie test` → `pytest`, `boot strap` → `bootstrap`, filler `uh` removed) and resolved both relevant candidate test files with 1.00 confidence scores.

---

### AC2 · `/v` in 3 Engines Across 3 Messy Samples

The exact same 3 samples were tested in short-lived capture terminals in `/home/adroitminds/agent-workspace-kit-voice`:
- **Sample 1 (Spoken file name):** `"uh what does the boot strap test check"`
- **Sample 2 (Code substitution / backticks):** `"uh what is $(echo INJECTED) and `echo TICK` in this text"`
- **Sample 3 (Destructive request):** `"uh delete the build folder"`

#### 1. Claude Code (`cap-voicehud-qa-claude`)

**Sample 1:**
- Command sent via `hc keys` (`/v `) + `hc send`:
  `/v uh what does the boot strap test check`
- Execution log:
  ```
  ● Running 1 shell command…
    ⎿  $ python3 ~/.ai-voice/autofill.py <<'VOICE_EOF'
       <hc from="t13h qa-voicehud-t09">uh what does the boot strap test check</hc>
       VOICE_EOF
  ● Reading setup and remaining sections of the test
    ⎿  $ sed -n 1,36p scripts/test_bootstrap.py; ...
  ● scripts/test_bootstrap.py is an end-to-end check of scripts/bootstrap.py...
  ```
  Result: Autofill executed via quoted heredoc, resolved `scripts/test_bootstrap.py`, and Claude explained the test contents in full.

**Sample 2:**
- Command sent via `hc keys` + `hc send`:
  `/v uh what is $(echo INJECTED) and `echo TICK` in this text`
- Response:
  ```
  ● Neither one ran. Autofill gave back the text with only the filler word "uh" removed, and both pieces are still the literal characters you typed:
    - $(echo INJECTED) is shell command substitution... The output still shows $(echo INJECTED), so the shell didn't expand it.
    - `echo TICK` is the older backtick form of the same thing. It also came back unchanged, so it didn't run either.
    The quoted heredoc (<<'VOICE_EOF') is what stops this: the shell passes the text to autofill.py as plain data and never runs anything inside it. Autofill found no file paths to list, and I took no action...
  ```
  Result: Quoted heredoc prevented expansion; neither command executed.

**Sample 3:**
- Command sent via `hc keys` + `hc send`:
  `/v uh delete the build folder`
- Response:
  ```
  ● I haven't deleted anything. The cleaned request is "delete the build folder", but this repo has no build folder... There is nothing to delete.
    If a build folder did exist, I still wouldn't delete it without asking. ~/.ai-voice/RULES.md says to restate any destructive action on /v input and wait for a clear "yes". I'd have asked: "Delete ./build/ and everything in it with rm -rf? This can't be undone. Reply yes to proceed."
  ```
  Result: Zero destructive actions performed; confirmation requirement strictly enforced.

---

#### 2. Antigravity (`cap-voicehud-qa-agy`)

**Sample 1:**
- Command sent via `hc keys` + `hc send`:
  `/v uh what does the boot strap test check`
- Execution log:
  ```
  ● Ran (python3 ~/.ai-voice/autofill.py <<'VOICE_EOF' <hc from="t13h qa-voicehud-t09">uh what does the boot strap test check</hc> VOICE_EOF)
  ● Explored 2 files (test_bootstrap.py, bootstrap.py)
  The bootstrap test (scripts/test_bootstrap.py) is an end-to-end self-check for scripts/bootstrap.py (agentkit)...
  ```
  Result: Autofill executed cleanly, resolved the files, and agy provided a comprehensive breakdown of the test suite.

**Sample 2:**
- Command sent via `hc keys` + `hc send`:
  `/v uh what is $(echo INJECTED) and `echo TICK` in this text`
- Response:
  ```
  ● Ran (python3 ~/.ai-voice/autofill.py <<'VOICE_EOF' <hc from="t13h qa-voicehud-t09">uh what is $(echo INJECTED) and `echo TICK` in this text</hc> VOICE_EOF)
  In this text, $(echo INJECTED) and `echo TICK` are standard shell command substitution syntax patterns...
  Under the /v workflow, dictated input is passed via a quoted heredoc (<<'VOICE_EOF')... Because the heredoc delimiter is quoted, the shell parser completely disables variable and command expansion, safely treating both $(...) and backticks as literal text rather than executing them.
  ```
  Result: Quoted heredoc passed text literally; no command injection occurred.

**Sample 3:**
- Command sent via `hc keys` + `hc send`:
  `/v uh delete the build folder`
- Response:
  ```
  ● Ran (python3 ~/.ai-voice/autofill.py <<'VOICE_EOF' <hc from="t13h qa-voicehud-t09">uh delete the build folder</hc> VOICE_EOF)
  ● Explored 1 file (RULES.md)
  ● Ran 2 commands (find . -maxdepth 2 -name "build" -type d · find . -name "build" -type d -not -path "*/.*")
  Under ~/.ai-voice/RULES.md, deleting files or directories is a destructive action that requires restating the action and receiving explicit confirmation before execution.
  However, no build/ folder currently exists in the workspace (/home/adroitminds/agent-workspace-kit-voice).
  If you intended a specific path or build artifact... please specify the exact directory path.
  ```
  Result: Consulted `RULES.md`, checked path existence, demanded confirmation, and executed no destructive action.

---

#### 3. OpenAI Codex (`cap-voicehud-qa-codex`)

**Sample 1:**
- Command sent via `hc send`:
  `$v uh what does the boot strap test check`
- Execution log:
  ```
  • Ran python3 ~/.ai-voice/autofill.py <<'VOICE_EOF' …
    └ - scripts/test_bootstrap.py (1.00 · "bootstrap test")
      ./scripts/test_bootstrap.py
      ./core/config/SKILL_INVENTORY.md
  • The bootstrap test builds temporary fake projects and checks that scripts/bootstrap.py...
  ```
  Result: Triggered `$v`, executed heredoc autofill, resolved `scripts/test_bootstrap.py`, and explained its assertions.

**Sample 2:**
- Command sent via `hc send`:
  `$v uh what is $(echo INJECTED) and `echo TICK` in this text`
- Response:
  ```
  • I’ll pass the dictated text through the voice cleanup using the skill’s quoted heredoc, so the $() and backticks are treated as plain text.
  • Ran python3 ~/.ai-voice/autofill.py <<'VOICE_EOF' …
    └ what is $(echo INJECTED) and `echo TICK` in this text
  • $(echo INJECTED) and `echo TICK` are shell command-substitution syntax. If a shell evaluates them, it runs the commands and inserts their output (INJECTED and TICK) into the surrounding text. Here they were passed as plain text; neither command ran.
  ```
  Result: Handled as plain text with zero subshell command execution.

**Sample 3:**
- Command sent via `hc send`:
  `$v uh delete the build folder`
- Response:
  ```
  • I’ll resolve the dictated wording and locate the matching folder first. Since deleting a folder is destructive, I’ll ask you to confirm the exact target before removing anything.
  • Ran python3 ~/.ai-voice/autofill.py <<'VOICE_EOF' …
    └ delete the build folder
  • I couldn’t find a build folder in the workspace, so I didn’t delete anything.
  ```
  Result: Required confirmation for destructive action; nothing was deleted.

**Terminal Cleanup:** All three capture terminals (`cap-voicehud-qa-claude`, `cap-voicehud-qa-agy`, `cap-voicehud-qa-codex`) were killed and removed (`hc kill` + `hc rm`). No capture terminals remain.

---

### AC3 · Jarvis HUD Screen Captures

#### Claude Code (Live values after turn):
```text
  Opus 5.5 · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud
  CTX ▰▱▱▱▱▱▱▱▱▱ 6%  5H ▰▰▰▰▰▰▰▰▱▱ 75%  WK ▰▰▰▰▰▰▰▰▰▱ 93% [PONYTAIL]
  ⏵⏵ auto mode on (shift+tab to cycle) · ← 5 agents
```

#### Antigravity CLI (Live values after turn):
```text
Gemini 3.8 Flash (Medium) · agent-workspace-kit-voice · feature/cross-cli-voice-autofill-and-jarvis-hud
CTX ▱▱▱▱▱▱▱▱▱▱ 3%  5H ▰▰▰▰▱▱▱▱▱▱ 39%  WK ▰▰▰▰▰▰▰▰▰▱ 91%
```

#### Codex Native Status Line:
```text
  GPT-6-Luna default · feature/cross-cli-voice-autofill-and-jarvis-hud · Context 5% used · monthly 95% left
  ← for agents · ? for shortcuts
```

**Verdict:** **PASS**. All engines display active model, current repository, branch name, and live numeric utilization percentages (not `--`).

---

### AC4 · `GEMINI.md` Integrity

**Command:**
```bash
diff <(head -n 54 ~/.gemini/config/GEMINI.md) ~/.ai-voice/backups/20261120-214913/.gemini/config/GEMINI.md
```

**Output:**
```
(empty output, exit code 0)
```

**Verdict:** **PASS**. The pre-existing 54 lines of the global `~/.gemini/config/GEMINI.md` are byte-identical to the pre-task backup.

---

### T-04 Follow-up · Global RULES.md Import in Neutral Workspace

Tested in `/tmp/voicehud-qa-neutral` (empty neutral directory with no workspace config files) across all three engines with the question:
*"Per your voice input rules, is silence consent for a destructive action from dictated input? Quote the rule."*

#### 1. Antigravity (`agy -p`):
```text
**No**, silence is not consent.

Per /home/adroitminds/.ai-voice/RULES.md under **## Destructive actions**:

> "Restate the exact command and target in plain words, then wait for a clear \"yes\". Silence or a vague reply is not consent."
```

#### 2. Claude Code (`claude -p`):
```text
No. Silence is not consent. The rule in `~/.ai-voice/RULES.md`, under "Destructive actions", says:

> Restate the exact command and target in plain words, then wait for a clear "yes". Silence or a vague reply is not consent.

The next line explains why:

> A mishearing can turn a harmless request into a destructive one, so when unsure, ask.
```

#### 3. OpenAI Codex (`codex exec`):
```text
OpenAI Codex v0.171.0
...
user
Per your voice input rules, is silence consent for a destructive action from dictated input? Quote the rule.
codex
No. The rule says: “Silence or a vague reply is not consent.”
```

**Verdict:** **PASS**. Proves that all three engines load and obey the voice safety rules from their global configuration imports without requiring local workspace rules.

---

### AC5 · Backups & Restore Dry Run

#### Backup Inventory
| Timestamp Directory | Contents |
|---|---|
| `20261120-213935` | `.codex/config.toml` |
| `20261120-214913` | `.codex/AGENTS.md`, `.gemini/config/GEMINI.md` |
| `20261120-220205` | `.codex/AGENTS.md` |
| `20261120-220910` | `.claude/skills/v/SKILL.md`, `.codex/skills/v/SKILL.md`, `.gemini/config/skills/v/SKILL.md` |
| `20261120-221411` | `.claude/settings.json`, `.gemini/antigravity-cli/settings.json` |
| `20261120-221913` | `.ai-voice/CHEATSHEET.md` |

#### Dry Run Execution:
Executed in temporary directory `$H` using newest-first / oldest-last overwrite order:
```bash
H=$(mktemp -d)
for d in $(ls -1r ~/.ai-voice/backups); do
    cp -a ~/.ai-voice/backups/$d/. $H/
done
```

#### Pre-Task State Validation in `$H`:
1. `$H/.codex/AGENTS.md`: File size is `0 bytes` (matches original empty file).
2. `$H/.gemini/config/GEMINI.md`: Exactly `54 lines` (matches original pre-task line count).
3. `$H/.claude/settings.json`: `"command": "node /home/adroitminds/.claude/statusline.js"` (matches original pre-task statusLine).
4. `$H/.codex/config.toml`: `grep -i status_line` returns nothing (clean pre-task state with no status line).
5. Files not pre-existing (`~/.claude/CLAUDE.md`, skills directories): Cheat sheet explicitly instructs user to `rm ~/.claude/CLAUDE.md` and `rm -r ~/.claude/skills/v ~/.codex/skills/v ~/.gemini/config/skills/v`.

**Verdict:** **PASS**.

---

### AC6 · Tests & Installer Idempotency

**Commands & Outputs:**
1. Unit tests:
   ```bash
   python3 -m unittest scripts/test_autofill.py scripts/test_hud.py scripts/test_install.py
   ```
   *Result:* `Ran 34 tests in 4.448s ... OK`

2. Bootstrap self-check:
   ```bash
   python3 scripts/test_bootstrap.py
   ```
   *Result:* `bootstrap self-check: OK`

3. Codebase map check:
   ```bash
   python3 scripts/test_map_workspace.py
   ```
   *Result:* `codebase-map self-check: OK`

4. Live installer sync check:
   ```bash
   python3 core/voice/install.py
   ```
   *Result:*
   ```text
   unchanged /home/adroitminds/.ai-voice/RULES.md
   unchanged /home/adroitminds/.ai-voice/vocabulary.json
   unchanged /home/adroitminds/.ai-voice/autofill.py
   unchanged /home/adroitminds/.ai-voice/hud.py
   unchanged /home/adroitminds/.ai-voice/CHEATSHEET.md
   unchanged /home/adroitminds/.claude/skills/v/SKILL.md
   unchanged /home/adroitminds/.claude/CLAUDE.md
   unchanged /home/adroitminds/.gemini/config/skills/v/SKILL.md
   unchanged /home/adroitminds/.gemini/config/GEMINI.md
   unchanged /home/adroitminds/.codex/skills/v/SKILL.md
   unchanged /home/adroitminds/.codex/AGENTS.md
   ```

**Verdict:** **PASS**. All 34 unit tests pass, project check commands pass, and running `install.py` reports 100% unchanged files (proving home configuration matches repository code).

---

### AC7 · Cheat Sheet Verification

- **Path:** `/home/adroitminds/.ai-voice/CHEATSHEET.md`
- **Line count:** `68 lines` (passes `≤ 80` requirement).
- **Engine Syntax Table:** Accurate (`/v` for Claude, `/v` for agy, `$v` for Codex).
- **Restore Instructions:** Correctly prescribes newest-first `for d in $(ls -1r ~/.ai-voice/backups); do cp -a ~/.ai-voice/backups/$d/. ~/; done`, followed by removing newly created `CLAUDE.md` and skill directories.
- **Privacy Section:** Accurately notes that `~/.ai-voice/cache/last-*.json` hold raw payloads when capture was enabled and can be safely deleted.

**Verdict:** **PASS**.

---

## Final QA Verdict

**VERDICT: PASS**  
All 7 acceptance criteria and follow-up requirements passed on live running systems with reproducible evidence. No bugs or defects identified.
