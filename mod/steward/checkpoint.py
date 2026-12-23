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


"""Capture and recognize version 1 checkpoints of independent histories."""

import json
import re

from .files import Error, regular, replace
from .history import git
from .marker import name
from .work import clean

LOCK = "steward.lock"


def unique(pairs):
    table = dict(pairs)
    if len(pairs) != len(table):
        raise ValueError("duplicate key")
    return table


def decode(raw, path):
    """Check structure without imposing today's membership on an old lock."""
    try:
        data = json.loads(raw.decode(), object_pairs_hook=unique)
        if (not isinstance(data, dict)
                or data.keys() != {"version", "revisions"}
                or type(data["version"]) is not int or data["version"] != 1
                or not isinstance(data["revisions"], dict)):
            raise ValueError("expected version 1 and revisions")
        for key, value in data["revisions"].items():
            if (not all(map(name, key.split("/")))
                    or not isinstance(value, str) or len(value) not in (40, 64)
                    or not re.fullmatch(r"[0-9a-f]+", value)):
                raise ValueError(f"invalid pin for {key!r}")
    except (ValueError, RecursionError) as e:
        raise Error(f"{path}: move invalid lock aside ({e})") from e
    return data["revisions"]


def original_root(scope):
    if scope.path != scope.repo or scope.original != scope.repo:
        raise Error(f"{scope.path}: select the original repository root")


def lock(scope):
    original_root(scope)
    path = scope.path / LOCK
    old = None
    if regular(path, single=True):
        old = path.read_bytes()
        decode(old, path)
    records = scope.publication()
    if records.absent:
        raise Error(f"{min(records.absent)}: restore missing checkout first")
    pins = {}
    for row in records.rows.values():
        if row.path == row.tree.root:
            root = row.path == scope.path
            clean(row.path, row.tree.revision, ignore_lock=root)
            if not root:
                pins[str(row.path.relative_to(scope.path))] = row.tree.revision
    for folder in scope.local_records().rows:
        if folder == scope.path:
            continue
        key = str(folder.relative_to(scope.path))
        if (folder / ".git").exists() and key not in pins:
            raise Error(f"{folder}: declare independent project first")
    data = json.dumps(dict(version=1, revisions=pins),
                      indent=2, sort_keys=True)
    raw = (data + "\n").encode()
    if old != raw:
        replace({path: raw})
    print(path, "pins", len(pins), "independent repositories")


def committed_lock(scope):
    """Read the root and the lock from exactly the same HEAD."""
    original_root(scope)
    tree = scope.history.tree(scope.path, "HEAD", head=True)
    path = scope.path / LOCK
    if not tree.modes.get(path, b"").startswith(b"100"):
        raise Error(f"{path}: commit a regular lock at HEAD")
    raw = git(scope.path, "cat-file", "blob", tree.revision + ":" + LOCK)
    if not regular(path, single=True) or path.read_bytes() != raw:
        raise Error(f"{path}: restore the lock from HEAD")
    pins = decode(raw, path)
    clean(scope.path, tree.revision)
    scope.require_active(scope.enrollment.paths(scope.path, tree))
    return tree, pins
