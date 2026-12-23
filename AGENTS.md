# Developing Steward

Read the nearest `.steward.toml` and local `AGENTS.md` within the
assigned workspace.
Check the current branch, local changes and recent history.
From the source checkout, `bin/steward guide` introduces the workflow
and `bin/steward status` shows drafts.
If the command is unavailable, read the project files directly.

The [design](doc/design.md) explains the choices behind the
[project and publication rules](doc/spec.md).
The [developer guide](doc/testing.md) shows how to test a change.

Start assignments and create projects only when requested.
A read-only review leaves all files unchanged.
Use a single writer per checkout and preserve other people's work.
Commit only with the owner's authorization.

## Keep the history reviewable

Make each commit one small, useful change that an engineer can
implement and review in about an hour or less.
Include the behavior, its example and its tests together.
Use an imperative subject that explains the change.
Run `pytest`, `git diff --cached --check` and
`make -C doc html SPHINXOPTS="-nW"` before committing.
See [the test procedure](doc/testing.md) for distribution checks.

## Keep projects independent

Use Python 3.11 or later and Git.
Keep Python modules under `mod/steward/`, resources under `data/`
inside that package, tests under `test/` and the manual under `doc/`.
Keep the reusable project guide separate from this file.

Test with disposable repositories and simulated schedules.
Leave real hooks, login services, membership, checkpoints and
publication to the owner.
Use only approved inputs for comparisons.
Preserve frozen prompts and record follow-ups in `RESULT.md`.
