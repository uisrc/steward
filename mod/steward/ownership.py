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


"""Check the physical destination independently of the selected view."""

import os
import sys
from unicodedata import normalize

from .ancestry import Enrollment, possible_parent
from .core import local
from .files import Error, absolute, directory, info
from .history import MissingRef, has_history, repository


def check_owner(folder, expected):
    """An existing component may be a checkout even without a marker."""
    absolute(folder)
    actual = repository(folder)
    if actual != expected:
        raise Error(f"{folder}: unexpected Git boundary at {actual or expected}, "
                    "check the owning checkout before writing")


def case_sensitive(folder):
    """Inspect the containing filesystem without creating a preview file."""
    while not directory(folder):
        folder = folder.parent
    # Darwin's sys/unistd.h defines _PC_CASE_SENSITIVE even on builds
    # where Python omits it from os.pathconf_names.
    if sys.platform == "darwin":
        value = os.pathconf(folder, 11)
        if value in (0, 1):
            return bool(value)
    for item in folder.iterdir():
        other = item.with_name(item.name.swapcase())
        if item.name.isascii() and other != item:
            entry = info(other)
            return entry is None or not os.path.samestat(item.lstat(), entry)
    raise Error(f"{folder}: cannot determine case sensitivity, "
                "choose an unambiguous name")


def folded(name):
    return normalize("NFD", name).casefold()


def same_slot(left, right):
    """Compare a pair of proposed locations, including absent leaves."""
    if left == right:
        return True
    if (len(left.parts) != len(right.parts)
            or folded(left.name) != folded(right.name)
            or not same_slot(left.parent, right.parent)):
        return False
    if left.name == right.name:
        return True
    a, b = info(left), info(right)
    if a or b:
        return bool(a and b and os.path.samestat(a, b))
    return not case_sensitive(left.parent)


def layouts(scope, parent):
    """Consider each parent's working and committed declarations together."""
    draft = local(parent)
    if draft:
        yield draft
    root = repository(parent)
    if not root or not has_history(root):
        return
    try:
        if root == scope.repo:
            scope.resolve()
            branch = scope.branch
        else:
            branch = Enrollment(scope.history, root).branch
        tree = scope.history.tree(root, branch)
    except MissingRef:
        if root == scope.repo or possible_parent(root, [parent]):
            raise
        return
    # Git stores the original spelling even when --root used a case alias.
    for recorded in tree.raw.keys() | {parent}:
        if same_slot(parent, recorded):
            published = tree.read(recorded)
            if published and published != draft:
                yield published


def attachment_owner(scope, target):
    """Allow a handoff to cross only committed checkout boundaries."""
    owner = repository(target)
    if owner == scope.repo:
        return owner
    if owner is None:
        raise Error(f"{target}: restore the original checkout")
    enrollment = Enrollment(scope.history, owner)
    root = owner
    while root != scope.repo:
        parent = enrollment.parents.get(root)
        if parent is None or not parent[0].is_relative_to(scope.path):
            raise Error(f"{root}: verify checkout membership before attaching")
        root = parent[1].root
    return owner


def reserved(scope, base, owner):
    """A draft on a named container cannot release its parent's slots."""
    check_owner(base, owner)
    slots = set()
    for parent in (base, base.parent):
        for data in layouts(scope, parent):
            if same_slot(base, parent / data["children_path"]):
                slots.update(base / name for name in data.get("children", {}))
    return slots
