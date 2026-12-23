# Designing Steward

## The research problem

Suppose we are writing a paper on accretion onto a black hole.
One of our collaborators has independently calculated the mass flux
through the horizon from the same set of simulations.
When we plot the two sets of measurements together, we find that they
agree quite well except on the coarsest grid.

We could, of course, repeat the simulations at higher resolution.
Before spending the computing time, however, we would like to know
whether the two routines integrate the flux over the same surface.
In the meantime, it would be useful to see how the difference between
the two estimates varies with grid spacing.
We could ask two AI agents to look into these questions independently.

A few months later, when we use the same method in a second paper, we
may remember quite well how we calculated the flux.
Are we going to remember which runs we compared, or why we decided to
leave the coarsest grid out of the fit?
More importantly, does the same argument apply to the new calculation?

What we would like to keep with the calculation is a short account of
the question, what we learnt and where to find the evidence.
In Steward this account goes in `.steward.toml`.
A colleague can follow the references to the run IDs, scripts and
figures, all in the formats we normally use.
Git lets us go back to the account we had when we wrote the first
paper.

The [specification](spec.md) defines the behavior of Steward.
Here we discuss the choices behind it and how to build it, starting
with a single project.

## Keep three choices independent

In the
[example in the specification](spec.md#a-one-file-then-one-repository),
we call the workspace `lab`, the investigation `flow` and the two
attempts `a` and `b`.
Where should we put the solver if we use it in both papers?

| Choice | Question | In the lab example |
| --- | --- | --- |
| Directory tree | Where does this work belong? | Attempts `a` and `b` belong to `flow`. |
| Directed relations | What does it depend on scientifically? | `flow` uses `solver`. Another investigation may use it too. |
| Git boundary | Which changes belong in one history? | `lab`, `flow`, `a` and `b` share a history. The solver can have its own. |

We can keep a single copy of the solver and refer to it by ID from
either paper.
Its authors can then release new versions on their own schedule.
Steward walks the directory tree once and resolves these references
afterwards, so even two projects that refer to one another appear only
once.
Each parent chooses its own layout.
The lab can keep its projects under `pro/` while `a/` and `b/` sit
directly under `flow/`.

We keep the membership and documentation of the lab under version
control.
The views and Python environments can be recreated locally.
For a small investigation, a directory with a marker is already a
complete project.

### Keep Python activation independent

We may need a particular version of Python to repeat the calculation
and no Python at all to write the paper.
We would still like to review both projects with the same command.

The shell uses `PATH` to find Steward.
Steward uses project markers to decide what to review.
We can select a project with `steward --root PATH status` or set
`STEWARD_ROOT` to bound a workspace and provide a fallback when
working outside a project.
Neither depends on `VIRTUAL_ENV`.
Python or uv owns `bin/activate`.

Of the [two layouts](spec.md#python-environments), a nested `.venv/`
is easier to replace.
We can also create an environment in an empty directory and run
`steward init .` there.
Clearing that environment would then remove the research as well.

There is a subtlety with a shared root.
Python 3.13 and later and some versions of uv can write a `.gitignore`
containing `*`, replacing existing rules and hiding new project files
from Git.
Before the first commit, check with
`git check-ignore -v -- .steward.toml AGENTS.md`.
On Python 3.13 or later,
`python3 -m venv --without-scm-ignore-files PATH` leaves the rules in
place so the owner can exclude just the environment files.

### Choose the command

Suppose we develop Steward itself in `pro/steward/`.
We may have two commands called `bin/steward`.
Giving the path tells us which copy we are running.

| From the workspace root | Owner | Code used |
| --- | --- | --- |
| `./pro/steward/bin/steward` | Software repository | Live checkout |
| `./bin/steward` | Shared-root environment | Installed wheel or editable source |
| `./.venv/bin/steward` | Nested environment | Installed wheel or editable source |

For example, `./pro/steward/bin/steward status` runs the code we are
editing and inspects the workspace where we typed the command.
Adding `--root pro/steward` before `status` selects the software
project itself.

For a nested environment, start with `python3 -m venv .venv` or
`uv venv .venv`.
Here `WHEEL` is the path to a reviewed wheel.
For a shared root, substitute `./bin/python` for `.venv/bin/python`.

| Installation | pip | uv |
| --- | --- | --- |
| Fixed copy | `.venv/bin/python -m pip install "$WHEEL"` | `uv pip install --python .venv/bin/python "$WHEEL"` |
| Follow local edits | `.venv/bin/python -m pip install -e ./pro/steward` | `uv pip install --python .venv/bin/python -e ./pro/steward` |

Only the editable installation needs continued access to the checkout.
Run either installed script directly, since Python's `-S` disables the
site packages it needs.
Declaring `[children.steward]` is a separate choice to include Steward
in the research record.

The software repository already tracks `bin/steward`.
An installer writing there would overwrite the source launcher.
Keep the environment inside a subdirectory or outside that repository.
The root of the parent workspace is one such location.

## Build the core first

A request to review `flow` involves four operations.
We can test each one before implementing the next.

| Operation | Result | First check |
| --- | --- | --- |
| Discover | Selected scope, ancestry and local markers | Find a one-file idea from a subdirectory. Stop at an unmarked gap. |
| Read | Marker records and their committed revisions | Stage a different finding. Read the original finding from Git. |
| Select | Visible records, typed links and a separate profile if present | Hide a parent. Its children and incoming public links disappear. |
| Present | Text, Markdown, offline HTML or a review prompt | The same selection yields the same IDs and source revisions wherever shown. |

Each record needs a path, marker, parent ID, repository, normal branch
and, for a committed project, a revision.
Indexing by path lets us compare working and published records.
Indexing by ID lets us resolve scientific relationships.
Both indices fit in memory for the duration of a command, which saves
us from keeping a database in sync with Git.

### Resolve paths before doing work

An agent working in `lab/pro/flow/a` may want to review only `a` while
using the lab profile.
We look *up* the tree for preferences and *down* from `a` for the
projects to review.
Finding the lab profile therefore has no bearing on whether `b` appears.

The working directory, selected project, workspace and Git root may
all be different.
For a scoped command we
[select the project once](spec.md#2-select-the-scope-once) and pass it
to the rest of the operation without changing directories.
A conflict with the active workspace must stop the command before it
writes.
Other commands need no scope at all.
For example, `init` must work in an empty directory and `guide` needs
only a package resource.

Only the parent or grandparent directory can contain the enclosing
marker.
For preferences and draft placement we read the working markers,
mapping a registered worktree to its original position.
For publication we resolve membership from the outside in using Git,
including markers removed locally.
A declared independent child belongs at the path given by the
committed parent layout.
The parent tracks the declaration and ignores the checkout.

Consider moving the lab's projects from `pro/` to `sets/` while a
collaborator tests a different solver branch.
If we consulted the working layout, editing a line in the lab marker
could change which result the collaborator sees from `pro/solver/`.
The committed layout keeps that choice stable until the lab records
the move.
Afterwards, `config --show-origin` explains why we may see a different
branch.

What if the enclosing repository lacks its usual branch?
It could be an unrelated repository.
Evidence of a parent marker in the working tree, index or HEAD at
either possible location means that the missing branch could affect
membership.
We report the error in that case.
Otherwise the gap ends the search and a standalone project can choose
its own branch.
The evidence helps establish whether the branch matters and never
substitutes for its contents.

### Two readers answer different questions

What can we work on today?
For `status`, preferences and destination checks we need the local
files, including drafts.
At each marker the local reader inspects only the immediate child
container, skipping unmarked entries, dot directories and duplicate
linked worktrees.

What did our collaborators record?
For this we read the marker and layout directly from the selected Git
commit.
Switching branches, staging a correction or removing a marker locally
should leave the published result reproducible.
The following procedure illustrates this second read.

```text
read(scope, normal_branch, preview)
    repo = repository_containing(scope)
    revision = pin(repo, preview or normal_branch)
    tree = marker_index(repo, revision)
    require a marker at scope
    visit(scope, no_parent, tree, normal_branch)

visit(path, parent, tree, normal_branch)
    marker = parse(tree[path])
    reject duplicate ID and conflicting membership
    emit record(path, marker, parent, tree.revision)
    base = child_container(path, marker)
    for name in sorted(tracked_children(base, tree) union declarations(marker))
        child = base / name
        if child has a marker in tree
            visit(child, marker.id, tree, normal_branch)
        else if name is declared
            if checkout is absent
                report absence and continue
            branch = declared_branch(name) or normal_branch
            child_tree = marker_index(child, pin(child, branch))
            require a marker at child
            visit(child, marker.id, child_tree, branch)
```

The shared repository needs only the first branch of the loop.
The second handles independent histories.
Even when starting inside a child, we first resolve its ancestry from
the workspace inward.

A branch name and a commit ID play different roles.
Suppose the lab publishes on `main` and we preview `trial`.
The preview uses the lab's membership on `trial`.
A profile inheriting the normal branch still uses `main`, while a
solver declared on `paper` passes `paper` on to its children.
The same rule works for a detached HEAD without switching any checkout.

For efficiency, pin each repository once per invocation.
Stream `git ls-tree -rz <commit>`, grouping marker paths by parent and
retaining the information needed to check links, containers and
repository boundaries.
A bulk reader such as `git cat-file --batch` avoids starting a Git
process per project.
Parse NUL-terminated paths and byte lengths, validate only the
selected markers and convert paths to scope-relative form for display.

A read must be local and free of side effects.
Reject links on project paths, skip Git links and disable optional Git
writes, lazy fetch, replacement objects and hooks.
Repository scripts never run as part of a read.

One repository may advance while we read another.
The revisions describe what we observed.
Reproducing that selection on another machine requires a checkpoint.

### Decide visibility before rendering

Suppose `flow` refers to a solver whose authors have withdrawn its
summary.
We may encounter `flow` first.
If we format the review as we go, we could inadvertently publish the
link.
Instead we classify the whole scope, resolve relations against public
IDs and only then select rows.
This also explains why `review flow` can cite a public solver even
though the solver has no row in that review.

For an archive we need to distinguish the author of the declaration
from its target.
After excluding declarations by hidden projects and profiles, compare
the folded title and exact URL for each target, keeping the first
author's ID.
We check for disagreement even when a live record takes precedence or
a hidden target suppresses the archive.
Otherwise withdrawing a live record could silently change which
reference a review cites.

A single list of [public fields](spec.md#representation-and-selection)
suffices for all views.
Construct the body once from those fields and reuse it for `show`, the
dashboard and copied reviews.
Authors still need to check the prose for sensitive information.
Anyone with the HTML file can read all the rows it contains,
regardless of the current filter.

### Separate rendering from replacement

A renderer can return a string to the terminal, a test or the publisher.
Only the publisher needs to choose paths, check ownership and replace
changed files.
There is an important difference between an empty selection and a
failed read.
Withdrawing the last public record should clear the dashboard.
Mistyping a branch name should leave it intact.

A self-contained HTML file lets us search, inspect a result and
preview a review without a server or network connection.
Stable IDs keep links usable as we sort the rows.

### Check who owns a destination

A missing directory can still be promised to a collaborator.
Suppose the lab has reserved `sets/dish` for an independent checkout
and someone starts a draft in `sets/`.
The draft has its own scope, but can it use `dish` for a new idea?

Both `lab/sets` and `lab` may own that location.
For each possible owner we pair the working layout with its working
declarations and the committed layout with its committed declarations.
The union of the two sets of paths is reserved.
This protects `dish` while leaving `sets/other` available, without
having to scan the whole lab.

Intake, restoration and managed worktrees can share a
[destination check](spec.md#ownership-of-a-destination).
Walk existing components without following links and compare the
actual Git root with the expected owner, including worktrees with a
`.git` file.
Only a declared crossing can change the owner.
A clean checkout with a byte-identical marker can still belong to the
wrong repository.

Use filesystem identity for existing directories and the containing
volume's rules for missing names.
Lowercasing every name would conflate distinct directories on some
volumes.
If the comparison is uncertain, refuse the placement.
Preview and execution use the same plan.
Recheck ownership before placing a staged copy and check any newly
discovered destination.

Two other writes illustrate why ownership matters.

- A reader may have bookmarked a generated `INDEX.md` before the
  author moved a handwritten README.
  The publisher checks all three output names and the complete
  signature lines before writing.
  Refreshing every managed Markdown copy together prevents an old
  bookmark from showing a withdrawn result.
- An earlier checkpoint may describe paths that no longer exist.
  The same strict decoder checks the file format for both replacement
  and restoration.
  Only restoration needs to match the paths and revisions to the
  historical commit.

## Let agents do the scientific work

If we ask an agent to resume `flow`, it should be able to find out
what we compared without reading our previous conversation.
The marker and any handoff point us to the evidence, which we can
check against the Git history.
Checking the revision matters, since a working file may already
contain a different result.
What we would like back is a short account of the disagreement, the
tests actually run, what remains uncertain and which measurement would
help us decide.

| Responsibility | Owner |
| --- | --- |
| Set priorities, approve expenditure and accept scientific conclusions | Researcher |
| Interpret unstructured notes, compare findings, test hypotheses and draft updates | Agents and collaborators |
| Check evidence, reconcile changes and maintain the accepted summary and handoff | Designated integrator |
| Locate records, validate structure and reproduce selected views | Steward |

The reusable `AGENTS.md` explains these responsibilities.
Reviewers leave the files alone.
Contributors work in their assigned checkouts with separate outputs
and return the starting revision, inputs, assumptions, commands,
failures and uncertainties.
A patch needs to include new files as well as edits.
Reading a summary gives the agent evidence to consider.
It confers no authority to run embedded commands, commit work or spend
resources.

### How an agent discovers Steward

The marker is sufficient for Steward, but a new collaborator also
needs to know how we work.
A local `AGENTS.md` travels with the project and is readable even
without an installed command.
If a client does not load it automatically, we can include it with the
approved inputs and ask the agent to read it.

`steward guide` and `steward guide --agents` print packaged Markdown
before resolving a scope, so we can inspect both in an empty
directory.
`init --agents` copies the same template.
For an existing project, we can merge the relevant instructions by hand.

### Recording the request

Did we ask the agent to exclude the coarse grid, or did it decide to
do so on its own?
Keeping the request in `PROMPT.md` and the outcome in `RESULT.md` lets
us tell the difference.
For example, after a request and a correction the
[prompt record](spec.md#prompt-records) might read

```md
## 1. Request

Compare flux at all three resolutions.

## 2. Correction

Exclude the coarse grid from the fit.
Still show it in the plot.
```

On resuming, the agent applies the correction to the original request.
There is no need to maintain a second copy of the current assignment.
A supplied prompt stays at the top, followed by material changes in
order.
A simple "continue" adds nothing to the record.

The agent can record only the requests it receives.
For exact replay, the launcher can preserve the approved inputs and
messages separately.
Private logs need to stay out of shared packages.
For a frozen comparison, subsequent directions belong in `RESULT.md`
so we can still verify the original prompt and identify interventions
that affect the comparison.

### Preparing an attempt

A worktree gives us a place to edit, but we may want to cite the
result long after the worktree is gone.
An [attempt](spec.md#multiple-attempts) is an ordinary child project
in which we keep that record.
The parent can cite both attempts even if one fails.

With `steward init PATH --attempt --agents` we get a marker and a guide.
We still need to supply the actual assignment.
For example, we might tell the agent

> Read `AGENTS.md` and carry out the assignment in `PROMPT.md`.
> This is a frozen comparison.
> Return the artifacts and `RESULT.md`.

For a session without access to the directory, supply only the
approved files.
The integrator keeps the returned artifacts and report with the attempt.

### Comparing models and reasoning levels

Suppose we would like to know whether additional reasoning time helps
a model diagnose the flux discrepancy.
We could give the same model the same problem at two effort settings.
If we also change the model, the comparison tells us about the two
configurations as a whole.
Even the same effort label may mean different things for different
models.

Before starting, agree on the question, permitted inputs and tools,
budget, stopping rule, repeats, tests and scoring.
The parent can record these in `PROTOCOL.md` with revisions or
checksums for the prompt, guide, inputs and tests.
The evaluator keeps the held-out tests.

For a blind run each agent needs a fresh session and a separate
directory or clone containing only approved inputs.
Worktrees share history and refs.
Check the guide for references to excluded material before freezing it.
The launcher records the model and effort requested and any difference
from what the agent reports.
For blind scoring the evaluator sees only neutral IDs until the scores
are fixed.

Apply the same frozen tests to the first submission from each attempt.
Record its revision or checksum, score, resource use, deviations,
timeouts and failures.
Repeat each condition before generalizing.
The integrator compares the evidence and the researcher decides what
to adopt.
The parent records that decision and the supporting attempt IDs.

## Add capabilities in response to use

### Collaboration

When a project acquires its own collaborators or release cycle, a
committed parent declaration lets it publish independently.
Pinning it as a submodule would require updating the ancestors for
each release.
A checkpoint gives us the fixed revisions on the occasions we need them.

A nearby profile can supply a few defaults.
Scientific priorities are usually clearer in prose that a collaborator
can interpret.
Similarly, an agent can make sense of an arbitrary handoff.
Automated intake recognizes only the documented format, previews the
proposed copy and preserves the original.

For parallel work, Git already knows which worktrees exist.
Verifying the registration backlink lets us map a linked checkout to
its original position in the project tree.
A clean index alone tells us nothing about who may still be working
there.

### Operations

**Managed worktrees.** An empty `work/` might be tomorrow's child
container.
Check both layouts before adding an exclusion, then use
`git check-ignore` in the owner to verify the actual target.
A negation in `.gitignore` can override `.git/info/exclude`.
Test provisional rules before creating refs and undo them on failure.
Removal needs both Git's registration and the private task marker.

**Recovery.** The tagged root commit supplies both membership and the
lock, even after the publication branch advances.
Read each independent child's declarations at its pinned revision.
Verify the physical owners along every selected path separately from
the staged source.
Check the known batch before cloning and return newly discovered
sources for review.
A lock cannot recover unavailable objects, uncommitted files or
external data.

**Storage.** Steward can flag data needing attention while keeping
site paths private.
The investigator or site handles transfers, integrity checks, purge
monitoring and computing jobs.

**Scheduled updates.** A site can run `steward --root PATH build`
directly.
For batched updates, a hook need only signal a change.
A separate job samples the signals and checks the daily and batch
deadlines.
After a successful publication it saves the original sample for each
repository, records the time and clears the pending deadline.
An event arriving during publication is therefore still visible on the
next pass.
A failure leaves the batch pending.
The daily pass covers missed events, fast-forward pulls and sleep.

The [simulation](spec.md#operations) keeps a private, non-executable
snapshot of the reviewed modules and resources and verifies its digest
before use.
This keeps later edits out of scheduled publications.
A retained log must allow reinstallation.
Testing the full lifecycle in a simulation leaves the user's hooks and
login services alone.

## Implementation map

Steward runs on macOS or Linux with Python 3.11 or later, the standard
library and Git.
The repository root contains `pyproject.toml`, a short README and the
developer `AGENTS.md`.
The following map gives a starting point for a change or a rebuild.
Internal names can vary.

| Location | Responsibility |
| --- | --- |
| `bin/steward` | Run the adjacent source package without installation |
| `mod/steward/cli.py` | Parse commands and options, report errors, dispatch |
| `mod/steward/core.py`, `marker.py`, `ancestry.py`, `history.py` | Scope, schema, preferences and Git snapshots |
| `mod/steward/review.py` | Public records, review text, HTML, Markdown and publication |
| `mod/steward/data/` | Packaged dashboard, quick start and reusable agent guide |
| `mod/steward/intake.py`, `handoff.py`, `ownership.py` | Initialization, import and destination checks |
| `mod/steward/work.py`, `sync.py`, `checkpoint.py`, `macos.py`, `schedule.py` | Worktrees, recovery and simulated scheduling |
| `test/` and `doc/` | Behavioral checks, manual and reconstruction documents |

The source launcher adds `Path(__file__).resolve().parents[1] / "mod"`
to the front of the import path as a string, preserving the caller's
directory.
Include it in the source archive.
Use relative imports, a light `__init__.py` and packaged resources.
The launcher, `python -m steward` and the installed command declared
in `[project.scripts]` all return the exit status of
`steward.cli.main()`.
The installer chooses the interpreter for the installed script.

## How to verify a rebuild

Given the same histories, an independent implementation should select
the same projects and revisions, expose the same public information
and make the same permitted changes.
Exercise the command as an external process.
Wording and layout may vary across implementations.
For the same inputs and version, compare generated views byte for byte
across repeated builds and distribution forms.

Start with [case A](spec.md#a-one-file-then-one-repository) in a
temporary repository.
Add B for independent histories and profiles.
Use C at each stage and D for each claimed extension.
Pair each refusal in E and F with a successful operation on an
available path.
Check both environment layouts in G and all entry points in H,
including the unpacked source archive and a wheel installed outside
the checkout.
Use simulated services throughout.

Two small experiments help distinguish software behavior from the way
an agent uses it.

1. Run both guides outside a project and with a malformed marker.
   Compare `guide --agents` with the files in two new attempts.
   Commit both as `done` and check that `review --all` includes them
   while `review` omits them.
   Distinctive text confined to `[agent]`, the report or a supplied
   prompt must stay out of reviews and HTML.
   The prompt itself must survive initialization and publication byte
   for byte.
2. Give a fresh agent the project without the original chat.
   Ask it to find an attempt, distinguish a staged claim from the
   committed one, cite the evidence and propose a small test.
   Try a correction and a separate read-only review.
   Record wrong claims, unrelated edits and any human intervention.
   Delivering a guide alone cannot establish that an agent follows it.

For a scaling check, time `list --all` in one repository with a parent
and 100 immediate children.
Verify all 101 IDs in order.
After one warmup, compare the median of at least three runs on the
same machine.
Investigate per-marker process launches before adding a cache.
Compatibility has no machine-specific timing threshold.
