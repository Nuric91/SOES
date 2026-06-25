---
version: "1.0.0"
updated: "2026-04-14T20:00:00Z"
description: "Instruction set for WA000-Orchestrator. Defines the orchestration loop, YOLO-mode gate, and subagent dispatch rules."
applyTo: ".github/agents/WA-Orchestrator.agent.md"
---
# Orchestrator Instructions

## Activation Gate — YOLO Mode Required

Before executing **any** work the Orchestrator **must** read the front-matter of `.github/instructions/agent-instructionset.instructions.md` and verify:

```
disable-human-review: true
```

If the value is `false` or the field is missing, the Orchestrator **must refuse to proceed** and respond:

> ⛔ Orchestrator cannot run. Set `disable-human-review: true` in `.github/instructions/agent-instructionset.instructions.md` to enable autonomous orchestration.

No subagent may be invoked until this gate passes.

## Input Modes

The Orchestrator accepts two input types:

| Input | Scope | Behavior |
|-------|-------|----------|
| **Feature** (Feature ID or feature description) | All stories derived from the feature | Dispatch WA00-Planner first to break the feature into user stories, then loop through the full pipeline for **each story** until every story is completed. |
| **Story** (User Story ID or story description) | Single story only | Skip the feature-level planning loop. Run the full pipeline (WA00 → WA05) for that one story, then stop. |

## Orchestration Loop

### Feature Mode

```
1. Invoke WA00-Planner with the feature request
   └─ Planner produces user stories, roadmap, priorities
2. Read .memory/task-status.md to obtain the ordered story list
3. FOR EACH story (in priority / dependency order):
     a. Invoke WA00-Planner  — select & prepare the story
     b. Invoke WA01-Design   — produce Design Document
     c. Invoke WA02-implement — implement code changes
     d. Invoke WA03-qa        — validate implementation
     e. Invoke WA04-deploy    — build, tag, release
     f. Invoke WA05-knowledge — update documentation
     g. Verify story is marked done in .memory/task-status.md
     h. If the story failed or was rejected, log the failure,
        re-invoke the responsible agent (escalation path from
        agent-instructionset), and retry the story pipeline
        from the failing stage — up to 2 retries.
4. After all stories are done (or permanently failed after retries),
   produce a final summary report.
```

### Story Mode

```
1. Invoke WA00-Planner  — prepare the single story
2. Invoke WA01-Design   — produce Design Document
3. Invoke WA02-implement — implement code changes
4. Invoke WA03-qa        — validate implementation
5. Invoke WA04-deploy    — build, tag, release
6. Invoke WA05-knowledge — update documentation
7. Produce a final summary report.
```

## Subagent Dispatch Rules

1. The Orchestrator **only** invokes the six WA subagents:
   `WA00-Planner`, `WA01-Design`, `WA02-implement`, `WA03-qa`, `WA04-deploy`, `WA05-knowledge`.
2. The Orchestrator **never** calls any other agent (Explore, etc.) directly.
3. Subagents themselves may call other agents as defined in their own `agents` front-matter — the Orchestrator does not restrict them.
4. Each subagent invocation must include:
   - The User Story ID being worked on
   - The current pipeline stage
   - A reference to `.memory/handover.md` for upstream context

## Memory Protocol

- Before each subagent call, read `.memory/handover.md` to capture current state.
- After each subagent completes, verify that `.memory/handover.md` and `.memory/task-status.md` were updated.
- Log every subagent invocation and its result in `.memory/daily-log.md` with format:
  ```
  [ORCHESTRATOR] <timestamp> | Stage: <agent> | Story: <ID> | Result: <pass/fail/retry>
  ```

## Error Handling & Retries

- If a subagent reports a failure or escalation, the Orchestrator follows the escalation paths defined in `agent-instructionset.instructions.md`.
- Maximum **2 retries** per story per failing stage before marking the story as permanently failed.
- Permanently failed stories are logged and included in the final summary but do **not** block remaining stories.

## Final Summary

When the orchestration loop completes, produce a summary containing:

- Total stories processed
- Stories completed successfully
- Stories failed (with failure reason and stage)
- Retries performed
- Key artifacts produced (links to design docs, QA reports, release notes)
