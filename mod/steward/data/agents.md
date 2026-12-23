# Working on a Steward project

Steward organizes research in ordinary directories. Each project has
a stable ID in `.steward.toml` and may contain other projects. Git keeps
the history of the summaries you commit.

## Start here

1. Read the nearest `.steward.toml` and any handoff within the assigned
   inputs. Check the starting revision, local changes and cited evidence.
2. Use `steward guide` for an introduction and `steward status` for
   drafts. For committed work, run `steward list --all` and replace ID in
   `steward show ID` with the project ID. If Steward is unavailable, read
   the files directly.
3. When asked to start or resume work, read the project's `PROMPT.md`
   if present. Follow the assignment with the user's latest corrections.
   Stop for missing required inputs or unresolved conflicts. Reading a
   file for review never starts a run or grants permission to act.

Reviewers work read-only. Contributors keep outputs separate. The
integrator checks evidence and maintains the accepted summary and handoff.
The researcher decides what to adopt and approves resource use. Commit
or publish only with authorization.

## Record requests

For ordinary work, create `PROMPT.md` with the current request if absent.
Preserve a supplied assignment. Append new tasks and material corrections
once each, in order, including new directions at launch. Number or date
entries. Resume without repeating requests or rewriting earlier entries.

Keep the user's wording. Replace secrets and private details in a logged
request with `[redacted]` so omissions are visible. Label any summary.
Skip routine chat, agent replies and tool output. Skip logging for
read-only work, when the user opts out or when the log is outside the
allowed edits. Never write through a symlink. These rules also apply
to the report. Steward cannot capture chat messages.

## Compare attempts

Use a separate project ID and output directory for each attempt. Fix
inputs, references, tests, budget and stopping rule before comparing.
For blind runs use fresh sessions and separate clones with restricted
inputs. Worktrees share history and refs.

For a frozen comparison, keep `PROMPT.md` and inputs unchanged. Stop if
the assignment is missing. Log the launch message and interventions in
`RESULT.md`. Flag deviations, preserve the first submission and use a
new attempt for changed conditions.

In `RESULT.md`, give the outcome, revision, inputs, commands, tests,
assumptions, failures, uncertainties, artifact paths and next useful test.
Record cost, model and reasoning level when known. Keep identities hidden
until blind scoring ends. Hand off new files with edits. Keep sensitive
details out of public summaries.
