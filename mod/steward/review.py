# Copyright 2026 Chi-kwan Chan
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


"""Resolve public IDs before constructing any view or filtering by state."""

from urllib.parse import quote

from .files import Error
from .marker import FIELDS, RELATIONS

GROUPS = {
    "all": None,
    "active": {"active"},
    "archive": {"parked", "done", "archived"},
    None: {"active", "waiting", "unknown"},
}


class Unknown(Error):
    """The requested ID is not in this public selection."""


def fold(text):
    return " ".join(text.split())


def live(record, root):
    data = record.data
    row = {key: fold(data[key]) for key in FIELDS if key in data}
    path = quote(record.path.relative_to(root).as_posix()) + "/"
    row.update(id=record.id, title=fold(data["title"]), status=data["status"],
               date=data.get("updated", ""), parent=record.parent, path=path,
               revision=record.tree.revision, links=[], relations={})
    status = data.get("preservation", {}).get("status")
    if status:
        row["preservation"] = status
    return row


def body(row):
    lines = [f"# {row['id']} | {row['title']}",
             f"{row['date'] or 'undated'} · {row['status']}"]
    if row["parent"]:
        lines.append("Parent: @" + row["parent"])
    if "url" in row:
        lines.append("Archive: " + row["url"])
    else:
        lines += ["Path: " + row["path"], "Revision: " + row["revision"]]
    for field in ("profile", "preservation", *FIELDS):
        if field in row:
            lines.append(field.title() + ": " + row[field])
    for key, ids in row["relations"].items():
        label = key.replace("_", " ").capitalize()
        lines.append(label + ": " + " ".join("@" + i for i in ids))
    return "\n".join(lines)


def public(records, root):
    """Return the complete portfolio and its optional direct profile."""
    visible = set()
    rows = []
    profile = None
    archives = {}
    for record in records.rows.values():
        data = record.data
        if not data["publish"]:
            continue
        if record.parent and record.parent not in visible:
            continue
        if record.parent and record.path.name == "profile":
            if record.parent == records.rows[root].id:
                profile = live(record, root)
                profile["profile"] = fold(data.get("initials",
                                                   record.id[:2].upper()))
            continue
        rows.append(live(record, root))
        visible.add(record.id)
        for ident, entry in data.get("archive", {}).items():
            entry = (fold(entry["title"]), entry["url"])
            if ident in archives and archives[ident][0] != entry:
                raise Error(f"{record.path}: reconcile archive.{ident} "
                            f"with {archives[ident][1].path}")
            archives.setdefault(ident, (entry, record))

    # Compare all public declarations before a live or private ID hides one.
    for ident in archives.keys() & records.ids.keys():
        del archives[ident]
    targets = visible | archives.keys()
    for row in rows + ([profile] if profile else []):
        path = records.ids[row["id"]]
        relations = records.rows[path].data.get("relations", {})
        links = set()
        for key in RELATIONS:
            ids = [i for i in dict.fromkeys(relations.get(key, []))
                   if i in targets and i != row["id"]]
            if ids:
                row["relations"][key] = ids
                links.update(ids)
        row["links"] = sorted(links)
        row["body"] = body(row)

    for ident, ((title, url), owner) in sorted(archives.items()):
        row = dict(id=ident, title=title, url=url, status="archived",
                   parent=owner.id, date="", links=[], relations={})
        row["body"] = body(row)
        rows.append(row)
    return rows, profile


def select(rows, group=None, ident=None):
    if ident is not None:
        for row in rows:
            if row["id"] == ident:
                return [row]
        raise Unknown(f"Unknown ID {ident}. Check the scope and list --all")
    states = GROUPS[group]
    return [r for r in rows if states is None or r["status"] in states]
