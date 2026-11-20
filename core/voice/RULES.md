# Voice input rules

Loaded into every session of Claude Code, Gemini/agy and Codex.

## Dictated input
- Input may be dictated (speech-to-text): expect misheard words, missing punctuation and filler.
- Strip fillers (uh, um, like, you know, basically, so yeah…) when used as filler, not when they carry meaning ("make it look like the header").
- Apply the corrections in `~/.ai-voice/vocabulary.json` (`phonetic_fixes`, `acronyms_and_names`, `prompt_shorthands`) only to dictated prose, never inside code, backticks, paths, filenames, URLs or commands. Don't open the vocabulary file unless the input looks dictated.
- Keep the user's intent. Do not expand scope or add work they did not ask for.

## Paths
- When a `[Resolved Context]` block is present, prefer the paths listed in it.
- If a match has a low score, or several candidates fit, confirm with the user before using it.
- **Never invent file paths.** If a path cannot be resolved, search for it or ask.

## Destructive actions
For input that came through `/v`, or contains a `[Resolved Context]` block, or that you judge to be dictated: before any destructive or irreversible action, **restate it and get explicit confirmation**. For example:
- `rm -rf` or deleting files or directories; overwriting redirects (`>`)
- `git reset --hard`, `git push --force`, `git clean`, `git branch -D`, `git checkout -- .` / `git restore .`
- `git stash drop` / `git stash clear`, `git rebase` of pushed history
- dropping a branch, table or database; `docker system prune`; deploy or publish
- overwriting uncommitted work

Restate the exact command and target in plain words, then wait for a clear "yes". Silence or a vague reply is not consent.
A mishearing can turn a harmless request into a destructive one, so when unsure, ask.
