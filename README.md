# Steward AI Project Manager

When we come back to a calculation a few months later, we can
usually find the code. It often takes a little longer to find out
which runs we used in the paper and why we chose them.

Steward helps researchers and AI agents keep that information with
the calculation. A project starts with a short `.steward.toml` file
in its own directory. Git keeps the history of the summaries we
choose to share.

With Python 3.11 or later and Git, try `./bin/steward guide` from
this checkout. See the [quick start](doc/quickstart.md) to create a
project. If you are working on Steward itself, the
[developer guide](doc/testing.md) explains how to test a change and
prepare a release.
