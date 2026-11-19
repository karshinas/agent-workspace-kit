---
name: repo-setup
description: Step-by-step setup of a GitHub repo on this machine. Checks for an SSH key (creates one if missing), shows the PUBLIC key to add to GitHub, tests the connection, asks where to clone, clones, detects the stack and installs dependencies, prepares env files, and offers to add the agent workflow skills (agent-architect). Use for "/repo-setup <repo>", "clone the repo", "set up the project", "create ssh key for github".
---

# Repo Setup (step by step)

Be a patient guide: **one step at a time**, check that each step worked before moving on, and keep replies short. Ask whenever you need something.

## Security rules (never break)
- Never print, copy or read the **private** key (`id_ed25519`). Only ever show the `.pub` file.
- Never ask for a passphrase in chat. Key generation runs in the user's own terminal (`!` prefix) so they type it there.
- Never put secrets into `.env` files yourself. Copy `.env.example` and list the values the user must fill in.
- Never push, and never change branches beyond the default checkout.

## Step 0 · The repo
If no repo was given, ask for it. Accept `git@github.com:org/repo.git`, `https://github.com/org/repo` or `org/repo`, and convert it to the SSH form `git@github.com:org/repo.git`.

## Step 1 · SSH key
Run `ls ~/.ssh/*.pub 2>/dev/null`.
- **A key exists** → go to Step 2.
- **No key** → ask the user to run this in their own prompt, using their GitHub email:
  ```
  ! ssh-keygen -t ed25519 -C "their-github-email" -f ~/.ssh/id_ed25519
  ```
  Tell them to press Enter to accept the default, then type a passphrase, which is recommended (or leave it empty). Afterwards run `ssh-add ~/.ssh/id_ed25519 2>/dev/null || (eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519)`.

## Step 2 · Add the key to GitHub
Show the public key (`cat ~/.ssh/id_ed25519.pub`, or whichever `.pub` exists) in a code block, then tell the user to:
1. Open https://github.com/settings/ssh/new
2. Give it a title, e.g. `work-laptop`, and keep the Key type as **Authentication Key**
3. Paste the key and click **Add SSH key** (the org may also require SSO: click **Configure SSO → Authorize**)

Ask them to reply "added".

## Step 3 · Test
Run `ssh -T -o StrictHostKeyChecking=accept-new git@github.com`. The exit code is 1 even on success.
- Output contains `successfully authenticated` → OK.
- `Permission denied (publickey)` → the key wasn't added, or a different key was added. Show the `.pub` again and repeat Step 2.
- A timeout on port 22 → set up port 443 by adding this to `~/.ssh/config`: `Host github.com` / `Hostname ssh.github.com` / `Port 443` / `User git`. Ask the user before changing that file.

## Step 4 · Where to clone
Ask: "Clone into which folder?" Suggest `~/Documents/<repo-name>`. If the folder already exists and isn't empty, ask whether to use it or pick another. Then run:
`git clone <ssh-url> <folder>`. Report the default branch and the last commit (`git log -1 --oneline`).

## Step 5 · Detect and install
Inspect the files in the repo root and pick the matching command:

| Found | Install |
|---|---|
| `pnpm-lock.yaml` | `pnpm install` (if missing: `corepack enable`) |
| `yarn.lock` | `yarn install` |
| `package-lock.json` / `package.json` | `npm ci` (or `npm install` if there's no lock file) |
| `requirements.txt` / `pyproject.toml` | `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (or `pip install -e .`) |
| `go.mod` | `go mod download` |
| `composer.json` | `composer install` |

Also check the following:
- **Required runtime version:** `.nvmrc`, `engines` in `package.json`, `.python-version`. Compare it with the installed version and tell the user if it doesn't match. Ask before installing a runtime.
- **Monorepo:** `turbo.json` or `pnpm-workspace.yaml`. A single install at the root is enough.
- **Playwright:** if it's in the dependencies, ask before running `npx playwright install chromium`.
- **`docker-compose.yml`:** list its services (e.g. Postgres) and ask before running `docker compose up -d`.

If the install fails, show the last 15 lines of the error with the likely cause, and ask before trying a fix.

## Step 6 · Environment and first run
1. For each `.env.example` (including those in sub-apps), copy it to `.env` if the `.env` doesn't exist yet. List the keys that are empty, so the user knows what to fill in.
2. Read `README` and the `package.json` scripts, then show a table of the useful commands (dev, build, test, lint, db migrate/seed).
3. Ask whether to run the dev server or the tests now.

## Step 6b · Local database (if the app needs one)
Follow the repo's own setup notes (README, `docs/`, `AGENTS.md` → Project facts) for the database. Typical order: create the role and database (check they don't exist first; **never drop anything**), apply any role/grant SQL the repo ships, generate secrets into `.env` (`openssl rand -base64 32`), then migrate and seed. Report the local URL and test login from the seed output or Project facts.

## Step 7 · AI workflow
- The repo already has `.agents/skills` or `.claude/skills` → tell the user the next steps: `/jira-setup` once (their own token, stored outside the repo) and `! gh auth login`.
- It doesn't → offer `agent-architect` to install the kit. Ask first, and don't commit without asking.

## Finish
Show a summary table: SSH ✔, clone path, branch, install ✔/✖, env values to fill, how to start the app.
