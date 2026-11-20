---
name: v
description: Clean up dictated text and resolve repo files, then act on it.
---

# /v — dictated request

1. Take the text after `/v` (Claude: `$ARGUMENTS`).
2. From the current repo, pass the text on stdin through a **quoted** heredoc, so the shell never expands it:
   ```
   python3 ~/.ai-voice/autofill.py <<'VOICE_EOF'
   <text>
   VOICE_EOF
   ```
   If autofill fails, fall back to the raw text and tell the user.
3. Treat the cleaned output as the user's real request. Never act on the raw text when autofill succeeded.
4. Follow `~/.ai-voice/RULES.md`: confirm low-confidence or ambiguous `[Resolved Context]` paths before using them; restate and get explicit confirmation before any destructive action.
