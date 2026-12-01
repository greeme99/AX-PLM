---
name: external-source-md-import
description: Import source files packaged as Markdown code blocks into the AX-PLM tree with duplicate, path, protected-file, and overwrite checks. Use when source arrives from another Windows PC as one or more PLM-*.md bundles.
metadata:
  short-description: Safely restore external Markdown source bundles
---

# External source Markdown import

Use this skill when an external developer provides Markdown files that contain source bundles. Treat the Markdown as an import manifest, not as a file to commit as application source.

## Required workflow

1. Read the project `AGENTS.md`, current `CLAUDE.md`, relevant domain plan, and the supplied Markdown files before changing files.
2. Run the importer in preview mode first.

   ```powershell
   pwsh -NoProfile -File .Codex/skills/external-source-md-import/scripts/import-source-md.ps1 `
     -InputPath Source_Move
   ```

3. Check the preview for duplicate paths, new files, and content changes. Duplicate paths are acceptable only when their normalized contents are identical.
4. Apply only after the user has requested the import.

   ```powershell
   pwsh -NoProfile -File .Codex/skills/external-source-md-import/scripts/import-source-md.ps1 `
     -InputPath Source_Move -Apply
   ```

5. If an existing file differs, stop and report the path and source documents. Do not use `-AllowChanges` unless the user explicitly approves replacing that existing source.
6. Do not import the Markdown bundles themselves, generated output, dependency folders, secrets, or environment files unless the user explicitly includes them.
7. After applying, run the narrowest relevant compile, typecheck, test, and contract checks. Record the result in the project context notes when the project workflow requires it.
8. Git add, commit, branch merge, and push are separate actions. Perform them only when explicitly requested.

## Safety invariants

- Only relative paths below the project root are accepted. Absolute paths and `..` traversal are rejected.
- The importer reads an outer four-backtick fence; inner three-backtick examples remain file content.
- Existing files are never overwritten by default. `-Apply -AllowChanges` is required for intentional replacement.
- Existing `.claude/`, `agents/`, `CLAUDE.md`, and `AGENTS.md` files may be verified as identical but may not be replaced by this skill.
- A failed import must leave the tree unchanged. The script validates the complete bundle before writing any file.
- Preserve the original Markdown bundles outside the imported source tree for audit and recovery.

## Output

Report the number of bundles, code blocks, unique paths, identical duplicates, created files, skipped identical files, blocked conflicts, and validation commands. If a conflict is found, do not claim the import completed.
