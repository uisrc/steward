# Steward

Steward helps people and AI agents organize research in ordinary folders.
Each project has a stable ID and can contain other projects. A single
.steward.toml file containing `id = "dust"` is enough to start.

## Pick up an existing project

Read the nearest .steward.toml and any local AGENTS.md. Run
`steward status` to see drafts and local changes. Follow the evidence
paths to check the work.

Once the marker is committed on the publication branch (usually main),
use these commands to read its summaries. Staging alone leaves them
unchanged. Replace ID with a project ID.

- `steward list --all` includes ideas and finished work.
- `steward show ID` shows one summary and its evidence references.
- `steward review --all` prints a decision prompt for a reviewer.

By default, list and review omit ideas and completed work.

## Start a project

Start with an unused directory name.

    steward init dust --agents
    cd dust
    steward status

Omit --agents for just the marker. Fill in question, finding, next and
evidence in .steward.toml as you go. Review what you share before a
Git commit. Steward leaves Git setup and commits to you.

Inside a project, `steward add trial-a` previews a child. To create it,
run `steward add trial-a --apply`. Use `steward build` to write a local
dashboard and Markdown overview from committed records.

## Work with an agent

`steward guide --agents` prints the AGENTS.md template. Merge relevant
instructions into an existing guide by hand. For an attempt, keep the
assignment in PROMPT.md and the report in RESULT.md.
The agent records requests. Steward never reads the chat or runs a prompt.
