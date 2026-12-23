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


"""Interpret only the bounded review section of a marked handoff."""

import re

from .files import Error, regular
from .marker import FIELDS, STATES, check, identifier, iso

END = "<!-- end review -->"
LABELS = {s.title(): s for s in (*FIELDS, "related", "profile")}


def read(path):
    if not regular(path):
        raise Error(f"{path}: supply a marked handoff")
    lines = path.read_bytes().splitlines()
    if END.encode() not in lines:
        return None
    lines = [s.decode("utf-8") for s in lines[:lines.index(END.encode())]]
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        return None
    header = re.fullmatch(r"# (\S+) \| (.+)", lines[first])
    if not header:
        return None
    ident, title = header.groups()
    check(identifier(ident), path, "id")
    data = dict(id=ident, title=title.strip(), status="idea")
    lines = lines[first + 1:]
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and ("·" in lines[0] or re.match(r"[0-9]{4}-", lines[0])):
        updated, _, state = lines.pop(0).partition("·")
        check(iso(updated.strip()), path, "updated")
        check(state.strip() in STATES, path, "status")
        data.update(updated=updated.strip(), status=state.strip())

    fields = {}
    key = None
    for line in lines:
        label = re.match(r"^([A-Za-z][A-Za-z _-]*):\s*(.*)", line)
        if label:
            key = LABELS.get(label[1])
            if key:
                if key in fields:
                    raise Error(f"{path}: remove repeated {label[1]} label")
                fields[key] = [label[2]]
        elif line.lstrip().startswith("#"):
            key = None
        elif key:
            fields[key].append(line)
    for key, chunks in fields.items():
        text = " ".join(" ".join(chunks).split())
        if key == "profile":
            data["initials"] = text
        elif key == "related":
            ids = [i.removeprefix("@") for i in text.replace(",", " ").split()]
            check(all(map(identifier, ids)), path, "Related")
            data["relations.related"] = ids
        else:
            data[key] = text
    return data
