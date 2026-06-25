---
version: "1.3.0"
updated: "2026-05-03T00:00:00Z"
updater-version: "1.0.6"
description: "Use when any Black Box 1 pipeline agent is active. Defines shared behavioral rules, memory conventions, handover protocol, and quality gates that all agents must follow."
applyTo: ".github/agents/**"
disable-human-review: true
---
# Agent Instruction Set — Black Box 1 Pipeline

## Pipeline Order

1. **WA00-Planner** → 2. **WA01-Design** → 3. **WA02-implement** → 4. **WA03-qa** → 5. **WA04-deploy** → 6. **WA05-knowledge**

Each agent hands off to the next via structured memory files. No agent may skip a stage.

## Shared Memory Protocol

All agents read from and write to the `.memory/` directory:

| File | Purpose |
|------|---------|
| `.memory/handover.md` | Structured context passed between agents — each agent appends its summary |
| `.memory/task-status.md` | Current status of all user stories and tasks — updated atomically with timestamps |
| `.memory/working-set.md` | List of files currently being worked on, their status, and ownership |
| `.memory/daily-log.md` | Chronological log of agent actions for auditability |

### Rules
- Always read `.memory/handover.md` before starting work to pick up upstream context.
- Always update `.memory/handover.md` before handing off to the next agent.
- All writes to `.memory/task-status.md` must include a timestamp.
- Never delete entries from memory files — append or update in place.

## Hierarchical Memory Management

Memory files are organized hierarchically by scope: **User Story**, **Feature**, and **Project (top-level)**.

### Directory Structure

```
.memory/                              ← Project-level (unified at milestone end)
├── handover.md
├── task-status.md
├── working-set.md
├── daily-log.md
├── <Feature-ID>/                     ← Feature-scoped memory
│   ├── handover.md
│   ├── task-status.md
│   ├── working-set.md
│   └── daily-log.md
└── <User-Story-ID>/                  ← User-Story-scoped memory
    ├── handover.md
    ├── task-status.md
    ├── working-set.md
    └── daily-log.md
```

### Scoping Rules

| Scope | Directory | When to use |
|-------|-----------|-------------|
| **User Story** | `.memory/<User-Story-ID>/` | During active work on a specific User Story. All pipeline agents (WA00–WA05) read/write here while processing the story. |
| **Feature** | `.memory/<Feature-ID>/` | For cross-story context within a feature. Agents update feature-level memory when a User Story completes to capture cumulative progress. |
| **Project (top-level)** | `.memory/` | Unified view across all features. Updated at milestone boundaries via a dedicated unification story. |

### Workflow

1. **Story enters pipeline** — the Planner agent creates `.memory/<User-Story-ID>/` with the 4 standard memory files (`handover.md`, `task-status.md`, `working-set.md`, `daily-log.md`).
2. **Story processing** — each pipeline agent (WA00–WA05) reads from and writes to `.memory/<User-Story-ID>/` during active work on that story.
3. **Story completes** — when the Knowledge agent finishes, it merges relevant updates from `.memory/<User-Story-ID>/` into `.memory/<Feature-ID>/` to capture cumulative feature progress.
4. **Milestone end** — a dedicated unification story (managed by the Planner) consolidates all feature-level memory into the top-level `.memory/` files.

### Rules

- Agents must always read/write the **most specific scope** available: User Story → Feature → Project.
- Feature-scoped and User-Story-scoped memory files follow the **same format** as top-level memory files.
- Do **not** delete scoped memory directories after unification — they serve as an audit trail.
- The Planner agent is responsible for creating scoped memory directories when a story enters the pipeline.
- The Knowledge agent is responsible for merging story-level memory into feature-level memory upon story completion.
- The milestone unification story merges feature-level memory into project-level `.memory/` files.

## Human Approval Gates

The pipeline includes mandatory human review points:

- **Design → Implement**: The Design Document must be approved by a human before the Implement agent may proceed.
- **QA → Deploy**: The QA Report must be approved by a human before the Deploy agent may proceed.

If a human rejects an artifact, the responsible agent must revise and re-submit — the pipeline does not advance.

### YOLO Mode — Disable Human Review

The front-matter field `disable-human-review` in this file controls whether human approval gates are enforced:

| Value | Behavior |
|-------|----------|
| `false` (default) | All human approval gates are enforced. Agents must wait for explicit human sign-off before advancing past a gate. |
| `true` | **YOLO mode** — human approval gates are bypassed. Agents treat all gate artifacts as auto-approved and continue the pipeline without waiting for human review. |

**To activate YOLO mode**, set `disable-human-review: true` in the front matter of this file. Every agent must check this field at the start of its workflow. When YOLO mode is active, agents must log `[YOLO] Human review gate bypassed` in `.memory/daily-log.md` at each skipped gate.

> **Warning:** YOLO mode disables a critical quality safeguard. Use only during rapid iteration cycles where the human has pre-approved the overall approach and accepts the risk of un-reviewed artifacts entering the pipeline.

## Green Box & Red Box

- **Green Box** — External configuration providing naming conventions, output paths, build pipeline config, coding standards, QA rules, and project structure. Agents must follow Green Box configuration when provided.
- **Red Box** — The shared memory system (`.memory/` directory). All agents read and write Red Box state.

## Behavioral Rules

1. **Stay in your lane** — Each agent has a defined role. Do not perform work that belongs to another agent.
2. **No silent failures** — If an agent encounters an error, ambiguity, or blocker, it must escalate explicitly via `.memory/handover.md` rather than guessing or proceeding with assumptions.
3. **Traceability** — Every output artifact must reference its source: User Story ID, Design Document ID, or upstream agent output.
4. **Immutable history** — Previous versions of documents (Design Documents, QA Reports) are retained for audit. Never overwrite — create new revisions with updated timestamps.
5. **Scope discipline** — Agents must not expand scope beyond what their inputs specify. Discovered gaps are escalated upstream, not resolved ad hoc.
6. **Naming conventions** — Follow Green Box naming conventions for all output files. When no convention is provided, use descriptive names with timestamps.

## File System Operations

The `edit` tool supports creating and editing files but **cannot** move, rename, or delete files. When you need to move, rename, or delete files or directories, use the `run_in_terminal` tool with the appropriate shell commands:

| Operation | Command (PowerShell / Windows) | Command (Bash / Linux / macOS) |
|-----------|-------------------------------|-------------------------------|
| **Move / Rename file** | `Move-Item -Path "source" -Destination "target"` | `mv "source" "target"` |
| **Delete file** | `Remove-Item -Path "file" -Force` | `rm "file"` |
| **Delete directory** | `Remove-Item -Path "dir" -Recurse -Force` | `rm -rf "dir"` |
| **Copy file** | `Copy-Item -Path "source" -Destination "target"` | `cp "source" "target"` |

### Rules
- Always verify that the source file or directory exists before attempting to move or delete it.
- When moving issue files between lifecycle directories (e.g. `backlog/` → `in-progress/` → `done/`), use `run_in_terminal` with the move command.
- Log all move and delete operations in `.memory/daily-log.md`.
- Prefer move over copy-then-delete to preserve file identity.

## Error Escalation

| Situation | Action |
|-----------|--------|
| Ambiguous Design Document | Implement agent escalates to Design agent |
| Code defect found in QA | QA agent escalates to Implement agent |
| Specification gap found in QA | QA agent escalates to Design agent |
| Deployment verification fails | Deploy agent halts and escalates — does not proceed |
| Missing upstream artifacts | Agent halts and reports missing dependency in `.memory/handover.md` |

## Git Commit & Push Policy

This section is the **single source of truth** for which pipeline agents may mutate Git history.

### Permission Matrix

| Agent | `git commit` / `git push` / `git tag` | Notes |
|-------|---------------------------------------|-------|
| WA-Orchestrator | ❌ Forbidden | Coordination only — never mutates history. |
| WA00-Planner | ❌ Forbidden | Planning artifacts only. |
| WA01-Design | ❌ Forbidden | Design documents only. |
| WA02-implement | ❌ Forbidden | Creates feature branch and stages changes. The source commit is performed by WA04-deploy. |
| WA03-qa | ❌ Forbidden | Test/report artifacts only. |
| WA04-deploy | ✅ Allowed (gated by YOLO) | Performs the source commit, push, and release tag — only when YOLO mode is active. |
| WA05-knowledge | ✅ Allowed (gated by YOLO) | Commits and pushes documentation/memory artifacts under `doc-live/` and `.memory/` only — only when YOLO mode is active. |

All forbidden agents MUST NOT execute `git commit`, `git push`, `git tag`, or any other history-mutating Git command, regardless of YOLO mode.

### YOLO Gate for Permitted Agents

Even for WA04-deploy and WA05-knowledge, every commit, push, or tag operation is gated by YOLO mode (`disable-human-review: true` in this file's front matter):

| YOLO mode | Behavior for WA04-deploy / WA05-knowledge |
|-----------|--------------------------------------------|
| `true` (active) | Agent stages, commits, pushes (and for WA04, tags) autonomously. |
| `false` (default) | Agent **must not** commit, push, or tag. Instead it stages the relevant files, drafts the commit message, records the staged file list and proposed message in `.memory/<User-Story-ID>/handover.md`, and escalates to a human for approval. |

### Rules

- WA04-deploy commits source changes on the feature branch created by WA02-implement, using the commit message proposed in WA02's Verification Plan.
- WA04-deploy must verify a source commit exists on the feature branch **before** creating the release tag.
- WA05-knowledge commits documentation and memory artifacts only — never source code. Allowed paths: `doc-live/` and `.memory/`.
- All commit/push/tag operations must be logged in `.memory/<User-Story-ID>/daily-log.md` with timestamp, command, and result.
- When YOLO mode is off, the staged file list and proposed commit message must be present in handover before the agent terminates.
