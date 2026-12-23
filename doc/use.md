# Working with Steward

## Picking up a calculation

Suppose a collaborator asks whether we can use the flux measurement
in a second paper.
Before repeating the calculation, we would like to know which runs
went into the first one and what we learnt from comparing them.

In the `flow` directory from the [quick start](quickstart.md), we can
ask for both the published result and any local changes.

```sh
steward show flow
steward status
```

If the project still contains only the question, we know what is
missing from the record.
Once we have compared the runs, we might add the following fields to
the marker and change the existing `status` to `"waiting"`.

```toml
finding = "The two estimates disagree on the coarsest grid."
evidence = "See research/flux.md for the run IDs and the comparison."
next = "Check that both routines integrate over the same surface."
```

A colleague following the evidence reference should be able to
reproduce the comparison.
We would therefore include the run IDs and the method in
`research/flux.md` and review the two files together before committing
them.

After the commit, we can prepare a request for advice.

```sh
steward review flow
```

An agent can look up the runs, check the routines and tell us whether
a finer grid would help settle the question.
The researcher decides whether to spend the computing time.

## Comparing two attempts

When two agents investigate the same question, we usually want to keep
both answers, even if we adopt only one.
From `flow/`, give each attempt its own directory and ID.

```sh
steward init a --id flow-a --attempt --agents
steward init b --id flow-b --attempt --agents
```

For ordinary work we might ask one agent to check the integration and
the other to examine the resolution dependence.
If we want to compare two models instead, we need to give them the
same assignment and inputs.
In either case the parent records the question and the eventual
decision.

Put the assignment in each attempt's `PROMPT.md` and ask the agent to
read `AGENTS.md` and `PROMPT.md` before starting.
The agent records the outcome, evidence and any limitations in
`RESULT.md`.
For a
[controlled comparison](design.md#comparing-models-and-reasoning-levels),
freeze the prompt and run each agent in a fresh session with only the
approved inputs.
The two directories above are where we keep the records.
They do not isolate one agent from the other's work.

Once the summaries are committed, we can include both attempts in a
review even after we mark them `done`.

```sh
steward review --all
steward build
```

In the dashboard, **Preview review** shows what will be copied for the
displayed projects.
The review limit counts decisions, so a limit of two can still cover
many runs.
Check the complete HTML file before sharing it, since filtering leaves
the other records in the file.
