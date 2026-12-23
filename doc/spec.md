# Projects and publication

A working directory tells us what we can work on today.
When we ask which result went into a paper, we need the record at a
particular Git revision.
This page describes how Steward finds the two records, what it makes
public and which files it can change.
See the [command reference](commands.md) for the available options.

## Projects and records

A **project** is a directory with one regular UTF-8 TOML file named
`.steward.toml`.
This is a complete project marker.

```toml
id = "dust"
```

The same rules apply to an idea, a verification, a paper or a whole
research environment at any depth.
The ID names the investigation and a Git commit identifies a version
of its record.
Reproducing a result also requires the inputs, code, methods and
evidence.

### Marker schema

Only `id` is required.
Missing strings are absent unless a default is shown.
Omitted tables and lists are empty.
Field names are case sensitive.

| Key | Type and meaning | Public representation |
| --- | --- | --- |
| `id` | String matching `[a-z0-9][a-z0-9-]*` in full. Stable across moves. | ID |
| `title` | Nonempty string, default ID | Title |
| `status` | String, default `idea`. Also `active`, `waiting`, `parked`, `done`, `archived`. | State. Other strings become `unknown` for review. |
| `updated` | TOML local date or valid `YYYY-MM-DD` string | ISO date or undated |
| `question`, `finding`, `next`, `evidence` | Strings recording the question, result, next decision and evidence locations | One line each, with whitespace folded |
| `publish` | Boolean, default `true` | Controls inclusion |
| `children_path` | `"."` by default or a single directory name | Determines hierarchy |
| `[relations]` | `uses`, `verifies`, `derived_from`, `cites` and `related` each take an array of IDs | Visible directed references |
| `[children.NAME]` | Independent checkout named `NAME`. Optional strings `git` and `branch`. | Membership only |
| `[defaults]` | Local [preferences](#preferences) | Settings only |
| `initials` | Nonempty string for a profile. Default first two ID characters, uppercase. | Direct profile only |
| `[archive.ID]` | Nonempty `title` and absolute HTTPS `url` with host and no user information | Archived reference |
| `[preservation].status` | One of `pending`, `at-risk`, `verified`, `recompute`, `discard` | Flag the first two for attention |
| `[agent]` and other unrecognized fields | Investigator-owned metadata, such as model, prompt, input versions or budget | Omit |

Validate known fields before use.
For a wrong type, invalid date, malformed ID or other invalid known
value, identify the file and key.
A string such as `"false"` cannot stand for a Boolean.
Allow unknown keys and omit them from views.
Reading a marker or generating other files must leave the marker
intact.

### Membership

By default `init` takes the directory name as the title and uses its
lowercase letters and digits, separated by hyphens, for the ID.
Supply `--id` if the name gives no usable ID.
The presets `--workspace`, `--program` and `--software` put children in
`pro/`. The other presets use the default layout.
An explicit `--children-path` takes precedence.

Each parent specifies where to look for its immediate children.
With `children_path = "."` they sit beside the marker.
With `children_path = "pro"` they sit in `pro/`.
A name is one printable, nonblank path component with no leading dot,
slash or backslash.
Skip dot directories and stop at an unmarked directory.
Reject links on selected project paths, markers and child containers.

Visit the parent first, then its children in Unicode code point order
by directory name.
The name can differ from the project ID.
Every visited marker needs a unique ID, including profiles and
projects withheld from publication.
Report both paths on a duplicate.
Relations can cross the tree or form cycles and never determine
membership.

A tracked child marker shares the parent's history.
In [the lab example](#one-lab-three-repositories), the parent declares
each independent child, which commits its marker in its own repository.
Skip submodule pointers and duplicate linked worktrees.
Discovering a checkout, profile or URL grants no permission to run
code or retrieve data.

### Python environments

A project can share its root with a Python environment or keep the
environment in a subdirectory.

| Layout | Steward marker | Python environment files |
| --- | --- | --- |
| Shared root | `.steward.toml` | `pyvenv.cfg`, `bin/activate`, `lib/` |
| Nested | `.steward.toml` | `.venv/pyvenv.cfg`, `.venv/bin/activate`, `.venv/lib/` |

Python or uv owns the environment, including `bin/activate`.
Steward works with either layout and without an environment.
Activation can change which executable the shell finds.
It leaves project selection alone.
Keep the environment for developing **Steward itself** in a
subdirectory or elsewhere, since the checkout owns `bin/steward`.
See [Choosing the command](design.md#choose-the-command).

## Select the scope once

| Term | Meaning |
| --- | --- |
| **Current project** | Nearest marked directory at or above the working directory. |
| **Scope** | Project selected for this command. Its path is `.` in the result. |
| **Workspace** | Outermost enclosing project up to the active boundary. Use local ancestry for preferences and placement, committed ancestry for publication. |
| **Repository** | Git checkout containing the scope. Several projects can share it. |
| **Publication branch** | A configured local branch, normally `main`, whose committed markers supply a view. |

1. Resolve an explicit `--root PATH` from the working directory.
   It must name a marked directory. It overrides `STEWARD_ROOT` for
   this call.
2. Otherwise use the current project.
   If outside any project, an active `STEWARD_ROOT` supplies the
   scope.
   Without either, report how to use `init` or `--root`.
   Inside an unrelated marked project, refuse to redirect to an active
   workspace.
   Require explicit selection.
3. For preferences and draft placement, use each parent's working
   `children_path`.
   For publication, determine enrollment from Git as described under
   [Revisions](#revisions).
   In each walk the child must be directly in the corresponding child
   container.
   Stop at a gap or at the active boundary.
   For published reads and builds, check `STEWARD_ROOT` against the
   publication ancestry.
   For a draft with no committed marker, use its local ancestry.
   **Walking up never widens the scope.**
   Views descend from the scope.

`init PATH` and `scan PATH` take literal filesystem destinations or
sources relative to the working directory.
They skip scope discovery and reject `--root`.
`add SOURCE` resolves a file or folder from the working directory
and places the result under the **scope**.

### Scope examples

Let `L` denote the absolute path to `lab` in
[the lab example](#one-lab-three-repositories).
Assume `STEWARD_ROOT` is unset unless specified.
Working in an unmarked subdirectory selects the same enclosing
project, but relative paths such as `..` still start at the working
directory.

| Working directory | Command after `steward` | Selection or effect |
| --- | --- | --- |
| `L/pro/flow/a` | `list --all` | Only `a` |
| `L/pro/flow/a` | `build` | Write both views in `a/` |
| `L/pro/flow/a` | `add c` | Preview `L/pro/flow/a/c` |
| `L/pro/flow/a` | `--root .. list --all` | `flow, a, b` |
| `L/pro/flow/a` | `--root L build` | Write the lab views in `L` |
| `L/pro/flow` | `work --list` | Worktrees of the lab repository |
| `L/pro/solver` | `--head show solver` | Solver checkout's HEAD |
| Unmarked directory outside the lab, `STEWARD_ROOT=L` | `list --all` | Lab portfolio |
| Unrelated marked directory, `STEWARD_ROOT=L` | `build` | Error, no writes |

### Preferences

| Setting | Default | Meaning |
| --- | --- | --- |
| `branch` | `"main"` | Local publication branch |
| `review_limit` | `3` | Positive integer counting decisions, independent of the number of projects |
| `min_seconds` | `60` | Nonnegative integer delay in seconds |
| `daily_at` | `"00:00"` | Local time in 24-hour `HH:MM` form |


For configuration, search outwards from the scope for the nearest
marked child named `profile` and independently for `steward`.
Only the profile contributes preferences.
Apply the limit, delay and time in the following order, with later
values taking precedence.

1. Built-ins, then the nearest profile's `[defaults]`.
2. Project `[defaults]` from workspace to scope.
3. All `etc/config.toml` files from workspace to scope.
4. All `etc/local.toml` files in the same order.

The `[defaults]` table accepts the limit, delay and time.
Settings files use top-level keys and may also set `branch`.
Reject unknown settings in these files.
An optional `[storage]` table there records string locations `home`,
`work`, `scratch` and `archive` and an integer `purge_days` for
inspection only.
The `etc/` directory is optional.
Keep local overrides out of Git.
Preferences come from local files.
Membership and child branch overrides come from committed
declarations.

### Revisions

Each repository normally publishes from `main`.
Its `etc/local.toml` takes precedence over `etc/config.toml`.
For an independent child, first check whether the parent enrolls it
at that path in the parent's committed layout.
Resolve this question from the outside in, even if the command starts
in the child.

- A shared child stays at the parent's commit.
- An independent checkout enrolled at its declared relative path uses
  the declared branch or inherits the parent's normal branch.
- A directly opened independent checkout outside committed membership
  chooses its own branch.
  Failure to read a required parent ref is an error and cannot
  establish independence.

Working or staged edits cannot enroll, detach or redirect a published
child.
This applies to `status`, views and `build` from the parent, inside
the child or via `--root`.
`config --show-origin` identifies the winning branch source.
A parent with no committed marker has no published children.

For example, suppose the lab on `main` declares `solver` on `paper`
while `solver/etc/local.toml` specifies `branch = "trial"`.
From either directory, `show solver` reads `paper`.
Editing the lab layout to `sets` leaves `pro/solver` on `paper` until
the lab commits the change.
After that commit, a direct read at the old location uses `trial`.

Pin each selected ref once per read.
The mutually exclusive read-only previews `--head` and `--branch NAME`
substitute the checkout HEAD (possibly detached) or a named local
branch tip for the selected repository's revision.
Read its membership at that commit.
An independent child still uses its declared branch or inherits the
parent's **normal branch name**.
Staged changes, working edits, remote lookups and implicit branch
fallbacks never supply scientific content.

### Local state and failures

A missing independent checkout produces a warning.
Views omit its subtree and keep the declaration.
If the checkout exists but the promised branch or committed marker
is missing, the read fails and the previous views remain in place.

`status` compares the union of local paths, committed paths and
declared checkout slots, including unpublished and hidden projects.
Report the relative path, ID when known and revision when committed.
A local project matches a revision only when **both path and ID agree**.

| Observation | Required result |
| --- | --- |
| Local marker only | Draft |
| Committed marker only | Published ID and revision, missing locally |
| Different IDs at one path | Old published ID and separate draft ID |
| Same ID and path with an edited marker | Show the committed revision and identify local changes |
| Declared checkout missing | Absent by declared path. Do not invent its ID. |
| No repository, no first commit or a new scope whose marker is absent from an existing commit | Ordinary `status` exits 0 and reports drafts. Committed views and `build` exit 1 with a diagnostic about the missing commit or marker. |
| Missing selected branch in a repository with history, unavailable explicit preview or broken present independent child | `status` and committed views exit 1. Identify the repository and ref. Mark affected local entries unverified, never draft by inference. Preserve prior views. |

| Exit | Meaning |
| --- | --- |
| `0` | Success, including an empty selection |
| `1` | Invalid data, unavailable source, unsafe or occupied destination (including an existing `AGENTS.md`) or I/O failure |
| `2` | Usage error or unknown requested ID |

Warnings and errors go to stderr with the relevant path, field or ref
and a remedy.
An empty list has no project lines.
An empty review prints `No matching projects.`
Steward never stages, commits, merges, resets an existing checkout or
pushes.

## One public record, several views

Resolve visibility before formatting any public text.
Apply the following rules to the full committed scope **before**
applying a view filter.

1. A top-level `publish = false` hides that project and all descendants
   reached through it. An explicitly hidden scope yields a valid empty
   publication. Visibility is relative to the chosen scope. Opening a
   child as a new scope starts a new traversal. Use access controls for
   confidential material.
2. A direct `profile` child contributes a separate public profile.
   Omit its archives and descendants, as well as nested profiles.
   A profile opened as the scope itself is an ordinary project.
3. Collect archives only from visible portfolio projects. First compare
   declarations for each target ID, even when the target already exists.
   Identical titles after whitespace folding and identical URL strings
   count once, under the first declaring project in traversal order.
   Reject any disagreement before replacing views. Then let a live
   record win and suppress archives for hidden and profile IDs. Only
   an absent ID can yield an archive row.
4. Keep directed relations only to visible live or archived portfolio
   IDs. Deduplicate within a relation, drop self-references and suppress
   hidden or unresolved targets from all generated relation lines, links
   and navigation. Filtering to one row retains links to other public
   projects. Authored prose passes through with whitespace folding
   and output escaping. Authors must check it before publication.

### Representation and selection

| Record | Public fields |
| --- | --- |
| Live project | `id`, `title`, `status`, `date` (empty if undated), `parent` (ID or null at scope), `path` (URL-encoded relative directory ending in `/`, root `./`), `revision` (full Git object ID), present summary fields, `relations` (type to ID array), `links` (sorted union of target IDs), optional `preservation` and formatted `body` |
| Separate profile | Live fields plus `profile` for initials |
| Archive | ID, status `archived`, declaring parent ID, title, URL, empty date and links, and a summary identifying the archive. No commit or local path. Append archives in ID order. |

`show`, reviews and the dashboard share one summary per record,
including the full revision of each live project.
The [lab example](#one-lab-three-repositories) shows how to locate
the evidence for a result.

- `list` and `review` default to active, waiting and unknown states.
  `--all` includes every visible portfolio row, `--active` only active,
  and `--archive` parked, done and archived.
  `review ID` selects one portfolio entry regardless of state.
  Reject combining an ID and filter.
- `html`, Markdown, and `build` default to all.
  Keep traversal order in text selections.
  Group Markdown by state, showing ID, title, parent, date and next
  step.
  Link to folders and dashboard fragments `#ID`.

The review asks for decisions, subject to `review_limit`.
Project text counts as evidence.
The agent needs the researcher's approval before acting on a proposal.

### Dashboard and publication

`html` prints a standalone page and `build` writes it to `index.html`.
The dashboard stores the rows, profile and review prompt in the
`data` JSON element.
Its review preview follows the visible rows in display order.
Filtering leaves all the original rows in the file.

The following line identifies generated Markdown and must appear
first, exactly as shown.

```text
<!-- Generated by Steward from marked research notes -->
```

Generated HTML begins with `<!doctype html>` on its own line followed
by that exact line.
A longer line sharing a prefix confers no ownership.
Always publish `index.html`.
The existing Markdown files determine which copies to write.

| Existing README | Existing INDEX | Markdown action |
| --- | --- | --- |
| Handwritten | Missing or generated | Keep `README.md` and write `INDEX.md` |
| Handwritten | Handwritten | Fail without replacing anything |
| Missing or generated | Generated | Write identical Markdown to `README.md` and `INDEX.md` |
| Missing or generated | Missing or handwritten | Write only `README.md` and leave any handwritten `INDEX.md` alone |

Validate all sources and all three destination names before writing.
Refuse symbolic links, multiply linked files, nonregular entries and
unmanaged HTML.

Steward renders both views from the same revisions, skips identical
files and replaces each changed file atomically.
After a partial failure, repeat the build to refresh every managed copy.

## Collaboration

### Ownership of a destination

A missing directory may already belong to another project.
Before adding a project, check its parent and grandparent for a
declaration in either the working layout or the normal publication
layout.
An explicit `--root` changes the selection and leaves these
reservations intact.
Check the actual checkout owning each component, including unmarked
containers, and compare names as the filesystem does.

`scan` lists immediate projects, repositories, folders and Markdown files.
`add` previews a new project, local copy, clone or handoff.
Only `--apply` may retrieve or place the source.
Preserve the original, refuse occupied or reserved destinations,
and verify the staged ID and destination again before placement.
Use `sync` for a missing declared checkout.

An existing local source takes precedence over a URL or a new ID.
When copying a checkout, keep its history and reject nested repositories,
linked worktrees and links that leave the copy.
An explicit ID must agree with any marker found after cloning.
The owner decides whether to enroll a new repository.

### Handoffs

`add FILE.md` can start a project from a summary.
With `--to ID` it attaches the file to an existing project and
leaves that project's marker intact.
Both forms keep the entire file under `research/handoff/`.

```md
# flow | Flux through the horizon
2026-12-22 · waiting
Question: Does the flux converge?
Finding: Two estimates disagree.
Next: Halve the spacing.
Evidence: See research/flux.md.
Related: @solver
<!-- end review -->
Detailed notes stay in the copy only.
```

Require the first nonblank header and exact end line shown above for
structured import.
Read optional date and state together, accepting all six states.
Fold continuation lines until the next label, heading or end.
Map the four summary labels to their lower-case fields, `Related` to
`relations.related` and `Profile` to initials.
Reject repeated recognized labels and invalid marked dates or
states.
Never interpret the tail.
`init PATH --from-state` uses the same rules on `research/STATE.md`,
requires a marked source and preserves the note.

### Prompt records

`init --agents` writes the reusable guide alongside the marker after
checking that both names are free.
For an existing project, inspect `guide --agents` and merge the
applicable instructions by hand.
The agent receiving the request maintains `PROMPT.md`.
Steward has no access to the conversation.

For ordinary work, preserve the assignment and append new requests
and corrections once, in order.
Omit private information and label redactions.
Skip logging for read-only work, when the user opts out or when the
file lies outside the permitted edits.
For a controlled comparison, freeze the prompt and record any
interventions in `RESULT.md`.

### Multiple attempts

An attempt is an ordinary child project with its own stable ID.
The parent records the question, shared inputs and comparison.
Give each run worth citing a separate child, including a retry.
A small check that needs no separate record can stay in the project.

For example, prepare two records in a new comparison directory.

```sh
steward init flux --program
cd flux
steward init pro/attempt-01 --id flux-01 --attempt --agents
steward init pro/attempt-02 --id flux-02 --attempt --agents
```

Only `.steward.toml` is required.
`--attempt` selects a flat layout and `--agents` adds the general guide.
The remaining files are a convention.
Steward never creates or executes an assignment, selects a model or
scores a result.

| File | Who prepares it and when |
| --- | --- |
| `AGENTS.md` | The owner reviews the general guide and adapts the working rules for the inputs and permissions of this attempt. |
| `PROMPT.md` | The integrator saves the assignment, allowed inputs, budget, stopping rule and deliverables. For a controlled comparison, freeze one copy in the parent and give each attempt an identical copy. |
| `RESULT.md` | The contributor records the outcome, the starting revision or input identifiers, commands, tests, time and cost when known, interventions, failures, uncertainty and artifact locations. Preserve incomplete attempts too. |

Keep the first submission intact.
Record the evaluator's observations separately in the parent.
When approved, summarize each attempt in its marker and point to the
report.
For example, a completed attempt might have this marker.

```toml
id = "flux-01"
title = "Flux convergence, attempt 01"
status = "done"
question = "Does the measured flux converge?"
finding = "The two finest grids agree within one percent."
evidence = "RESULT.md"

[agent]
platform = "Codex"
model = "model-a"
reasoning_effort = "medium"
prompt = "PROMPT.md"
budget_minutes = 60
```

The optional `[agent]` table records observed model and effort labels.
Use `"unknown"` for unverified settings and record requested values
separately.
These notes neither configure the session nor appear in generated views.

Once authorized, the integrator commits the approved records on the
publication branch of the parent's repository.
From the parent, `steward review --all` includes visible completed
attempts.
Plain `review` omits `done`.
Reviews contain summaries and revisions.
Follow the evidence paths when
[comparing runs](design.md#comparing-models-and-reasoning-levels).

### Operations

- **Worktrees.** `work --list` reads Git's registrations.
  A linked checkout occupies the original's position in the project
  hierarchy after Steward verifies the registration and backlink.
  From the original, `work TASK` creates an ignored checkout on
  `work/ID/TASK` at the publication commit.
  Removal requires the same owner, registration, path and branch,
  no outstanding files or commits, and leaves the branch intact.
  The launcher that created an external checkout manages its removal.
- **Checkpoints.** `lock` requires a clean original root and clean
  declared repositories at their publication revisions.
  The version 1 JSON file `steward.lock` maps relative independent
  checkout paths to full commit IDs under `revisions`.
  The root's own commit records the lock.
  Keep the repositories and research data available separately.
- **Restoration.** `sync` previews missing repositories.
  `--locked` reads membership and pins from the clean root HEAD,
  including a detached tag, then checks each child's pinned revision.
  Verify all known destinations before `--apply` retrieves anything.
  Leave existing work in place and review newly discovered sources
  separately.
- **Refresh.** A scheduler can run `steward --root PATH build`.
  The `macos` commands simulate a job.
  Apart from `preview`, they require `STEWARD_SIMULATION` pointing
  to a private directory outside the workspace.
  A simulated tick can update the test workspace.
  It never registers a login job or edits a hook.

## One lab, three repositories

Suppose our two attempts share the lab's Git history, while the
solver and profile each have their own repository.

```text
lab/
    .steward.toml
    pro/
        flow/
            .steward.toml
            a/.steward.toml
            b/.steward.toml
        solver/.steward.toml
        profile/.steward.toml
```

The lab tracks the following marker on `main` and ignores the
`pro/solver/` and `pro/profile/` directories.

```toml
id = "lab"
title = "Accretion studies"
status = "active"
children_path = "pro"

[children.solver]
branch = "paper"

[children.profile]
```

The marker in `pro/flow/` records the result and identifies the
solver it uses.

```toml
id = "flow"
title = "Flux through the horizon"
updated = 2026-12-22
status = "waiting"
question = "Does the measured flux converge?"
finding = "The two estimates disagree at the coarsest resolution."
next = "Repeat both runs at half the spacing."
evidence = "See research/flux.md and its table of run IDs."

[relations]
uses = ["solver"]
```

Give the attempts the IDs `a` and `b`.
The solver publishes as `solver` on `paper` and the profile as
`ck` on `main`.
From the lab, `list --all` shows `lab`, `flow`, `a`, `b` and `solver`.
The profile appears separately.
In the output of `show flow`, `<R>` stands for the full lab commit ID.

```text
# flow | Flux through the horizon
2026-12-22 · waiting
Parent: @lab
Path: pro/flow/
Revision: <R>
Question: Does the measured flux converge?
Finding: The two estimates disagree at the coarsest resolution.
Next: Repeat both runs at half the spacing.
Evidence: See research/flux.md and its table of run IDs.
Uses: @solver
```

A new commit on `paper` can change the solver's summary while the
revision of `flow` stays the same.
For the exact pair used in a calculation, keep a
[checkpoint](use.md#sharing-a-solver-between-projects).
