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
