# Amendment — T-01 — from Tech Lead verification (2026-11-20)

T-01 files read and checks rerun by the Tech Lead. JSON valid, no dupes, RULES.md 24 lines, both worktree check commands pass. These defects must be fixed before review:

1. **Meaning-changing fillers.** Auto-stripping `like`, `right`, `actually`, `kind of`, `sort of`, `i mean` deletes real words ("make it look like the header", "align it right", "the right file", "what kind of test", "I mean the other file"). Keep only pure disfluencies: `uh, um, umm, uhh, er, ah, you know, so yeah, yeah so, basically`. Leave the ambiguous ones to the agent (RULES.md already says to strip fillers in context).
2. **`"cd": "CD"`** turns the shell command `cd` into `CD`. Remove it. Review the rest of `acronyms_and_names` for the same problem: an entry is only allowed if the lowercase form is never a real command or token by itself (e.g. `ci`, `pr` are OK; `cd` is not).
3. **Repo-specific shorthands in a global file.** `~/.ai-voice/vocabulary.json` applies in every repo. `"run the checks"`/`"run the tests"` hard-code this kit's test scripts, which is wrong elsewhere. Replace with a repo-neutral expansion: `"run the project's check commands (AGENTS.md → Project facts)"`. Keep `check the diff` / `show status`.
4. **Note for T-02 (no change needed in T-01):** entries like `json`, `yaml`, `html`, `css`, `sql`, `claude`, `codex`, `github` must not be rewritten when they're part of a path, filename or URL (`settings.json`, `~/.claude/`, `github.com`). T-02 will enforce this. Add a `"_note"` key? **No**: keep the schema clean; it's documented in brief-T-02.

Done when: the above is fixed, JSON + dupe check rerun, handoff updated with an "Amendment" section listing removed/changed entries.
Scope: `core/voice/vocabulary.json` only (RULES.md is fine as is).
