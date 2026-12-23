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


"""Manage only worktrees with a matching private ownership record."""

import os
from contextlib import contextmanager
from pathlib import Path

from .ancestry import Enrollment
from .core import local
from .files import Error, directory, info, regular, vacant
from .history import git, original, repository, worktrees
from .marker import MARKER, identifier
from .ownership import check_owner, reserved, same_slot


def safe_index(root):
    """Refuse flags that can hide edits and filters that can execute code."""
    if git(root, "config", "--local", "--get-regexp",
           r"^filter\..*\.(clean|smudge|process)$", optional=True):
        raise Error(f"{root}: check repository filters before proceeding")
    listing = git(root, "ls-files", "-vz").split(b"\0")
    if any(item and not item.startswith(b"H ") for item in listing):
        raise Error(f"{root}: inspect hidden or unresolved index entries")
    return {root / os.fsdecode(item[2:]) for item in listing if item}


def clean(root, revision, *, ignore_lock=False, removing=False):
    """Check the revision and cleanliness without refreshing the index."""
    if git(root, "rev-parse", "HEAD").strip().decode() != revision:
        raise Error(f"{root}: check out the expected commit {revision}")
    tracked = safe_index(root)
    args = ["status", "--porcelain=v1", "-z", "--untracked-files=all",
            "--ignore-submodules=none"]
    if removing:
        args.append("--ignored")
    if ignore_lock:
        args += ["--", ".", ":(exclude,top)steward.lock"]
    if git(root, *args):
        raise Error(f"{root}: save dirty or untracked work before proceeding")
    if removing:
        allowed = {root / ".git"}
        for file in tracked:
            allowed.add(file)
            for folder in file.parents:
                if folder == root:
                    break
                allowed.add(folder)
        def fail(error):
            raise error

        for base, dirs, files in os.walk(root, onerror=fail):
            for entry in dirs + files:
                path = Path(base) / entry
                if path not in allowed:
                    raise Error(f"{path}: preserve untracked work")


def private_marker(path):
    private = git(path, "rev-parse", "--absolute-git-dir").rstrip(b"\n")
    return Path(os.fsdecode(private)) / "steward-task"


def owned(root, dest, branch):
    """Verify the registration from the original and from the worker."""
    rows = [r for r in worktrees(root) if r["worktree"] == str(dest)]
    ref = "refs/heads/" + branch
    if (len(rows) != 1 or rows[0].get("branch") != ref
            or "locked" in rows[0] or "prunable" in rows[0]
            or not directory(dest) or original(dest) != root):
        raise Error(f"{dest}: verify worktree registration and branch {ref}")
    marker = private_marker(dest)
    if not regular(marker, single=True) or marker.read_bytes() != (
            branch + "\n").encode():
        raise Error(f"{dest}: missing or changed steward-task, keep checkout")


def reserve(scope, workspace, owner):
    """Check both layouts and every existing occupant before ignoring work/."""
    area = workspace / "work"
    if any(same_slot(area, slot) for slot in reserved(scope, workspace, owner)):
        raise Error(f"{area}: reserved by workspace membership")
    if info(area / MARKER) is not None:
        raise Error(f"{area}: occupied by a marked project")
    branch = Enrollment(scope.history, owner).branch
    tree = scope.history.tree(owner, branch)
    for data in (local(workspace), tree.read(workspace)):
        if not data:
            continue
        base = workspace / data["children_path"]
        if same_slot(base, area):
            raise Error(f"{area}: reserved by children_path")
    depth = len(area.parts)
    for path in tree.modes.keys() | safe_index(owner):
        if len(path.parts) >= depth and same_slot(Path(*path.parts[:depth]), area):
            raise Error(f"{area}: preserve tracked work before proceeding")
    if area.exists():
        for group in area.iterdir():
            if not identifier(group.name) or not directory(group):
                raise Error(f"{group}: preserve unrelated work")
            for dest in group.iterdir():
                if not identifier(dest.name) or not directory(dest):
                    raise Error(f"{dest}: preserve unrelated work")
                root = original(dest)
                if root == dest:
                    raise Error(f"{dest}: preserve unrelated checkout")
                owned(root, dest, str(dest.relative_to(workspace)))


@contextmanager
def exclusion(owner, area, dest):
    """Check Git's effective rule before creating a ref or worktree."""
    target = dest.relative_to(owner).as_posix() + "/"

    def ignored():
        return git(owner, "check-ignore", "-q", "--", target,
                   optional=True) is not None

    if ignored():
        yield
        return

    rule = "/" + area.relative_to(owner).as_posix() + "/"
    if any(c in rule for c in "*?[]\\\n"):
        raise Error(f"{area}: cannot construct literal Git exclusion")
    path = owner / ".git/info/exclude"
    existed = directory(path.parent)
    saved = path.read_bytes() if regular(path, single=True) else None
    before = saved or b""
    if rule.encode() in before.splitlines():
        raise Error(f"{dest}: check conflicting Git ignore rules")
    addition = b"\n" if before and not before.endswith(b"\n") else b""
    addition += rule.encode() + b"\n"
    if not existed:
        path.parent.mkdir()
    try:
        with path.open("xb" if saved is None else "ab") as stream:
            stream.write(addition)
        if not ignored():
            raise Error(f"{dest}: check conflicting Git ignore rules")
        yield
    except BaseException:
        if regular(path, single=True) and path.read_bytes() == before + addition:
            if saved is None:
                path.unlink()
            else:
                with path.open("r+b") as stream:
                    stream.truncate(len(saved))
        if not existed and not any(path.parent.iterdir()):
            path.parent.rmdir()
        raise


def manage(scope, task, *, remove):
    if not identifier(task):
        raise Error("Choose an ID-shaped task")
    if not scope.repo or scope.repo != scope.original:
        raise Error(f"{scope.path}: manage worktrees from the original")
    scope.require_active(scope.paths)
    tree = scope.selected_tree()
    data = tree.read(scope.path)
    if not data:
        raise Error(f"{scope.path}: commit a marker on {scope.branch}")
    workspace = scope.paths[-1]
    branch = f"work/{data['id']}/{task}"
    dest = workspace / branch
    owner = repository(workspace)
    if not owner or owner != original(owner):
        raise Error(f"{workspace}: work from an original Git workspace")
    if owner != scope.repo and workspace not in scope.enrollment.paths(
            scope.path, tree):
        raise Error(f"{workspace}: check committed workspace membership")
    check_owner(dest.parent, owner)
    if remove:
        owned(scope.repo, dest, branch)
        tip = git(dest, "rev-parse", "HEAD").strip().decode()
        clean(dest, tip, removing=True)
        if git(scope.repo, "merge-base", "--is-ancestor", tip,
               tree.revision, optional=True) is None:
            raise Error(f"{branch}: preserve unpublished commits")
        git(scope.repo, "worktree", "remove", str(dest))
        print("Removed", dest, "and kept branch", branch)
        return

    vacant(dest)
    ref = "refs/heads/" + branch
    if git(scope.repo, "show-ref", "--verify", "--quiet", ref,
           optional=True) is not None:
        raise Error(f"{ref}: choose an unused task")
    reserve(scope, workspace, owner)
    if owner != scope.repo:
        safe_index(scope.repo)
    with exclusion(owner, workspace / "work", dest):
        check_owner(dest.parent, owner)
        git(scope.repo, "worktree", "add", "-b", branch, str(dest), tree.revision)
    with private_marker(dest).open("x", encoding="utf-8") as f:
        f.write(branch + "\n")
    print("Branch:", branch)
    print("Starting revision:", tree.revision)
    print("Open:", dest / scope.path.relative_to(scope.repo))
