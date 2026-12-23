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
example in the specification,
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
