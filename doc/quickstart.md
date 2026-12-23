# Quick start

Suppose we want to check whether the mass flux we measure in a
simulation depends on the grid spacing. We can start recording the
question as soon as it occurs to us, even before we have any results.

## Run Steward

If `steward` is already on your path, you can go straight to the
example. Otherwise, from the software checkout, run

```sh
export PATH="$PWD/bin:$PATH"
steward --version
steward guide
```

This uses the source in this checkout for the rest of the shell
session. You need Python 3.11 or later and Git.
For an editable installation, run `python3 -m pip install -e .` from
the checkout with a nested or external virtual environment active.
[Choosing the command](design.md#choose-the-command) also covers uv.

## Record the question

Move outside the software checkout to a directory where you can
create a fresh example. The last step uses your Git identity for
a local commit.

```sh
mkdir flux-example
cd flux-example
steward init flow --agents
cd flow
steward status
```

Steward reports `flow` as a draft. Open `.steward.toml` and add the
following line to the fields that `init` wrote.

```toml
question = "Does the measured flux converge as we refine the grid?"
```

The marker alone is enough to make this directory a project.
We included `--agents` to give a collaborator an `AGENTS.md` file
explaining how to pick up the work.

## Share a revision

After reviewing the two files, record the question in Git.

```sh
git init -b main
git add .steward.toml AGENTS.md
git commit -m "Ask whether the flux converges"
steward list --all
steward show flow
```

The new project is still an idea, so we use `--all` to include it.
`show` now gives us the question and the commit that records it.
In Steward, *publishing* means using a committed summary in a view.
All of this happens locally.

Try editing the question and staging the change.
Which question would a collaborator see?

```sh
steward status
steward show flow
steward build
```

`status` reports the local edit.
`show` and the offline dashboard in `index.html` still give the
committed question.
The Markdown overview in `README.md` links to the project and the
dashboard.

The [examples](use.md) show how to use these records in a review.
The [command reference](commands.md) gives the syntax for each command.
