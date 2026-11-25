# Multi-Agent Architecture Audit

**Scope:** Read-only review of the checked-out kit source, role configuration, templates, tests, and installed CLI help. No source/config/model changes were made. The worktree had unrelated edits/deletions before the audit began; those are not attributed to this audit.

**Evidence limits:** `hc` is an external installed executable, so its scheduler/session internals were not available in this repository. `agy models` could not run in this sandbox (it needs writable user state and localhost socket access). CLI presence/version and help were inspected; provider authentication, account entitlements, live model resolution, and quotas were not verified. No tests were run.

## Executive summary

The kit has a well-developed **workflow protocol**, but the repository does not implement a complete multi-provider orchestration engine. It generates Herdr role templates, chooses a configured CLI command when installing templates, and offers manual failover/rotation/watch scripts. Actual agent scheduling, transcripts, terminal state, and inter-agent messaging are delegated to Herdr and the provider CLIs.

Roles and effort settings are composed into generated commands by `bootstrap.py`, but effective routing depends on the generated templates in the user's Herdr config. Model names are not validated against provider registries, and installed CLI availability does not establish that the model is supported or entitled. Failover is an operator-invoked respawn procedure, not an automatic error detector. Several implementation defects make its advertised reliability weaker than the protocol suggests.

There is no usage telemetry in this repository, so token/cost claims and provider quality claims cannot be quantified. The configuration makes up to three providers available per role, but each task pays for every deliberately spawned worker; the nine roles are a menu of capabilities, not evidence that all nine run for every task. A Claude-first setup is a reasonable operational baseline to benchmark, not a demonstrated quality or cost winner. The strongest value of this kit is its durable workflow, scoped briefs, handoffs, and supervision discipline; a provider-neutral terminal interface can retain those benefits.

## A. Architecture overview and execution flow

1. A user invokes a project skill or asks for work in an interactive engine. Skills/templates define PM → Tech Lead → worker boundaries (`core/skills/multi-agent-feature-development/SKILL.md:10-20`, `core/templates/pm.md:6-12`).
2. PM proposes scope and receives approval; for multi-agent engineering, the Tech Lead dispatches named roles with `hc run` (multi-agent-feature-development `:21-35`; Herdr protocol `:10-26`).
3. Herdr resolves a role template installed under `~/.config/herdr-core/templates`. `scripts/bootstrap.py:234-260,495-516` selects the first configured engine whose binary is on PATH and writes that engine/model/effort command into the template. The repository does not contain a runtime router receiving every model call.
4. Workers read briefs and shared repository files. Durable state is prescribed in `docs/task-plans/<task>/`—plans, `PROGRESS.md`, handoffs, and review/QA reports (`core/skills/herdr-protocol/SKILL.md:28-56,99-131`). User messages between agents use Herdr terminal messaging (`herdr-protocol:58-78`).
5. The lead reviews outputs/diffs, records progress, and decides whether to run reviewer/QA roles. Scripts `watch_worker.py`, `rotate_worker.py`, and `failover.py` support this operator-driven process.
6. Completion is reported by the active workflow skill. There is no central result aggregator, token meter, automatic quality scorer, or end-to-end orchestration service in this repository.

**Entry points:** `install.sh`/`scripts/bootstrap.py` install kit artifacts; `agentkit` subcommands in `bootstrap.py` route doctor/configure/failover/rotate/watch. Work itself starts in provider sessions or `hc run`, not a Python task API. Relevant sources: `README.md:54-95`, `scripts/bootstrap.py:823-883`, `core/config/roles.json:1-96`.

## B. Role audit matrix

Current engine/model/effort below reflect `core/config/roles.json` in this worktree; the file was already modified before the audit, so values may be local overrides.

| Role | Current primary (fallback order) | Responsibility | Issues / overlap | Recommendation |
|---|---|---|---|---|
| PM | Claude / sonnet, high → AGY / gemini-3.8-flash → Codex / tera | Align user, select skill, approve scope, report | Can duplicate analyst/lead discovery if boundaries are ignored; no separate PM template model awareness | Keep as interactive coordinator; avoid a separate call when the current session already performs PM |
| Supervisor | Claude / haiku, low → AGY → Codex / luna | No dedicated role template found; protocol uses “supervisor” generically | Configured chain has no matching `core/templates/supervisor.md`; failover name inference also omits supervisor | Remove as a dispatchable role or define its exact use; current source does not establish an independent agent |
| Tech Lead | Claude / opus, high → Codex / tera → AGY | Plan, dispatch, verify, manage state | High context cost, but owns important coordination; PM and lead overlap in planning language | Keep for multi-ticket work; use interactive session for small tasks |
| Developer | Claude / sonnet, medium → Codex / tera → AGY | Implement one scoped ticket | Broad capability; can overlap analyst/lead if brief is weak | Keep; select effort by ticket risk rather than fixed per-role effort |
| Git Sync | AGY / gemini-3.8-flash, low → Claude / haiku → Codex / luna | Branch/worktree sync | Procedural work; may be unnecessary for a one-worker task; unsafe permission flags apply to its template command | Invoke only when branch/worktree setup is needed; use constrained permissions |
| Reviewer | Codex / tera, high → Claude / opus → AGY | Independent diff review | Review pass duplicates lead review; another pass after each amendment increases calls | Keep an independent review for risky or multi-file changes; combine with lead review for low-risk changes |
| QA | AGY / gemini-3.8-flash, medium → Codex / tera → Claude | Verify acceptance criteria/checks/UI | QA may repeat reviewer reading; depends on runnable environment and explicit criteria | Keep for user-visible/high-risk changes; use existing tests and focused verification for small changes |
| Ticket Analyst | Claude / haiku, medium → AGY → Codex / luna | Convert ticket/design/docs to implementation brief | Frequently overlaps Tech Lead's “understand and explore” work; for non-Jira tasks a ticket may not exist | Use only when external ticket/design discovery is substantial; otherwise lead owns brief |
| Interviewer | Claude / haiku, low → AGY → Codex / luna | Resolve deep requirements ambiguity | A sidecar only helps if user can interact with its separate terminal; can duplicate PM clarification | Keep for genuine multi-turn discovery; PM asks one question for minor ambiguity |

Prompts and boundaries are in `core/templates/{pm,tech-lead,developer,git-sync,reviewer,qa,ticket-analyst,interviewer}.md`. No supervisor template exists in `core/templates/` (confirmed by repository file listing and `rg supervisor`). `scripts/failover.py:22-30` and `scripts/rotate_worker.py:25-34` recognize role prefixes; failover lacks both interviewer and supervisor.

## C. Engine and model compatibility

Installed locally: Claude Code `2.1.328`, AGY `1.5.13`, Codex CLI `0.171.0`, Herdr `hc 0.1.21`. All binaries were found on PATH. This verifies executable presence only.

| Engine | Local flag evidence | Audit result |
|---|---|---|
| Claude | `claude --help` accepts `--model`, `--effort` (low/medium/high/xhigh/max), `--dangerously-skip-permissions`; `--version` worked | Configured flag spelling is compatible with the installed CLI help. Alias/model availability and auth are not verified. Official reference: [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code/cli-usage). |
| AGY | `agy --help` accepts `--model`, `--effort` (low/medium/high/xhigh/max), `--dangerously-skip-permissions` | Flag spelling is compatible. `agy models` failed before listing because sandbox denied user-state writes and localhost socket creation. Exact configured model names, effort support per model, auth, and quota remain unverified. Current CLI's official [release history](https://github.com/google-antigravity/antigravity-cli/releases) indicates model/effort behavior evolves. |
| Codex | `codex --help` accepts `-m/--model`, `-c` config overrides, `--no-daemon`, `-a/--ask-for-approval`, `--approve-for-me`, and dangerous bypass; `codex exec --help` also accepts model and permission flags | Current config's `-m`, `--no-daemon`, `-a never`, `--approve-for-me`, and `-c model_reasoning_effort=...` are recognized syntactically. `tera`/`luna` are not proven valid model identifiers by local help. Combining `-a never` with `--approve-for-me` appears to leave few/no approval requests for automatic review; validate intended semantics. Codex help did not state accepted effort values for the generic config override. [Automatic review docs](https://developers.openai.com/api/docs/guides/agents-api/sessions/approvals). |

No adapter normalizes prompts, timeouts, output, or error shapes across engines. Herdr starts the configured executable, and provider behavior remains native. The scripts do not check provider version ranges or model catalogs. Auth is whatever each CLI's user-level login/config provides; this repo does not provision/check Claude or Codex login. `run_doctor` checks PATH/version and only reports optional `GEMINI_API_KEY` for a voice/STT path (`scripts/bootstrap.py:823-859`), which is not a provider-auth health check.

## D. Communication, persistence, and concurrency

- **Explicit handoff:** seven-item briefs, persistent handoffs, progress board, and task-scoped names/labels are clearly specified (`herdr-protocol:10-56,99-131`). This is a sound recovery pattern if workers follow it.
- **Shared context:** agents share filesystem/branch state, not a repository-implemented memory service. The lead is instructed to read worker handoffs and changed files (`herdr-protocol:73-78`). Prior conversations/transcripts are owned by Herdr/provider CLIs and not consumed by a kit adapter.
- **Resume:** stateless resume reconstructs from `PROGRESS.md`, plan, handoffs, `git status/diff/log` (`herdr-protocol:99-107`). This preserves project work but not necessarily hidden conversation context.
- **Concurrency:** names/labels and worktrees are a documented convention (`herdr-protocol:18-25`); this repo does not enforce a lock per file or validate task-label ownership before `hc kill/rm/send`. Shared worktree use can race if dispatchers ignore the convention.
- **Completion:** `hc get`/`agentkit watch` are the prescribed observation points, but task-level acceptance/handoff validation is prompt-led. No machine-enforced completion contract spans every worker.
- **Failure scenario:** if a terminal exits after editing but before handoff/PROGRESS update, files may persist while the board says IN-PROGRESS. The resume handshake mitigates, but cannot establish whether partial work is correct.

## E. Fallback and reliability

Fallback is not automatic on nonzero exit, malformed output, timeout, or reasoning/implementation failure. The documented trigger is an operator observing stopped/error/blocked/quota output and invoking `agentkit failover` (`herdr-protocol:80-97`). `scripts/failover.py:65-180` builds and starts one next worker; it does not retry itself or inspect quality. A human/lead must decide if repeated test failure warrants stronger reasoning.

Key issues:

1. `scripts/failover.py:163-176` kills and removes the existing terminal before spawning the replacement; failures from kill/rm are ignored, and a new-spawn failure leaves the original terminal gone. Files may remain, but transcript/session continuity is not assured.
2. `scripts/failover.py:104-134` infers current engine from command text and defaults to chain[0] when it cannot identify it. Unknown engine state can select a fallback based on a false starting point. `--to` can select any chain entry, including the current engine (`:115-139`).
3. `scripts/failover.py:22-30` cannot infer `interviewer` or `supervisor`; callers must pass `--role` explicitly, unlike documented generic failover.
4. The default resume brief is generic (`scripts/failover.py:148-152`) and points to `docs/task-plans/` without a task/ticket path. It asks for `git diff` review but does not provide the original worker's prompt or exact first unticked step.
5. `scripts/bootstrap.py:870-873` discards the failover subprocess return code and exits 0 even when failover fails.
6. `scripts/rotate_worker.py:106-120` counts all dirty files except `PROGRESS.md` but proceeds with `--force`; this audit did not invoke rotation. Keep it operator-gated and avoid using it on a shared dirty tree.

**Recommendation:** use failure classes separately: (a) launch/auth/model resolution → preflight and report; (b) quota/transient/provider outage → bounded retry, then operator-approved next provider; (c) malformed output/worker crash → preserve terminal/log and bounded same-provider retry; (d) failing tests or poor reasoning → reviewer/lead diagnoses, then one targeted retry with accumulated evidence; never auto-respawn another writer without checking diff ownership. Preserve old terminal/log until replacement starts successfully and make all CLI exit statuses observable.

## F. Cost and token efficiency

No token, latency, invocation, subscription, or success telemetry was found in the repository. Therefore no actual dollars, tokens/task, savings, duplication rate, or provider ROI can be stated.

Likely cost drivers from workflow design (qualitative, not measured):

- Independent analyst + lead exploration can re-read the same ticket, docs, and code (`jira-work:37-40`; multi-agent-feature-development `:37-46`).
- A developer, reviewer, QA, and lead can each read the full diff and context. Jira workflow invokes reviewer per plan step and QA after build (`jira-work:70-78`).
- Repeated review/QA cycles after amendments can duplicate broad passes when targeted checks would suffice.
- Long-lived coordinator contexts and repeated resume/context injection may be expensive; `PROGRESS.md` and handoffs mitigate context reconstruction, but no token-aware trimming is enforced.
- Static high effort for PM/lead/reviewer and medium for developer/QA may over-spend on routine tasks. Provider fallbacks do not lower cost predictably without measured rates/usage.

The nine role entries do **not** prove nine calls per task: only invoked workers make calls. A routine change can be handled by one developer session; multi-ticket/high-risk work benefits from a lead plus selective independent review/QA. A practical reduced default is **five capabilities**: coordinator/lead (can be the same interactive session for small work), developer, reviewer, QA, and optional discovery specialist (analyst/interviewer combined by need). Git sync is a task utility rather than a model role; supervisor has no implementation template and should not count as a separate agent absent a concrete use case.

Claude alone can plausibly cover these capabilities because all role prompts are provider-neutral and the Claude CLI supports required model/effort flags. That is an operational hypothesis, not proof that Claude is cheaper, more reliable, or higher quality. Subscription plans may have limits/terms not represented in repo. Measure before choosing.

## G. Provider necessity matrix

| Provider | Current value in this repo | Essential? | Recommendation |
|---|---|---|---|
| Claude | Default for PM, lead, developer, analyst, interviewer; supported by templates and local CLI | No single provider is proven essential by repo evidence | Use as benchmark baseline if user already has access; validate login/model entitlements and task quality |
| Codex | First reviewer and fallback for lead/developer; available CLI | Not proven essential | Test on independent code review and implementation tickets; retain only if measured quality/reliability benefit justifies added operational path |
| Gemini/AGY | QA and git-sync primaries; fallback for most roles | Not proven essential | Test on verification and repo-navigation cases; `agy models` could not validate configured model availability here |
| Qwen | No code/config implementation present | No | Do not add absent a measured requirement and provider-specific capability |
| Hybrid low-cost secondary | Chains provide the mechanism, but no cost telemetry or failure-rate evidence | Optional | Keep as outage fallback only after model IDs, auth, permissions and recovery are verified; avoid routine fan-out |

No public benchmark is used as evidence of value. Compare providers on matched repository tasks, same prompt/files, isolated worktrees, blinded review, fixed time/token budget, test outcomes, human correction minutes, latency, and actual billed/plan usage. Suggested sample: 10 representative tasks spanning bug fix, scoped feature, migration review, test generation, and requirements extraction; each provider runs the same task from a reset snapshot. Record costs only from actual provider usage reports.

## H. Security and Git safety

- `core/config/roles.json:3-19` gives Claude and AGY `--dangerously-skip-permissions`; installed help defines these as bypassing permissions/auto-approving tool requests. This defeats normal command/file prompts and has high impact in a worker with a writable checkout.
- `core/templates/*.md` hardcode bypass in the source templates, although `scripts/bootstrap.py:505-514` rewrites commands for installed Herdr templates from role config. Stale already-installed templates can therefore differ from current role config unless bootstrap is rerun with update.
- Codex is configured with `--approve-for-me` and `-a never` (`roles.json:15-19`); CLI help confirms separate automatic-review and “never ask” options. Their combination needs an explicit behavior test before relying on review as a safeguard.
- `core/config/herdr_hook.py:63-94,97-121` denies blind `hc wait` and in-process agent tools, asks for push/PR, and AGY allows any recognized `hc` command with `BypassSandbox: true`. Claude hook only gates subagent/wait/push/PR; other dangerous shell commands pass through hook and rely on CLI permission settings.
- Git worker protocol specifies dirty-tree inspection, task worktrees, targeted staging, and no force-push (`AGENTS.md:50-58`; `herdr-protocol:18-26`). These are largely prompt rules, not all enforced in scripts. `failover.py` and `rotate_worker.py` issue `hc kill/rm` based on worker name without validating a task label.
- No source evidence of dedicated secret redaction or environment-variable filtering for child CLI processes. Treat provider logs/transcripts and inherited environment as provider/host responsibilities; verify locally before multi-tenant use.
- Migration numbering is a skill/manual check; there is no migration system in this repository itself.

## I. Risk register

| Severity | Finding | Evidence |
|---|---|---|
| Critical | Claude/AGY roles can run with permission bypass across the writable repo; hook policy does not constrain general shell for Claude | `core/config/roles.json:3-13`; `core/config/herdr_hook.py:77-94,105-121`; templates `command:` lines |
| High | Failover destroys old Herdr terminal before replacement success; spawn failure may lose access to session transcript | `scripts/failover.py:163-176` |
| High | Failover wrapper exits success regardless of failed child failover | `scripts/bootstrap.py:870-873` |
| High | Model IDs/availability and account entitlements are not checked; unknown identifiers may be rejected or silently mapped by provider | `scripts/bootstrap.py:57-97,234-260`; `roles.json:22-95`; no model catalog adapter |
| High | No token/cost/quality telemetry, so provider necessity and efficiency claims cannot be substantiated | repository search found no usage/cost instrumentation; README positions three-engine failover at `README.md:4,47` |
| Medium | `supervisor` has configured models but no matching role template; `interviewer`/`supervisor` role failover inference absent | `core/config/roles.json:31-37`; `core/templates/` listing; `scripts/failover.py:22-30` |
| Medium | Fallback detection/default current-engine assumption and generic resume brief can choose wrong next engine or repeat work | `scripts/failover.py:104-152` |
| Medium | Handoff/progress completion and worktree exclusivity depend on prompt compliance; not enforced by code locks/validation | `core/skills/herdr-protocol/SKILL.md:18-26,42-56,73-78` |
| Low | CLI help/version checks do not validate auth, effective model resolution, or end-to-end session resume | `scripts/bootstrap.py:823-859`; AGY command failure in audit environment |

## J. Prioritized improvement plan

| Phase / priority | Problem | Proposed solution | Expected benefit | Complexity |
|---|---|---|---|---|
| 1 · Critical | Broad permission bypass is default for Claude/AGY | Prefer sandboxed/accept-edits profiles and narrowly allowed commands; keep bypass an explicit isolated-sandbox opt-in | Reduces arbitrary command/file damage | Medium |
| 1 · High | Failover loses old terminal and hides errors | Preserve original until replacement launch succeeds; propagate exit codes; persist exact task/step/engine metadata; add bounded retry and failure reason | Recoverable failures and truthful status | Medium |
| 1 · High | Model names/flags can drift from installed provider | Add read-only per-provider preflight that reports CLI version, auth state without secrets, model catalog match, effort support, and effective command; fail closed on unknown model | Prevents silent misrouting and wasted calls | Medium |
| 2 · High | Context and handoff are instructions only | Require a structured handoff artifact and validate task ID, ticket, last verified step, changed paths, check result before resume | Less duplicate work/context loss | Medium |
| 2 · Medium | Shared worktree/file ownership can race | Validate task labels before terminal control; prevent overlapping writable scopes or require dedicated worktrees for parallel writers | Avoids collisions | High |
| 3 · High | No measurement of spend or output | Instrument invocation/provider/model, timestamps, task/role, token usage when exposed, retries, test outcomes, and human correction; redact prompt/secrets | Enables cost/quality decisions | Medium |
| 3 · Medium | Fixed nine-role setup encourages redundant calls | Make analyst/interviewer conditional, supervisor non-dispatchable until defined, git-sync utility-only; allow lead to omit reviewer/QA on low-risk tasks under explicit criteria | Lower routine call count | Low |
| 4 · Medium | Provider value is anecdotal | Run matched A/B tasks using same snapshots and rubric; report quality, cost, latency, retries and correction time | Evidence-based provider mix | Medium |
| 5 · Low | Current orchestration is prompt-driven | Consider event/state machine only if measured coordination errors justify added system complexity | Better enforceability at scale | High |

## Testing and validation coverage

Existing tests cover bootstrap/profile generation, command construction, selected hook decisions, dry-run failover, map generation, skill references, and synthetic behavioral transcripts (`scripts/test_bootstrap.py:135-145,246-251`; `scripts/test_behavioural_evals.py:1-9,159-193`). They do not test a real Herdr run or provider call.

Coverage gaps and concrete cases:

- Failover: unknown current engine, current engine absent from chain, same-engine `--to`, missing role prefixes, unavailable binaries, kill/rm errors, spawn failure, child exit code propagation, malformed `hc get --json`, task-specific brief, repeated retry ceiling.
- Adapter/CLI compatibility: golden argv per installed CLI; unsupported flag/model/effort surfaces a clear failure; stdout/stderr/exit-code handling; auth unavailable; timeout and cancellation. There is no adapter abstraction today.
- Handoffs: missing/stale/wrong-task handoff; interrupted worker with dirty files; resume starts at first unticked step; no duplicate ticket execution.
- Concurrency: parallel workers with disjoint worktrees, same-file conflict prevention, task label check before kill/send, worker completion before dependent ticket dispatch.
- End-to-end: scripted fake `hc` and fake engine executables to verify dispatch→completion→handoff→failover without network/API charges; optional live smoke test separately gated.
- Security: hook bypass attempts via shell chaining/quoting/aliases; verify permissions for writes, network, env exposure, and destructive commands under each engine profile.

**Checks run:** CLI version/help and failover help only; no tests or live model calls run. `agy models` was attempted but failed due sandbox state/socket restrictions. Source files/configuration were not edited.
