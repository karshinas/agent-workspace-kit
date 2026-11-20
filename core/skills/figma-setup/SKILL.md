---
name: figma-setup
description: Guides a teammate step by step to connect Figma to Claude Code with a personal access token (small CLI scripts/figma.py; uses the Figma MCP instead if already connected), so user-stories and jira-work can read designs directly from Figma frame links. Checks the connection, gives the exact commands, verifies with a real frame. Use for "/figma-setup", "connect figma", "set up figma", or when a skill says the Figma connection is missing.
---

# Figma Setup (step by step)

Patient guide: **one step at a time**, confirm each step worked, keep replies short.

Two ways to read Figma; skills use whichever works, MCP first:
- **MCP**: any Figma MCP server the person already connected. Tool names vary by install (`mcp__figma__*`, `mcp__claude_ai_Figma__*`, …), so find them with ToolSearch "figma".
- **Access token** (default setup here) with the CLI `python3 .claude/skills/figma-setup/scripts/figma.py`, called `FIGMA` below.

## Figma access check (other skills link here)

1. ToolSearch "figma" → a Figma MCP tool exists → use it (`get_screenshot` / `get_design_context` / `get_metadata` with the frame link).
2. Else `FIGMA check` → `OK user …` → use `FIGMA node "<link>"` (structure) and `FIGMA image "<link>" <scratchpad>/f.png` (then Read the PNG).
3. Neither → tell the user: "Figma isn't connected. Run `/figma-setup` (3 min), then retry." Stop, unless the calling skill says it can continue without designs.

A frame link must contain `node-id=` (select the frame → right-click → Copy link to selection).

## Security rules
- **Never ask for the token in chat**, never echo it, never write it in the repo. It is typed only in the person's own terminal (Step 3), saved to `~/.config/figma/credentials` (chmod 600), or set as env var `FIGMA_TOKEN`.
- If someone pastes a token in chat: tell them to revoke it (Figma → Settings → Security → Personal access tokens) and create a new one.

## Step 0 · Already connected?
1. ToolSearch "figma": a Figma MCP tool exists → Step 4.
2. Else run `FIGMA check`. `OK user …` → Step 4. `Missing: …` → Step 1. `Figma error 403` → token expired/revoked → Step 2.

## Step 1 · Explain (2 lines)
"We'll connect Figma with a personal access token: create it, save it in your terminal, test with one frame. About 3 minutes. You need view access to the project's Figma file."
Check `python3 --version` (3.8+).

## Step 2 · Create the token
Tell them exactly:
1. In Figma: top-left menu → **Settings** → **Security** tab → **Personal access tokens** → **Generate new token**
2. Name it `claude-cli`, pick an expiry, scopes: **File content: Read-only** (and **Current user: Read** if shown); click **Generate token**
3. **Copy** it (it's shown only once). Don't paste it here.
Ask them to reply "done".

## Step 3 · Save it (their own terminal)
Tell them to open a **separate terminal** in this project folder and run:
```
python3 .claude/skills/figma-setup/scripts/figma.py setup
```
Paste the token at the hidden prompt. Reply "saved" when it prints `Saved to ...`.
Then run `FIGMA check` → must print `OK user <name>`.

## Step 4 · Verify with a real frame
Ask for one Figma frame link (select the frame → right-click → **Copy/Paste as → Copy link to selection**; contains `node-id=`).
- MCP: call its `get_screenshot` tool with it.
- Token: `FIGMA node "<link>" | head -20` and `FIGMA image "<link>" .ai/figma-test.png`, then Read the PNG.
Works → show the frame name, say "Figma is connected", show the **Cheat sheet**. Fails → **Troubleshooting**.

## Cheat sheet
| Need | How |
|---|---|
| Link for a ticket | Select the frame → right-click → Copy link to selection |
| Put design in a ticket | `/user-stories <task>` asks for the link; it goes in the `Design:` line |
| Build from design | `/jira-work <KEY>-xx` reads the `Design:` link automatically |
| Check connection | `FIGMA check` (or `/mcp` if you use MCP) |

## Troubleshooting
| Problem | Fix |
|---|---|
| `Missing: Figma token` | Step 3 not done |
| `Figma error 403` | Token wrong, expired or revoked: Steps 2–3 again |
| `Figma error 404` / no access on a link | Ask the file owner to share the file with your Figma account |
| Link has no `node-id` | Copy the link from a selected frame, not the whole file |
| `Figma error 429` | Rate limit; wait a minute and retry |
