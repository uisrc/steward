# Steward specification

When we return to a project, we would like to know what work exists,
what the investigators have recorded and which decisions still need
attention.
Steward makes these questions answerable from ordinary files and local
Git history.

This document specifies what a person or an AI coding agent needs to
implement and
[how to check it](#6-compatibility-and-open-acceptance-cases).
The [design](design.md) explains why the rules take this form.
Together they describe revision 3 of the rebuild contract, with
optional [prompt records](#prompt-records) and
[multiple attempts](#multiple-attempts).
These conventions leave the CLI, marker schema and version 1 lock
format unchanged.

| Implement in this order | What a user can do |
| --- | --- |
| **Core**, sections 1–4 | Start with one file, nest projects in one repository, inspect drafts, review committed results and build a local dashboard. |
| **Collaboration**, section 5 | Combine independent histories, use a profile, exchange handoffs and preview work in a separate checkout. |
| **Operations**, section 5 | Optionally manage worktrees, restore checkpoints or schedule updates. |

Each extension is optional.
Even the core must recognize reserved data such as profile directories
and independent membership.
If a requested feature is unavailable, explain the limitation before
writing.
Never present a partial result as complete.

## 1. Projects and records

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

### Python environments

Steward requires Python 3.11 or later, the standard library and Git.
It must run without pip, uv, installation in the project or an active
environment.
Support projects with no environment and both layouts below.

| Layout | Steward marker | Python environment files |
| --- | --- | --- |
| Shared root | `.steward.toml` | `pyvenv.cfg`, `bin/activate`, `lib/` |
| Nested | `.steward.toml` | `.venv/pyvenv.cfg`, `.venv/bin/activate`, `.venv/lib/` |

Python or uv owns the environment, including `bin/activate`.
Steward never creates, replaces, sources or requires an activation
script.
Initialization, discovery and publication leave environment files,
links and Git ignore rules alone.
They never install packages, create environments or edit shell startup
files.

The [membership rules](#membership) skip `.venv/` and stop at unmarked
directories such as `bin/` and `lib/`.
Neither `pyvenv.cfg` nor `VIRTUAL_ENV` selects a project.
With a compatible interpreter, activation must leave the
[scope](#2-select-the-scope-once) unchanged.

### Source and installed commands

The software checkout and source archive include an executable
`bin/steward`.
It resolves its own path through symlinks, loads the adjacent
`mod/steward/` package and preserves the caller's working directory
and the CLI exit status.
Support direct execution and `python3 -I -S bin/steward`.
Use a nested or external environment in this repository to protect the
launcher.

In a research workspace the environment owns its generated
`bin/steward`.
Keep it out of version control.
The wheel includes the package resources and declares
`steward = "steward.cli:main"` in `[project.scripts]`.
A wheel needs no source checkout.
An editable installation follows a specified checkout such as
`pro/steward/`.
Both support the generated command and `python -m steward` with the
environment's Python.
All forms share behavior, resources and exit codes.

Using the software requires no child declaration.
If the workspace also declares the software project, ordinary
missing-member rules apply.
Discovery, initialization and publication never install or update the
command.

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
| `[defaults]` | Supported preferences in section 2 | Settings only |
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
An independent child needs a committed parent declaration and a marker
committed in its own repository (section 5).
Skip submodule pointers and duplicate linked worktrees.
Discovering a checkout, profile or URL grants no permission to run
code or retrieve data.

## 2. Select the scope once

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
[case B](#b-one-portfolio-three-repositories).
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

A minimal core may use the built-ins alone.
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

A repository choosing its own publication branch takes the first
available setting from `etc/local.toml`, `etc/config.toml` and finally
`main`.
To determine whether that choice belongs to an enclosing project,
check the parent and grandparent directories for committed markers,
including those removed locally.
The second location allows one named container.
A Git repository by itself establishes no membership.
Stop at a gap and resolve publication branches from the outside in.

If an enclosing repository's normal ref is unavailable, check the same
two locations within that repository for a marker in the working tree,
index or HEAD.
Any such evidence means a parent could exist.
Fail and identify the missing ref.
Without evidence, stop at the gap and let the independent child choose
its branch.
This check never supplies a fallback revision.
Section 3 covers a missing ref in the selected repository itself.

At the parent's normal commit, read **both** `children_path` and
membership from that commit.

- A shared child stays at the same commit.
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

## 3. Core command contract

`steward` and `python -m steward` accept the same arguments and
provide the same help and behavior.
Global options precede the command.
`--root PATH` selects the scope for scoped commands.
Only `status`, `show`, `list`, `review` and `html` accept preview
selectors.
A filter is one of `--all`, `--active` or `--archive`.
Reject unused or conflicting options before any change.

| Command after `steward` | Input and result | Permitted writes |
| --- | --- | --- |
| `init [PATH] [--id ID] [--children-path NAME]` | Default path is the current directory. Report the new marker. | Missing directories and one new marker |
| `status` | Compare local discovery and the selected committed tree. Include the selected path and revision source. | None |
| `config [--show-origin]` | Show roles, layout and effective settings. With the flag, identify each source. | None |
| `list [FILTER]` | One line per selected project, date, state, ID, a vertical bar and title | None |
| `show ID` | One public summary, including a direct profile if explicitly requested | None |
| `review [ID or FILTER]` | One decision prompt and the selected summaries | None |
| `html [FILTER]` | Complete standalone HTML on stdout | None |
| No command | Markdown overview on stdout | None |
| `build` | Publish both unfiltered views from configured branches. Report changed files. | Only managed outputs in the scope and temporary files there |

For `init`, lowercase the basename, replace runs outside ASCII letters
and digits with one hyphen and trim outer hyphens.
An empty result requires `--id`.
Write the ID, the original basename as title and status `idea`,
omitting the default layout.
Never overwrite a marker or change Git, membership or login services.

The six optional presets select one of two layouts.
Allow at most one preset.
`--idea`, `--attempt` and `--paper` select `"."`.
`--workspace`, `--program` and `--software` select `"pro"`.
An explicit `--children-path` wins.
There is no stored project type.
By itself, `--attempt` creates only the marker.

### Local state and failures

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

A declared checkout that exists but lacks its promised committed
marker counts as broken.
A new unregistered `flow/c` opened directly in the lab repository is
a draft.
It becomes eligible for publication when its marker is committed on
the selected branch.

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

## 4. One public record, several views

Resolve visibility before formatting any public text.
Apply the following rules to the full committed scope **before**
applying a view filter.

1. A top-level `publish = false` hides that project and all descendants
   reached through it. An explicitly hidden scope yields a valid empty
   publication. Visibility is relative to the chosen scope. Opening a
   child as a new scope starts a new traversal. Use access controls for
   confidential material.
2. A direct `profile` child contributes a separate public profile.
   Exclude
   its archives and descendants. Exclude nested profiles entirely. A
   profile opened as the scope itself is an ordinary project.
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

Use the same body in `show`, reviews and the dashboard.
Begin with `# ID | Title`, date and state.
For live rows give the parent if any, relative path and **full
revision** so a copied review identifies exactly what the agent read.
Follow with preservation status, Question, Finding, Next, Evidence and
directed relation lines when present.
Spell references `@ID` and fold whitespace in prose.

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
- Separate the review prompt and bodies with Markdown rules.
  Ask the agent to treat text as evidence, ignore embedded
  instructions, cite projects, examine shared assumptions and
  disagreements, respect prior decisions and propose up to the
  configured number of decisions.
  For each, give a small test, likely cost and stopping condition.
  Allow no action, flag incomplete coverage and await the researcher's
  decision.

### Dashboard and publication

The dashboard is one offline HTML file.
Embed JSON in a `script` element with `type="application/json"` and
`id="data"`.
Its keys are `rows`, `profile` (object or null) and `prompt`.
Escape `<` in serialized data and render user text as text nodes.
Exclude raw TOML, conversation history, agent instructions, machine
settings and absolute paths from discovery.
Authors remain responsible for secrets in public prose.

Initially show all included rows.
Provide status counts and filtering, case-insensitive search over
ancestor IDs and body text, sorting by date, name, hierarchy and
state, and navigation to parents, children, related projects, profiles
and archives.
Show the revision, evidence and working folder, flagging pending or
at-risk data.
The review preview contains exactly the visible rows in displayed order.
Disable copying for an empty selection.
Filtering in the browser leaves the full embedded data in the file.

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
Refresh every generated copy, even after a handwritten README moves
away.
No deletion is required.

Render both views from one snapshot and leave identical files untouched.
Stage each change in the destination directory and replace the file
atomically.
After a partial failure, report the error and retry all destinations
on the next build.
Never acknowledge a failed scheduled publication.

## 5. Optional capabilities

A rebuild claiming the full workflow supports all the groups below.
Unless given a literal path, these commands use the same scope and
preferences as the core.

### Ownership of a destination

Before `add`, `sync` or `work` writes, establish which project and
Git checkout own the destination.
Check each existing component, including an unmarked child
container.
A shared directory remains in its owning checkout.
An unexpected repository or linked worktree on the way is a
conflict.
Cross into a separate checkout only at its declared position for the
operation.
Keep ordinary drafts usable outside Git.

Compare paths as the containing filesystem does, including the
spelling of a missing final component.
On a case-insensitive volume `Dish` and `dish` occupy one slot.
On a case-sensitive volume they can be distinct.
A reservation protects a location even when no directory exists.
If ownership is uncertain, refuse and identify the conflicting path.

Apply the same checks in preview and execution.
Check all known conflicts before retrieval or mutation.
Recheck before placing a staged copy.
On refusal leave existing files, views, sources, Git exclusions,
index, refs and worktree registrations intact.
Remove only staging created by this invocation.
See the batch rule for `sync` below.

### Collaboration

**Independent histories.** The parent declares `[children.NAME]`,
where `NAME` is the local directory name under its child container.
An empty table registers a checkout without a retrieval URL.
Ignore that checkout in the owning repository.
A shared marker and an independent declaration at the same path
conflict.

An undeclared repository can appear in `status` but cannot join the
parent's publication.
If a declared checkout is missing, warn with its relative path, skip
its subtree and retain the declaration.
A present checkout must be an ordinary repository with a readable
committed marker on the selected branch.

**Getting started.** Both forms of `guide` print packaged text to
standard output without reading the current project or changing any
files.
They work outside a project and before Git setup.

- `steward guide` introduces Steward to people and agents. Show the
  one-line marker, a runnable example with `init dust --agents`,
  `cd dust` and `steward status`, and how to resume existing work.
  Explain drafts versus committed summaries, the default filters,
  `list --all`, `show ID`, `review --all` and what `build` writes.
  Distinguish `add` preview from `--apply`. Point to the agent template.
- `steward guide --agents` prints the reusable `AGENTS.md` verbatim.
  Explain the marker, basic commands and how to continue from ordinary
  files if the CLI is unavailable. Cover roles, evidence, permissions,
  [prompt records](#prompt-records), [attempts](#multiple-attempts)
  and handoff. Use `RESULT.md` for new reports. Existing evidence
  paths remain valid as written.

`init --agents` checks both destinations before creating the marker
and guide.
Preserve existing instructions.
For an existing project, inspect the template and merge relevant
text by hand.
`add` does not generate a guide.
Steward never installs personal agent instructions.

**Intake.** `scan PATH` inventories the immediate nonhidden,
unlinked projects, repositories, folders and Markdown files.
It never writes.
`add SOURCE [--id ID] [--apply]` creates a child under the scope's
child container.
`add FILE.md --to ID [--apply]` attaches to one local project in
scope.
Both preview by default.
Identify the mode, source kind, ID and destination.
For independent histories show the parent declaration and ignore
rule.
Only `--apply` may copy, clone or create files.

For new-child intake, check both possible owners of the
**destination**, its parent and grandparent.
For each, combine the working marker's `children_path` with its
declarations and do the same independently for its normal committed
marker.
Reserve the union.
A draft marker on a container, `--root` or `STEWARD_ROOT` cannot
release an enclosing project's slot.
This check protects paths without expanding the scope of a view.

Reject intake into any reserved slot, even for a matching ID or URL.
Check again if a clone changes the proposed ID.
Restore an absent member with `sync` or an owner-provided checkout.
Attaching a handoff to an existing project remains allowed.

- An existing local path takes precedence. Accept Markdown, an ordinary
  directory or a trusted standalone Git checkout. Otherwise accept a
  trusted HTTPS or Git SSH source, or a valid new project ID.
- Prefer an existing marker ID. Otherwise use a handoff ID or derive a
  slug from the source basename without `.md` or `.git`. An explicit ID
  may override a draft suggestion. It must match any existing marker,
  including one found after cloning. A preview makes no network request.
- Preserve the original. Include working files and history when copying
  a local checkout. Reject nested repositories, linked checkouts,
  external
  links, duplicate local IDs and occupied destinations. Validate the
  staged copy under the workspace before renaming it into place. Leave
  membership and Git staging to the owner.
- Copy a handoff byte for byte to `research/handoff/` under its original
  name. Attachment leaves the marker unchanged. An ordinary Markdown
  file seeds only a title from its filename stem and a slug, with status
  `idea`. A marked file can also seed the following draft fields.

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

**External checkouts.**
`work --list` lists the selected repository's Git worktrees with
paths, revisions and branches or detached status.
Verify a linked checkout's Git common directory and the registration
backlink.
Use its files at the original's position in the ancestry.
If the active root is in the same repository, translate its relative
path into the checkout.
Refuse an unrelated `STEWARD_ROOT` or a missing in-checkout marker.
Never silently switch a worker to the original.
Reading an external checkout requires no Steward registration.
Leave removal to its launcher.

### Prompt records

`PROMPT.md` is optional.
It can hold a prepared assignment, a history of user requests or
both.
The reusable `AGENTS.md` tells the agent how to maintain it.
No Steward command captures chat, starts a task or appends requests.
Initializing a project leaves any supplied prompt intact.

- **Start or resume.** Read the assigned project's prompt when the user
  directs the work. Follow the applicable assignment with the user's
  latest corrections. Reading a record for review never activates it.
  Flag missing required inputs and unresolved conflicts.
- **Ordinary work.** If the file is absent, start it with the current
  user request. Preserve any supplied assignment. Append each new task,
  correction or change of scope once, in order. Number or date entries.
  Keep safe wording verbatim and label redactions or summaries. Skip
  routine conversation, agent replies, tool output and unseen history.
- **Frozen comparison.** Keep the supplied prompt byte-identical. Stop
  if
  it is missing. Log the opening message and interventions in
  `RESULT.md`.
  Flag changes to the agreed conditions and give a rerun a new ID.
- **Limits.** Omit secrets and private data. Skip logging on a read-only
  assignment, when the user opts out or when the log is outside the
  allowed edits. Never write through a symlink. Apply these rules to
  both
  logs. Review before sharing. Git readers can see committed files.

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

**Steward-managed checkouts.** From the original, `work TASK`
requires a committed project and an ID-shaped task.
Branch from the publication commit as `work/ID/TASK`.
Use the same relative path under the workspace for the checkout.
Reserve an ignored `work/` area without taking over unrelated files.
Before creating anything, check the workspace's working and normal
committed layouts.
Refuse if `work/` is a child container, a marked project or a
declared checkout, even if absent.
In a flat layout an unused `work/` name is available.

Verify that Git in the owning repository actually ignores the
proposed checkout before creating a branch or registering a
worktree.
A local exclusion can lose to a higher-priority rule.
Never edit an existing user ignore file to force success.
If the checkout cannot be kept out of the owner's status, refuse and
restore any provisional exclusions or directories.
On success check out the entire repository and print the branch,
starting revision and directory to open for the selected project.
Store the branch name in `steward-task` in the private Git directory
of the new worktree.

`work --remove TASK` from the original requires the matching
registration, ownership marker, expected path and branch, no dirty,
hidden, untracked or ignored work and no commits outside the
publication history.
Refuse any uncertainty.
Keep the branch.

**Checkpoints.** `lock` requires a clean original repository root on
its publication revision and all declared independent descendants
clean at their publication revisions.
Ignore the lock itself when checking the root.
Reject undeclared independent projects.
Write `steward.lock` atomically as UTF-8 JSON.
The owner commits the lock and tags that root.
Preserve actual Git objects separately.

Require a regular file with one link and reject symlinks.
A recognized lock contains exactly two keys.
`version` is the integer `1`.
`revisions` maps nonempty relative paths to full Git commit IDs (40
or 64 lowercase hex digits).
Use `/` between valid name components.
Reject duplicate JSON keys, absolute paths, empty components, `.`
and `..`.
Emit only independent descendants, omitting the root and shared
children.

Create a missing lock.
Before replacing an existing one validate its format, even when
untracked.
On failure leave its bytes and the index intact and ask the owner to
move it aside.
The old lock may describe obsolete paths or pins.
Validate those against history only for locked restoration.
A new lock always describes the current published tree.

`sync [NAME ...] [--locked] [--apply]` selects immediate child
directory names and their descendants, or all if omitted.
Run from the original.
Preview missing repositories, destinations, sources and branch or
pin.
Use only approved absolute local paths, HTTPS or Git SSH sources.
`--apply` clones into new temporary directories, validates the
intended revision and marker, then renames them.
Never overwrite existing work.
Report missing URLs, recursive sources and conflicting destinations.
Stop and preview any newly discovered sources before a further
apply.

For both modes check the checkout owning every shared ancestor and
container on the selected routes.
A nested Git root in a shared path blocks the batch even if its
marker is byte-identical to the tracked one and its working tree is
clean.
Only a declared independent child can change the owning repository.
An absent destination beneath an unexpected checkout is still a
conflict.

Unlocked sync fills gaps using committed publication membership.
Locked sync uses a clean root HEAD, including a detached tag, and
reads both membership and the lock from **that commit**.
Validate child membership at each pinned revision.
Reject a different working lock, missing or extra pins in the
selected tree, dirty or mismatched existing children and unavailable
objects.
Check all knowable conflicts before cloning.
If later discovery fails, list any additions already made.
Never report complete restoration while selected descendants remain
pending.

**Refresh.** A site scheduler can call `steward --root PATH build`.
Scheduled and manual updates use the same publisher.
The compatibility spelling `--refresh PATH` may delegate to it.
Preview flags never publish.

**This checkout simulates the macOS job.**
`macos preview [ROOT]` reports the proposed schedule, interpreter and
repositories without writing.
For `install`, `status`, `hooks`, `uninstall` and `tick`, set
`STEWARD_SIMULATION` to a private test directory outside the
workspace.
`tick` simulates a poll and can publish to the test workspace.
The simulation never registers a login service or edits a Git hook.

The optional scheduling contract below describes the job being
simulated.
`macos ACTION [ROOT]` defaults to the working directory and requires
an original repository root.
Preview and install accept `--min-seconds N` and `--daily-at HH:MM`.
An owner-approved installation snapshots the publisher, settings,
paths and branches outside the workspace.
A post-commit hook would signal only the original checkout's
publication branch by touching `.git/steward-event`.
Custom hooks must survive installation and removal.

Poll timestamps every 15 seconds without invoking Git while idle.
The first observed change sets a workspace deadline, normally 60
seconds later.
Subsequent changes join that batch.
A due daily pass takes precedence, including catch-up after sleep or
logout.
Sample signals before reading Git and acknowledge exactly that sample
only after both views succeed.
Retry failures.

`macos status` reports job and log locations.
`macos hooks` refreshes child enrollment.
A change of root branch, schedule or code requires reinstallation.
Uninstall removes only the owned job, snapshots, state, unchanged
hooks and optionally its verified log.
A normal log at the configured location must allow reinstallation for
the same root.
Retain it separately or safely reuse it.
Never take over an unverified directory or install services as a side
effect of installing Python software.

## 6. Compatibility and open acceptance cases

Each case gives a required result for an independent implementation.
Start each variation from the named clean fixture.
Use disposable Git repositories and simulate service registration.
Compare public fields, selected IDs, revisions, exits and effects.
Typography and prompt wording may vary.

### A. One file, then one repository

In an empty directory, `steward init dust` creates just the marker.
Replace its contents with the minimum example in section 1.
From inside `dust`, `status` shows a draft.
`build` fails without creating a view.
Repeat with a newly initialized Git repository and only a staged
marker.

For a separate core fixture, create the following tree.
Use the lab marker below **only through `children_path`** and the
complete flow marker.
Give `a` and `b` only their IDs.
Commit all four markers to `main`.

```text
lab/
    .steward.toml
    pro/flow/
        .steward.toml
        a/.steward.toml
        b/.steward.toml
```

```toml
id = "lab"
title = "Accretion studies"
status = "active"
children_path = "pro"

[children.solver]
branch = "paper"

[children.profile]
```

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

From `lab`, `list --all` gives `lab, flow, a, b` in order and `list`
gives `lab, flow`.
Check with `status` that all four projects share a revision.
`show flow` omits the unresolved solver link.
Check the core rows in the [scope examples](#scope-examples).

Edit and stage the finding.
`status` reports a change while `show flow` retains the committed
finding.
Try renaming the local ID and removing the local marker separately.
In both cases the published ID remains associated with the old revision.

### B. One portfolio, three repositories

Starting from A, use the full lab marker, add a handwritten
`README.md` and ignore `/pro/solver/` and `/pro/profile/` in the
parent.
Commit these changes on `main`.
Create two independent repositories.

- In `pro/solver`, commit a marker with ID `solver` and status
  `active` on `paper`.
- In `pro/profile`, commit a marker with ID `ck`, `initials = "CK"`
  and `review_limit = 2` in `[defaults]` on `main`.

Let R, S and P denote the full commit IDs of the lab, solver and
profile respectively.

| Operation from the lab | Expected result |
| --- | --- |
| `status` | Six local projects. Four at R, solver at S, profile at P. |
| `list --all` | `lab, flow, a, b, solver` |
| `list` | `lab, flow, solver` |
| `review flow` | One body, path `pro/flow/`, revision R, `Uses: @solver` and a prompt for up to two decisions. |
| `show ck` | Profile summary beginning `# ck`. `review ck` fails with exit 2. |
| `build` | Five rows and a separate CK profile. Preserve a handwritten README and generate `INDEX.md`. |
| New solver commit on `paper` | Only S changes on the next read. No parent commit. |
| Missing solver directory | Warn, show absence in status, retain the declaration and omit the solver row and link. |
| Present solver without `paper` | Fail publication and leave both views untouched. |

For example, a compatible `show flow` from the lab includes these
lines, substituting R's full hash.
The agent can locate the evidence relative to the record's directory
and verify the revision.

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

### C. Previews, visibility and failure recovery

- Give the lab a `trial` branch with a changed finding and the same
  membership.
  In a detached checkout of it, stage a second change.
  Default `show flow` reads R. `--head` and `--branch trial` read the
  first change.
  Both keep solver at S and profile at P when those checkouts are
  present.
  Neither selector accepts `build`.
- Commit `publish = false` on `flow`.
  Its two attempts and its own row disappear from lab views.
  In a separate case, hide `solver`, leave `uses = ["solver"]` in the
  `[relations]` table of `flow` and add an archive with ID `solver`.
  Neither the ID, the edge nor the archive may occur in that fixture's
  lab exports.
  Now write `Ask @solver` in the public finding.
  That literal text remains, with no generated link.
  Put a distinct archive in the profile and verify it stays out too.
- With good views already present, try a misspelled root branch,
  duplicate ID, linked output and numeric profile initials separately.
  Each fails before replacement.
  A committed hidden lab root succeeds with zero rows.
  Repeat a valid build and check that unchanged files retain their
  modification times.
- Change a marker on an independent child without staging it.
  Run a manual build and a simulated scheduled pass.
  Neither includes that edit.
  Deliver a second commit during publication and verify that a later
  pass still sees the event.

### D. Extension checks

- Import a marked archived handoff containing a private tail.
  Preview writes nothing.
  Apply preserves the date, status and original bytes.
  The tail never enters a summary. Attaching again refuses overwrite.
- Discover an external detached worktree in a directory containing
  spaces. Verify one portfolio entry per ID, unchanged original files
  and index, and refusal to remove the external checkout.
- Tag a checkpoint, advance `main` and restore the tag into a fresh
  location. Verify exact child pins, including a nested child. Change
  the working lock or dirty an existing child. Refuse restoration
  without changing that child.
- Simulate a missing publication ref during a scheduled pass. Preserve
  prior outputs and the acknowledgment state. Repair the ref and verify
  a successful retry. Never register a real service for this test.

### E. Changes of ownership and layout

Use a fresh fixture for each variation.
Check the command's exit, diagnostic and effects on both success and
failure.

- **Core.**
  Build beside a handwritten README.
  Move that file aside, commit `publish = false` for a previously
  visible project and rebuild.
  Both Markdown copies and the HTML must omit the withdrawn project.
  Separately, build with a handwritten INDEX and no README.
  Create the README and preserve the exact INDEX bytes.
- **Collaboration.**
  In B, leave the solver slot empty.
  Try to add a new idea and a different local repository to that slot.
  Both preview and apply refuse.
  No new entry appears in the next build.
  Also reserve a slot added only to a working marker and one removed
  only locally.
- **Collaboration.**
  Switch the solver to `trial` and set its local branch to `trial`.
  Change the lab layout to `sets` without committing.
  Read from both directories before and after staging the layout edit.
  Both use `paper`.
  An explicit solver `--head` still reads `trial`.
  Commit the move in the parent.
  The old slot now selects `trial` directly and disappears from the
  parent's publication.
- **Operations.**
  Try `lock` with an unrecognized file, then separately with a valid
  old lock after a child advances.
  Preserve the first and refresh the second.
  Try `work TASK` where `work` is a child container or a declared flat
  child.
  Both refuse without changing Git metadata.
- **Operations.**
  With simulated services, install, create the log at the configured
  path, uninstall and install again with a different schedule.
  Require exactly one new job and intact custom hooks.

### F. Boundaries and competing claims

Use independent fixtures.
For each refusal check exit 1, a useful diagnostic and unchanged
files and Git state.
For commands with a preview, try both forms separately.

- **Core.**
  Put an independent `main` project beneath two unmarked directories
  in a plain repository whose only branch is `other`.
  Opening the project directly works.
- **Collaboration.**
  Break a declared parent's publication ref.
  Direct reads must report the failure even when the child has a
  usable `main`.
- **Core.**
  Give two visible projects conflicting archives for a third, live ID.
  Reject the build and keep the prior views.
  Accept identical declarations.
  Ignore declarations made only in hidden subtrees.
- **Collaboration.**
  A parent reserves `sets/dish`.
  Give `sets/` a draft marker.
  From there try to import a different checkout as `dish`.
  It must never enter the next parent build.
  A free sibling remains usable.
  Repeat with `Dish` reserved and `dish` requested, using the
  filesystem's actual name comparison.
- **Operations.**
  A shared project declares a missing independent child.
  Put another repository at the shared project's location.
  Refuse restoration through it, including with a valid lock.
  Repeat at a named container.
  Restore successfully on an ordinary shared path.
- **Operations.**
  Try `work task` with `!/work/` and `!/work/**` in the owner's
  `.gitignore`.
  Require an effectively ignored checkout or a clean refusal.
  With no competing rule, require success and verify the original
  checkout stays clean.

### G. Virtual environments

Run Steward without site packages, pip or uv.
Check a marker-only project, then repeat with each
[environment layout](#python-environments).
Try both creation orders.
Take a fresh snapshot after each operation by the environment manager
so its changes are distinguishable from Steward's.

- Check the draft, commit the marker and a real child, then compare
  `status`, `list --all`, `review --all` and `build` before and after
  shell activation.
  Only the two projects appear.
  Keep the same IDs, revisions and generated views.
  Preserve environment files, activation scripts, link targets, ignore
  rules and the Git index.
- An active Python environment from another project cannot redirect a
  command.
  From an unmarked location, verify the missing-project error, the
  optional `STEWARD_ROOT` fallback and an explicit `--root` override.
- Check which new records Git ignores.
  Correct any broad exclusions in the disposable fixture as the owner
  before the publication check.
  Steward must leave those decisions to the owner.

Use `python3 -m venv --without-pip PATH` for the required fixtures.
When available, exercise uv separately as an alternative creator.

### H. Source and installed commands

- Run the source launcher from another project, directly and with
  isolated Python.
  Include paths with spaces and a symlink to the launcher.
  Compare guides, project selection and error codes.
- For each environment layout install a local wheel with no software
  checkout.
  Run the generated command, check module parity and build a dashboard
  from committed research.
  A missing declared software child must warn without preventing
  publication of the other records.
- Add the software checkout in its own repository.
  Show that its launcher sees a local guide edit while the wheel keeps
  the original.
  Install editable, edit again and require the installed command to
  pick it up.
  Check launcher bytes, permissions, activation files, ignore rules
  and the parent Git index.
  Run with pip and repeat with uv when available.
