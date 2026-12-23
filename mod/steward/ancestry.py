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


"""Resolve each independent checkout through its recorded parent, if any."""

from .files import Error, directory, info
from .history import MissingRef, Unavailable, git, has_history, original, repository
from .marker import MARKER, config, name


def settings_file(path, file):
    folder = path / "etc"
    directory(folder)
    return folder / file


def own_branch(path):
    for file in ("local.toml", "config.toml"):
        origin = settings_file(path, file)
        data = config(origin)
        if "branch" in data:
            return data["branch"], origin
    return "main", "built-in"


def parent_path(path, read):
    """Return the enrolled parent, allowing one named child container."""
    if name(path.name):
        for up in list(path.parents)[:2]:
            parent = read(up)
            if parent and up / parent["children_path"] == path.parent:
                return up
    return None


def working_paths(path, read, active):
    paths = [path]
    while path != active:
        if (path / ".git").is_file():
            path = original(path)
        path = parent_path(path, read)
        if not path:
            break
        paths.append(path)
    return paths


def possible_parent(root, folders):
    """Use working, staged and HEAD markers only as evidence of a boundary."""
    files = [p / MARKER for p in folders if p.is_relative_to(root)]
    if any(info(p) is not None for p in files):
        return True
    paths = [str(p.relative_to(root)) for p in files]
    if git(root, "--literal-pathspecs", "ls-files", "-z", "--", *paths):
        return True
    if not git(root, "rev-parse", "--verify", "HEAD", optional=True):
        return False
    return bool(git(root, "--literal-pathspecs", "ls-tree", "-z", "HEAD",
                    "--", *paths))


class Enrollment:
    """Resolve outer branches before checking the child's exact slot."""

    def __init__(self, history, root):
        self.history = history
        self.parents = {}
        self.branch, self.origin = self.resolve(root, set())

    def resolve(self, root, seen):
        slot = original(root)
        if slot in seen:
            raise Error(f"{slot}: check recursive checkout membership")
        seen.add(slot)
        outer = repository(slot.parent)
        if outer and has_history(outer):
            try:
                branch, origin = self.resolve(outer, seen)
                tree = self.history.tree(outer, branch)
            except MissingRef:
                if possible_parent(outer, slot.parents[:2]):
                    raise
                return own_branch(root)
            up = parent_path(slot, tree.read)
            if up:
                tree.container(slot.parent)
                child = tree.read(up).get("children", {}).get(slot.name)
                if child is not None:
                    if tree.read(slot) or slot in tree.modes:
                        raise Error(f"{slot}: resolve conflicting membership")
                    self.parents[root] = up, tree
                    if "branch" in child:
                        source = f"{up / MARKER} [children.{slot.name}].branch"
                        return child["branch"], source
                    return branch, f"{up / MARKER} inherits {origin}"
        return own_branch(root)

    def paths(self, path, tree):
        result = [path]
        while True:
            if path == tree.root:
                if path not in self.parents:
                    break
                path, tree = self.parents[path]
            else:
                up = parent_path(path, tree.read)
                if not up:
                    break
                # A missing .git can make a declared checkout look like
                # an ordinary draft inside the parent's repository.
                entry = tree.read(up).get("children", {}).get(path.name)
                if entry is not None:
                    if tree.read(path) or path in tree.modes:
                        raise Error(f"{path}: resolve conflicting membership")
                    ref = entry.get("branch", self.branch)
                    raise Unavailable(f"{path}: restore checkout on {ref}")
                path = up
            result.append(path)
        return result


def independent(path, branch, history):
    """Read only ordinary repositories in declared independent slots."""
    dot = path / ".git"
    if not directory(path) or not directory(dot):
        raise Unavailable(f"{path}: restore checkout and {MARKER} on {branch}")
    tree = history.tree(path, branch)
    if not tree.read(path):
        raise Unavailable(f"{path}: commit {MARKER} on {branch}")
    return tree
