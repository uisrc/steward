# Developing and testing Steward

Suppose we are changing the way `show` finds a result.
A collaborator has staged a correction to the flux measurement but has
yet to check it.
Should `show` give us the correction or the value used in the paper?

The [design](design.md#two-readers-answer-different-questions)
explains why we need both values.
The [revision rules](spec.md#revisions) tell us which value each
command should read.

## Work from a checkout

Read `AGENTS.md` and `.steward.toml` at the root of the checkout.
Check the branch, starting commit and local changes before editing.
With Python 3.11 or later, Git, pytest, Sphinx and MyST available, run

```sh
./bin/steward status
pytest
make -C doc html SPHINXOPTS="-nW"
```

The tests run in disposable directories with isolated Git identities.
The manual gets its command reference from `bin/steward` in the same
checkout.
Neither requires an installed copy of Steward.

## Run the examples

From `test/`, run the manual on its own with

```sh
pytest -q test_manual.py
```

The tests read the examples directly from the Markdown files.
They supply the edits we would make by hand and check the resulting
summaries, files and Git revisions.
When changing an example, keep the command and its expected effect
together in the same change.
Distribution checks have their own procedure below.

## Check a change

To test the correction to the flux measurement, commit a marker on
`main` in a temporary repository.
On a trial branch, stage a new finding.
Check that `status` sees the change while `show ID` still gives the
original finding.
After committing on the trial branch, `--head show ID` should give the
correction and `show ID` should still give the original.

Keep the change, its example and its test together.
When returning the work for review, include the starting revision, the
patch or authorized commits, the commands you ran and what remains
unverified.

| Change | What to check |
| --- | --- |
| Repository membership | Advance only the solver in a three-repository lab. A missing child permits a partial view. A missing branch or conflicting declaration stops publication. |
| Publication | Distinguish an unrelated enclosing repository from a parent whose marker was deleted locally. After an archive conflict the old dashboard must be byte for byte unchanged. |
| Refresh | With a simulated clock, signal two changes before the deadline and one during publication. The third must remain pending. Check daily catch-up after a long pause. |
| Traversal | Run `pytest -s test/scale.py` for 100 children. Check all IDs in order and compare the median of three runs after one warmup on the same machine. |

## Check the distribution

Use a disposable, clean checkout with setuptools and wheel available
to the build interpreter. Build into a new directory.
Keep the output path in a variable since the build backend may
change `sys.argv`.

```sh
root="$PWD"
tmp="$(mktemp -d)"
mkdir "$tmp/dist"
python3 -c 'import sys
from setuptools.build_meta import build_wheel, build_sdist
dest = sys.argv[1]
build_wheel(dest)
build_sdist(dest)' "$tmp/dist"
set -- "$tmp"/dist/*.whl
wheel="$1"
tar -xzf "$tmp"/dist/*.tar.gz -C "$tmp"
(
  cd "$tmp"/steward-*/
  ./bin/steward --version
  pytest
)
```

Install the wheel offline and run the checks from outside the source
directory.
The installation test compares the generated command, module entry
point, packaged guides and dashboard.

```sh
python3 -m venv "$tmp/env"
(
  cd "$tmp"
  unset PYTHONPATH
  py="$tmp/env/bin/python"
  "$py" -I -m pip install --no-index --no-deps "$wheel"
  "$py" -I -m pip check
  export STEWARD_TEST_COMMAND="$tmp/env/bin/steward"
  "$py" -I -B -m unittest discover -s "$root/test" -v
  "$py" -I -B -m unittest discover -s "$root/test" -p distribution.py -v
  "$py" -I -B -m unittest discover -s "$root/test" -p scale.py
)
```

## Test Python activation

The default suite creates both layouts with `venv --without-pip`.
It compares the project before and after a Bash subshell activates
the environment.
With uv available, repeat the same tests using
`STEWARD_TEST_UV=1 pytest test/test_environments.py`.
Keep development environments nested or external to the software
checkout to protect `bin/steward`.

## Check wheel and editable installations

The build test fails if setuptools warns that `steward.data` is missing
from the package list.
It also compares both guides and the dashboard in the wheel with the
source files.

From the checkout used for the build, pass the absolute wheel path
from the distribution check.
Use a build interpreter with setuptools and wheel available.
The disposable environments use system site packages for offline
editable builds.

```sh
export STEWARD_TEST_WHEEL="$wheel"
pytest test/installation.py
STEWARD_TEST_UV=1 pytest test/installation.py
```

Run the last command when uv is available.
These checks install into a temporary research workspace and its
nested environment.
A wheel installed into `mod/` keeps its version even in another
Git repository.
For an editable installation we change a tracked file after the
install and check that the command and module both report the change.
The launcher, activation script and parent Git index must stay intact.
