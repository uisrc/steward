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


"""Select an investigation once, then walk local and recorded membership."""

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from .ancestry import (Enrollment, independent, own_branch, settings_file,
                       working_paths)
from .files import Error, absolute, directory, info, regular
from .history import (History, Tree, Unavailable, has_history, original,
                      repository)
from .marker import DEFAULTS, MARKER, config, marker, name


def local(path):
    file = path / MARKER
    if directory(path) and regular(file):
        return marker(file.read_bytes(), file)
    return None


def locate(root):
    active = os.environ.get("STEWARD_ROOT")
    if root is not None:
        path, boundary = absolute(root), None
    else:
        boundary = absolute(active) if active else None
        cwd = Path.cwd()
        path = None
        for here in (cwd, *cwd.parents):
            if info(here / MARKER) is not None:
                path = here
                break
            if (here / ".git").is_file():
                raise Error(f"{here}: select a marked project here")
        if path is None:
            path = boundary
    if path is None:
        raise Error("No project here. Use steward init or --root PATH")
    if not regular(path / MARKER):
        raise Error(f"{path}: missing {MARKER}, use init or --root PATH")
    return path, boundary


def preferences(paths):
    values = DEFAULTS.copy()
    origins = dict.fromkeys(values, "built-in")
    roles = {}
    for path in paths:
        base = path / local(path)["children_path"]
        directory(base)
        for role in ("profile", "steward"):
            candidate = base / role
            if role in roles or candidate.is_file():
                continue
            if local(candidate):
                roles[role] = candidate

    def update(table, origin):
        for key, value in table.items():
            if key in DEFAULTS or key.startswith("storage."):
                values[key] = value
                origins[key] = origin

    projects = list(reversed(paths))
    if "profile" in roles:
        projects.insert(0, roles["profile"])
    for path in projects:
        update(local(path).get("defaults", {}), path / MARKER)
    for file in ("config.toml", "local.toml"):
        for path in reversed(paths):
            origin = settings_file(path, file)
            data = config(origin)
            update(data, origin)
            update({"storage." + k: v
                    for k, v in data.get("storage", {}).items()}, origin)
    return roles, values, origins


#==============================================================================
@dataclass
class Record:
    path: Path
    data: dict
    parent: str | None
    tree: Tree | None = None
    branch: str | None = None

    @property
    def id(self):
        return self.data["id"]


class Records:
    def __init__(self):
        self.rows = {}
        self.ids = {}
        self.absent = set()

    def insert(self, record):
        if record.id in self.ids:
            first = self.ids[record.id]
            raise Error(f"Duplicate ID {record.id} at {first} and "
                        f"{record.path}, rename one project")
        self.rows[record.path] = record
        self.ids[record.id] = record.path

    def discover(self, path, parent=None, data=None):
        if data is None:
            data = local(path)
        if not data:
            return
        record = Record(path, data, parent)
        self.insert(record)
        base = path / data["children_path"]
        if not directory(base):
            return
        for child in sorted(base.iterdir(), key=lambda p: p.name):
            if child.name.startswith("."):
                continue
            if child.is_symlink():
                if (child / MARKER).exists():
                    raise Error(f"{child}: remove linked project")
                continue
            if not child.is_dir() or info(child / MARKER) is None:
                continue
            if not name(child.name):
                raise Error(f"{child}: rename invalid project directory")
            if (child / ".git").is_file():
                continue
            self.discover(child, record.id)

    def visit(self, path, tree, branch, history, parent=None):
        data = tree.read(path)
        if data is None:
            raise Unavailable(f"{path}: commit {MARKER} on {branch} "
                              f"({tree.revision})")
        record = Record(path, data, parent, tree, branch)
        self.insert(record)
        base = path / data["children_path"]
        tree.container(base)
        declarations = data.get("children", {})
        for slot in sorted(tree.names[base] | declarations.keys()):
            if slot.startswith("."):
                continue
            if not name(slot):
                raise Error(f"{base / slot}: rename invalid child")
            child = base / slot
            directory(child)
            regular(child / MARKER)
            if slot not in declarations:
                self.visit(child, tree, branch, history, record.id)
                continue
            if slot in tree.names[base] or child in tree.modes:
                raise Error(f"{child}: resolve shared and declared membership")
            if info(child) is None:
                self.absent.add(child)
                root = next(iter(self.rows))
                print(f"Warning: absent {child.relative_to(root)}, restore "
                      "the declared checkout", file=sys.stderr)
                continue
            selected = declarations[slot].get("branch", branch)
            other = independent(child, selected, history)
            self.visit(child, other, selected, history, record.id)


#==============================================================================
class Scope:
    """Keep working preferences separate from committed enrollment."""

    def __init__(self, args):
        self.path, self.active = locate(args.root)
        self.head = args.head
        self.preview = args.branch
        self.history = History()
        self.repo = repository(self.path)
        self.original = original(self.repo)
        if self.active and self.original and self.original != self.repo:
            if self.active.is_relative_to(self.original):
                relative = self.active.relative_to(self.original)
                self.active = self.repo / relative
                if not regular(self.active / MARKER):
                    raise Error(f"{self.active}: restore the worktree marker")
        self.paths = working_paths(self.path, local, self.active)
        self.roles, self.settings, self.origins = preferences(self.paths)
        self.enrollment = None

    def resolve(self):
        if self.enrollment is None:
            if self.repo:
                self.enrollment = Enrollment(self.history, self.repo)
                self.branch = self.enrollment.branch
                self.origin = self.enrollment.origin
            else:
                self.branch, self.origin = own_branch(self.paths[-1])
            self.source = "HEAD" if self.head else self.preview or self.branch

    def require_active(self, paths):
        if self.active and self.active not in paths:
            raise Error(f"{self.path}: outside STEWARD_ROOT {self.active}, "
                        "select a project explicitly with --root")

    def local_records(self):
        records = Records()
        records.discover(self.path)
        return records

    def selected_tree(self, *, drafts=False):
        self.resolve()
        root = self.repo
        required = root and root in self.enrollment.parents
        preview = self.head or self.preview is not None
        if not root or (not preview and not has_history(root)):
            if drafts and not preview and not required:
                self.require_active(self.paths)
                return None
            raise Unavailable(f"{root or self.path}: no commit for "
                              f"{self.source}, initialize Git and commit")
        tree = self.history.tree(root, self.source, head=self.head)
        if required and not tree.read(root):
            raise Unavailable(f"{root}: commit {MARKER} on {self.source}")
        paths = self.enrollment.paths(self.path, tree)
        if not tree.read(self.path) and drafts and not preview:
            self.require_active(self.paths)
            return None
        self.require_active(paths)
        return tree

    def publication(self, *, drafts=False):
        result = Records()
        tree = self.selected_tree(drafts=drafts)
        if tree:
            result.visit(self.path, tree, self.branch, self.history)
        return result

    def describe(self, origin):
        self.resolve()
        self.require_active(self.paths)
        print("Scope:", self.path)
        print("Workspace:", self.paths[-1])
        print("Repository:", self.repo or "none")
        for role in ("profile", "steward"):
            print(f"{role}: {self.roles.get(role, 'none')}")
        layout = local(self.path)["children_path"]
        for key, value, source in [
            ("children_path", layout, self.path / MARKER),
            ("branch", self.branch, self.origin),
            *((k, v, self.origins[k]) for k, v in self.settings.items()),
        ]:
            print(f"{key} = {value}" + (f" ({source})" if origin else ""))

    def status(self):
        print(f"Scope: {self.path}")
        working = self.local_records()
        try:
            published = self.publication(drafts=True)
            print(f"Source: {self.source}")
        except (Error, OSError):
            for path, row in working.rows.items():
                print(path.relative_to(self.path), row.id, "unverified")
            raise

        paths = working.rows.keys() | published.rows.keys() | published.absent
        for path in sorted(paths, key=lambda p: p.parts):
            here = path.relative_to(self.path)
            old = published.rows.get(path)
            new = working.rows.get(path)
            match = new and old and old.id == new.id
            if path in published.absent:
                print(here, "absent checkout")
            if old:
                label = "missing locally"
                if match:
                    raw = (path / MARKER).read_bytes()
                    changed = old.tree.raw[path] != raw
                    label = "local changes" if changed else ""
                print(here, old.id, old.tree.revision, label)
            if new and not match:
                print(here, new.id, "draft")
