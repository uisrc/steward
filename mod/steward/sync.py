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


"""Plan one approved batch of missing repositories from recorded membership."""

import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .ancestry import independent
from .checkpoint import committed_lock
from .files import Error, absolute, directory, regular, vacant
from .history import git
from .marker import MARKER, name
from .ownership import check_owner, folded, same_slot
from .sources import clone, remote
from .work import clean


@dataclass
class Missing:
    dest: Path
    owner: Path
    source: str
    branch: str
    pin: str | None
    ancestors: set

    def check(self):
        check_owner(self.dest.parent, self.owner)
        vacant(self.dest)


def source_path(source, dest, ancestors):
    if not source:
        raise Error(f"{dest}: supply a committed git URL or absolute path")
    if source.startswith("/"):
        source = str(absolute(source))
        if not Path(source).is_dir():
            raise Error(f"{dest}: restore local source {source}")
    elif not remote(source):
        raise Error(f"{dest}: approve an absolute path, HTTPS or Git SSH")
    if source.rstrip("/") in ancestors:
        raise Error(f"{dest}: resolve recursive source {source}")
    return source


class Plan:
    def __init__(self, scope, pins, names):
        self.scope = scope
        self.pins = pins
        self.names = names
        self.missing = []
        self.found = set()
        self.ids = {}

    def relative(self, path):
        return str(path.relative_to(self.scope.path))

    def check_pins(self, selected):
        if self.pins is None:
            return
        for key in self.pins.keys() - self.found:
            path = self.scope.path / key
            if selected and not any(path.is_relative_to(p) for p in selected):
                continue
            if not any(path.is_relative_to(m.dest) for m in self.missing):
                raise Error(f"{key}: extra pin, check committed membership")

    def walk(self, path, dest, tree, branch, ancestors, *, top=False):
        """Use logical destinations even when validating a staged clone."""
        data = tree.read(path)
        if not data:
            raise Error(f"{dest}: commit {MARKER} at {tree.revision}")
        ident = data["id"]
        if ident in self.ids:
            first = self.ids[ident]
            raise Error(f"Duplicate ID {ident} at {dest} and {first}")
        self.ids[ident] = dest
        base = path / data["children_path"]
        target = dest / data["children_path"]
        tree.container(base)
        check_owner(base, tree.root)
        children = data.get("children", {})
        slots = {s for s in tree.names[base] if not s.startswith(".")}
        slots.update(children)
        spellings = {}
        for slot in sorted(slots):
            other = spellings.setdefault(folded(slot), slot)
            if other != slot and same_slot(base / slot, base / other):
                raise Error(f"{target}: disambiguate {slot} and {other}")
        if top and self.names:
            unknown = self.names - slots
            if unknown:
                raise Error(f"{dest}: check child names {sorted(unknown)}")
            slots = self.names
        for slot in sorted(slots):
            if not name(slot):
                raise Error(f"{dest}: correct invalid child name {slot!r}")
            child = base / slot
            to = target / slot
            present = directory(child)
            regular(child / MARKER)
            if slot not in children:
                self.walk(child, to, tree, branch, ancestors)
                continue
            if child in tree.modes or slot in tree.names[base]:
                raise Error(f"{to}: resolve conflicting membership")
            entry = children[slot]
            chosen = entry.get("branch", branch)
            pin = None
            if self.pins is not None:
                key = self.relative(to)
                if key not in self.pins:
                    raise Error(f"{key}: missing lock pin")
                self.found.add(key)
                pin = self.pins[key]
            source = entry.get("git")
            if not present:
                source = source_path(source, to, ancestors)
                job = Missing(to, tree.root, source, chosen, pin, ancestors)
                self.missing.append(job)
                continue
            if not directory(child / ".git"):
                raise Error(f"{to}: occupied, provide an ordinary checkout")
            if pin:
                other = self.scope.history.tree(child, pin, pin=True)
                clean(child, pin)
            else:
                other = independent(child, chosen, self.scope.history)
            seen = ancestors | {str(to)}
            if source:
                seen.add(source.rstrip("/"))
            self.walk(child, to, other, chosen, seen)
        if top:
            selected = [target / s for s in self.names]
            self.check_pins(selected)

    def restore(self, job):
        """Validate the newly visible membership before exposing the copy."""
        job.check()
        with TemporaryDirectory(dir=self.scope.path, prefix=".sync-") as tmp:
            path = Path(tmp) / "checkout"
            clone(job.source, path, job.branch, job.pin)
            if job.pin:
                tree = self.scope.history.tree(path, job.pin, pin=True)
                clean(path, job.pin)
            else:
                tree = independent(path, job.branch, self.scope.history)
            seen = job.ancestors | {job.source.rstrip("/"), str(job.dest)}
            self.missing.remove(job)
            self.walk(path, job.dest, tree, job.branch, seen)
            self.check_pins([job.dest])
            job.check()
            job.dest.parent.mkdir(parents=True, exist_ok=True)
            path.rename(job.dest)


def describe(jobs):
    for job in jobs:
        print("Missing", job.dest, "from", job.source,
              "pin" if job.pin else "branch", job.pin or job.branch)


def sync(scope, args):
    if not scope.repo or scope.repo != scope.original:
        raise Error(f"{scope.path}: sync from the original checkout")
    scope.resolve()
    if args.locked:
        tree, pins = committed_lock(scope)
    else:
        tree, pins = scope.selected_tree(), None
    plan = Plan(scope, pins, set(args.names))
    origins = {str(scope.repo)}
    origin = git(scope.repo, "config", "--get", "remote.origin.url",
                 optional=True)
    if origin:
        origins.add(origin.decode().strip().rstrip("/"))
    plan.walk(scope.path, scope.path, tree, scope.branch, origins, top=True)
    if not plan.missing:
        print("All selected repositories are present.")
        return
    describe(plan.missing)
    if not args.apply:
        return
    added = []
    try:
        for job in plan.missing.copy():
            plan.restore(job)
            added.append(job.dest)
            print("Added", job.dest)
    except (Error, OSError):
        for dest in added:
            print("Already added", dest, file=sys.stderr)
        raise
    if plan.missing:
        print("Pending new sources. Review before another --apply.")
        describe(plan.missing)
