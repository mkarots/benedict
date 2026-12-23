Status: Current

# Progress loop

One-sentence summary:
The progress loop is off until `BENEDICT_PROGRESS=1`. When it is on, the Slack process surveys each onboarded project and takes at most one next action: ask a question, open a GitHub issue, or mark work as ready to implement.

## 1. Overview

**What:**
A cycle in the Slack process. For every onboarded channel it builds a snapshot, asks Claude for one next action, and executes it.

**Why:**
Slack conversation and MCP wait for a person. This loop is how an enabled process spends idle time on the next milestone step.

**When to use:**
- Leave `BENEDICT_PROGRESS` unset for a local trial. The timer does not start. `@benedict progress` returns an error.
- Set `BENEDICT_PROGRESS=1` and restart the Slack process to turn the loop on. The same switch enables the Slack command.
- After it is on, leave `make run` up. The first cycle waits `BENEDICT_PROGRESS_START_DELAY_S` seconds (default `120`), then repeats every `BENEDICT_PROGRESS_INTERVAL_S` seconds (default `21600`).
- Reply in a progress-question thread to clear the wait. That reply does not start the next action. The next action waits for the timer or another `@benedict progress`.

How this loop sits next to Slack conversation and MCP: [System design](architecture.md). Env catalog: [Configuration](configuration.md).

## 2. Non-Goals

Not responsible for:

- Opening or merging pull requests (no coding executor yet)
- Calling Cursor. MCP is still Cursor → Benedict (read-only)
- Notion pages, Google Docs, or Slack history in the snapshot (Slack chat can still use `run_notion`)
- Replacing Slack conversation or MCP `ask_benedict`

Out of scope: a general shell, force-push, closing issues, or acting on a repo that is not onboarded.

## 3. Key Concepts & Terminology

| Term | Meaning |
|------|---------|
| Snapshot | Facts for one project: `.metadata.benedict` purpose, truncated README and roadmap, open issues/PRs, known labels, recent workspace actions, last progress action, pending question thread |
| Decision | JSON from the model: `skip`, `ask`, `issue`, or `implement` |
| Ask | A blocking Slack question. Further unattended actions wait for a reply in that thread |
| Issue | `gh issue create` in the workspace checkout, then a Slack notice. This path does not ask for confirmation |
| Implement | Ready for a PR. v1 files or points at an issue and tells Slack. It does not open a PR |
| Progress store | `state.json` → `progress.projects` (last action, pending thread) |

## 4. High-Level Design

```
BENEDICT_PROGRESS=1
timer / @benedict progress
        │
        ▼
  ProgressService.run_one(channel)
        │
        ├── SnapshotCollector  (workspace files + run_github)
        ├── ActionDecider      (Claude → JSON)
        └── ActionExecutor     (Slack post and/or gh issue create)
                │
                ▼
        Slack channel + operator UI run (source=progress)
```

**Main components** (`src/benedict/progress/`):

- `snapshot.py` — read local files, list GitHub issues/PRs via `RunGithubTool`
- `decide.py` — constrained JSON decision
- `execute.py` — Slack poster + issue create
- `cycle.py` — one action per project, process-wide lock, operator-UI run
- `scheduler.py` — daemon thread in `main.py`, started only when the loop is enabled and an LLM is present
- `store.py` — pending-question and last-action fields in `state.json`

**Data flow:**
List onboarded channels from `state.json`. For each, collect a snapshot, skip if a progress question is unanswered, skip if the checkout is missing, decide, execute, record.

**Key invariants:**

- At most one action per project per cycle
- One process-wide lock serializes cycles across every onboarded repo
- Conversation-path GitHub mutations still require asking the user. This loop may create issues without a confirmation prompt
- The loop does not merge, close, or comment
- An exact open-issue title match, ignoring case and extra spaces, skips a new issue
- Labels on created issues must already exist on the repo

## 5. API / Interface

### Slack

These commands work only when `BENEDICT_PROGRESS=1` and the Slack process has an LLM.

| Command | Effect |
| --- | --- |
| `@benedict progress` | Run this channel now |
| `@benedict progress now` | Same, and ignore a pending question |
| `@benedict progress all` | Run every onboarded repo |

`run progress`, `this`, `here`, and `force` are accepted aliases. `force` is the same as `now`.

A human reply in the pending question thread clears the wait. No mention is required. The Slack app must receive `message.channels`, and `message.groups` in private channels, or that reply never reaches Benedict.

### Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `BENEDICT_PROGRESS` | unset (off) | Set `1`, `true`, `on`, or `yes` to enable the loop and `@benedict progress` |
| `BENEDICT_PROGRESS_INTERVAL_S` | `21600` (6 hours) | Time between full cycles |
| `BENEDICT_PROGRESS_START_DELAY_S` | `120` | Delay before the first cycle |

`ANTHROPIC_API_KEY` is required to start the loop. `gh` is required to list issues and to create them. `ask` and `skip` can still run when GitHub listing fails.

### Decision JSON

Input: snapshot text (repo, purpose, README, roadmap, open issues/PRs, labels, last action, GitHub error if listing failed).

Output:

- `action`: `skip` \| `ask` \| `issue` \| `implement`
- `reason`: one sentence
- `title` / `body`: required for `ask` and `issue`
- `labels`: optional, filtered to labels that exist
- `issue_number`: optional, for `implement`

## 6. Happy Path Example

Step 1: You set `BENEDICT_PROGRESS=1`, onboard `#widget` to `acme/widget`, and leave `make run` up.

Step 2: Two minutes later the loop snapshots the repo and asks Claude for one action.

Step 3: Claude may return `skip`, `ask`, `issue`, or `implement`. If the action is `issue`, Benedict runs `gh issue create` and posts the URL in `#widget`. Nobody confirmed that create in Slack.

Result: The operator console shows a run with `source=progress`. The channel is unchanged on `skip`, has a question on `ask`, or has an issue URL on `issue`.

## 7. Edge Cases & Failure Modes

What can fail:

- Loop left off: timer does not start, and `@benedict progress` says the loop is not running
- Missing checkout, missing `gh`, unauthenticated `gh`, LLM error, Slack post error
- Model returns prose instead of JSON
- Issue labels do not exist
- A previous question is still unanswered
- Slack app does not subscribe to `message.channels` / `message.groups`, so a thread reply never clears the wait

How failures are handled:

- Unusable decisions become `skip` and are logged
- Unknown labels are dropped, then `gh issue create` retries with no labels
- Cycle errors are isolated per project; other projects still run
- Operator UI records the run; exceptions do not crash Slack

What the system guarantees:

- One cycle runs at a time in the process
- A pending ask blocks further unattended actions until a thread reply or `progress now`

## 8. Constraints & Assumptions

- The Slack process must stay running. MCP does not run this loop
- Enabling the loop is process-wide. Every onboarded repo is in the next cycle
- GitHub writes use the host `gh` login
- Cursor cannot be started from Benedict today. MCP does not reverse that
- Notion is not in the snapshot
- Default interval is hours, to avoid issue spam
- An `implement` Slack message asks you to reply when the work is done. That reply does not set the pending-question wait. Only `ask` does

## 9. Alternatives Considered

Option A — Only Slack suggestions, never mutate GitHub — rejected because that is still a chatbot. The goal is a filed issue or a blocking question by morning.

Option B — Benedict calls Cursor MCP as a client — rejected for v1. MCP.md forbids Benedict-as-MCP-client. The coding executor should be a later `PullRequestOpener` (Cursor SDK is the likely implementation).

Option C — Confirm every GitHub create in Slack before executing — rejected for this path when the loop is on. Ask is used when a product decision is missing. The loop stays off until `BENEDICT_PROGRESS=1` so a local trial does not take that write path.

## 10. Open Questions

Q1: Should `implement` invoke the Cursor SDK (local or cloud) to open a PR?

Q2: Should Notion pages join the snapshot? `run_notion` exists on the conversation path; the snapshot still does not include Notion.

Q3: Should enabling the loop be per repo, rather than one process-wide switch?

## 11. Appendix

Code: `src/benedict/progress/`. Tests: `tests/unit/test_progress.py`.
