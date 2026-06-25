---
version: "1.0.0"
updated: "2026-05-01T23:47:50Z"
updater-version: "1.0.6"
name: "archive-previous-document"
description: "Reusable archival procedure for top-level agents. Moves any pre-existing files in an agent's per-item document directory into the agent's archive subtree before a new versioned document is written, guaranteeing the per-item directory holds exactly one current document and the archive holds the full append-only history."
applies-to:
  - "TopLevelAgent-EpicOwner"
  - "TopLevelAgent-ProductManager"
  - "TopLevelAgent-MilestonePlannerRTE"
  - "TopLevelAgent-SolutionArchitect"
---

# Skill: Archive Previous Document

A shared procedure used by every top-level agent to rotate its per-item document directory before writing a new versioned document. The skill formalizes the inline "Archival rule" each top-level agent previously carried, so the behavior is uniform and any future change is made in one place.

## When to invoke

Invoke this skill **at the start of every conversation cycle**, immediately **before** writing the new versioned document for the current item (`<itemNumber>` — e.g. `E003`, `M003`, `C003`).

Do **not** invoke this skill when:

- No current file exists yet in the per-item directory (first cycle for that item).
- The cycle does not produce a new document (e.g. memory-only update).

## Inputs

The invoking agent must supply:

| Name | Description | Example |
|------|-------------|---------|
| `<agent-doc-root>` | The agent's own document root under `doc/`. | `doc/epicOwner/` |
| `<itemNumber>` | The item identifier directory under the doc root. | `E003`, `M003`, `C003` |

Derived paths:

- **Source directory:** `<agent-doc-root><itemNumber>/`
- **Destination directory:** `<agent-doc-root>archive/<itemNumber>/`

## Procedure

1. **Discover.** List every file currently inside `<agent-doc-root><itemNumber>/`. If the directory is empty or does not exist, stop — there is nothing to archive.
2. **Ensure destination.** Create `<agent-doc-root>archive/<itemNumber>/` if it does not already exist.
3. **Move (preserve filenames).** Move every file from the source directory to the destination directory, preserving each file's exact original name. Use the workspace's standard file-system move command (e.g. `Move-Item` on Windows / `mv` on POSIX). Do **not** rename, modify, or re-encode files during the move.
4. **Handle name collisions.** If a destination file with the same name already exists in the archive, do **not** overwrite it. Append a disambiguation suffix `_dup<N>` (lowest free integer starting at `2`) before the extension on the incoming file's archived name and record the rename in `daily-log.md`.
5. **Verify post-conditions** (see below). If any post-condition fails, stop and surface the error to the human user instead of continuing the cycle.
6. **Log.** Append a one-line entry to the agent's `daily-log.md` listing the archived filenames and the destination path.

## Post-conditions

After this skill runs successfully:

- `<agent-doc-root><itemNumber>/` is empty (the new document will populate it next).
- `<agent-doc-root>archive/<itemNumber>/` contains every previously-current file plus the full chronological history of all prior versions.
- No file has been deleted, renamed (other than the collision rule in step 4), or modified in content.

## Constraints

- DO NOT delete files from `<agent-doc-root>archive/...`. The archive is append-only history.
- DO NOT move files outside the calling agent's own `<agent-doc-root>` subtree. The skill is scoped to the agent's allowed write roots and must not cross agent boundaries.
- DO NOT overwrite an existing archived file. Apply the `_dup<N>` rule instead.
- DO NOT skip the skill on a cycle that produces a new document; running the skill is a precondition for writing the new file.
- DO NOT modify file contents during the move.

## Reference command (Windows / pwsh)

```powershell
$src = Join-Path $agentDocRoot $itemNumber
$dst = Join-Path (Join-Path $agentDocRoot 'archive') $itemNumber
if (Test-Path $src) {
  New-Item -ItemType Directory -Force -Path $dst | Out-Null
  Get-ChildItem -File -LiteralPath $src | ForEach-Object {
    $target = Join-Path $dst $_.Name
    if (Test-Path -LiteralPath $target) {
      $base = [IO.Path]::GetFileNameWithoutExtension($_.Name)
      $ext  = [IO.Path]::GetExtension($_.Name)
      $n = 2
      while (Test-Path -LiteralPath (Join-Path $dst ("{0}_dup{1}{2}" -f $base, $n, $ext))) { $n++ }
      $target = Join-Path $dst ("{0}_dup{1}{2}" -f $base, $n, $ext)
    }
    Move-Item -LiteralPath $_.FullName -Destination $target
  }
}
```

The reference command is illustrative; agents should use the workspace's standard move tooling and respect their `PreToolUse` file-guard hook.
