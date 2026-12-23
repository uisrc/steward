# Steward specification

When we return to a project, we would like to know what work exists,
what the investigators have recorded and which decisions still need
attention.
Steward makes these questions answerable from ordinary files and local
Git history.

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
committed in its own repository (section 4).
Skip submodule pointers and duplicate linked worktrees.
Discovering a checkout, profile or URL grants no permission to run
code or retrieve data.

## 3. Core command contract

`steward` and `python -m steward` accept the same arguments and
provide the same help and behavior.

| Command after `steward` | Input and result | Permitted writes |
| --- | --- | --- |
| `init [PATH] [--id ID] [--children-path NAME]` | Default path is the current directory. Report the new marker. | Missing directories and one new marker |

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
