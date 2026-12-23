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
from dataclasses import dataclass
from pathlib import Path

from .ancestry import Enrollment, own_branch, settings_file, working_paths
from .files import Error, absolute, directory, info, regular
from .history import History, Tree, original, repository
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

#==============================================================================
class Scope:
    """Keep working preferences separate from committed enrollment."""

    def __init__(self, args):
        self.path, self.active = locate(args.root)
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

    def require_active(self, paths):
        if self.active and self.active not in paths:
            raise Error(f"{self.path}: outside STEWARD_ROOT {self.active}, "
                        "select a project explicitly with --root")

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
