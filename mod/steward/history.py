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


"""Read local Git trees. Keep all pins private to one invocation."""

import os
import subprocess
from collections import defaultdict
from io import BytesIO
from pathlib import Path

from .files import Error, directory, info, regular
from .marker import MARKER, branch, marker


class Unavailable(Error):
    """A selected revision cannot be verified."""


class MissingRef(Unavailable):
    """The requested revision did not resolve to a commit."""


def git(root, *args, data=None, optional=False, retrieve=False):
    """Return raw bytes without consulting the caller's repository."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="", LC_ALL="C",
               GIT_CEILING_DIRECTORIES=str(root.parent))
    if retrieve:
        env["GIT_ALLOW_PROTOCOL"] = "file:https:ssh"
    cmd = ["git", "-c", "core.hooksPath=/dev/null",
           "-c", "core.fsmonitor=false", "-c", "gc.auto=0",
           "-c", "submodule.recurse=false", *args]
    run = subprocess.run(cmd, input=data or b"", cwd=root, env=env,
                         capture_output=True)
    if run.returncode == 0:
        return run.stdout
    if optional:
        return None
    message = run.stderr.decode(errors="replace").strip()
    raise Unavailable(f"{root}: check git {args[0]} ({message})")


def repository(path):
    """Find the first checkout boundary without probing unrelated repos."""
    for parent in (path, *path.parents):
        dot = parent / ".git"
        if info(dot) is not None:
            if dot.is_symlink():
                raise Error(f"{dot}: use a real checkout")
            return parent
    return None


def has_history(root):
    return bool(git(root, "rev-parse", "--verify", "HEAD", optional=True)
                or git(root, "for-each-ref", "--count=1"))


class Tree:
    """Index marker objects and path boundaries at one immutable revision."""

    def __init__(self, root, revision):
        self.root = root
        self.revision = revision
        self.modes = {}
        self.names = defaultdict(set)
        objects = {}
        listing = git(root, "ls-tree", "-rz", revision)
        for item in listing.split(b"\0"):
            if not item:
                continue
            meta, filename = item.split(b"\t", 1)
            mode, kind, oid = meta.split()
            path = root / os.fsdecode(filename)
            self.modes[path] = mode
            if path.name == MARKER:
                self.names[path.parent.parent].add(path.parent.name)
                if mode.startswith(b"100"):
                    objects[path.parent] = oid
        self.raw = {}
        if objects:
            request = b"".join(oid + b"\n" for oid in objects.values())
            blobs = BytesIO(git(root, "cat-file", "--batch", data=request))
            for path, oid in objects.items():
                header = blobs.readline().split()
                if len(header) != 3 or header[:2] != [oid, b"blob"]:
                    raise Unavailable(f"{path}: restore object {oid.decode()}")
                self.raw[path] = blobs.read(int(header[2]))
                if blobs.read(1) != b"\n":
                    raise Unavailable(f"{path}: check Git object lengths")

    def read(self, path):
        if path in self.raw:
            return marker(self.raw[path], path / MARKER)
        if path / MARKER in self.modes:
            raise Error(f"{path / MARKER}: commit a regular marker")
        return None

    def container(self, path):
        if path in self.modes:
            raise Error(f"{path}: commit a directory as children_path")
        directory(path)


class History:
    def __init__(self):
        self.trees = {}

    def tree(self, root, ref, *, head=False, pin=False):
        if not head and not pin and not branch(ref):
            raise Error(f"{root}: choose a valid local branch ({ref!r})")
        source = "HEAD" if head else ref if pin else "refs/heads/" + ref
        key = root, source
        if key not in self.trees:
            oid = git(root, "rev-parse", "--verify", "--end-of-options",
                      source + "^{commit}", optional=True)
            if not oid:
                raise MissingRef(f"{root}: restore missing commit {source}")
            self.trees[key] = Tree(root, oid.strip().decode())
        return self.trees[key]


#==============================================================================
def original(root):
    """Verify the worktree registration in both directions."""
    if root is None:
        return None
    dot = root / ".git"
    if dot.is_dir() and not dot.is_symlink():
        return root
    if not regular(dot):
        raise Error(f"{dot}: missing Git metadata")
    common = git(root, "rev-parse", "--path-format=absolute",
                 "--git-common-dir").rstrip(b"\n")
    private = git(root, "rev-parse", "--absolute-git-dir").rstrip(b"\n")
    common, private = Path(os.fsdecode(common)), Path(os.fsdecode(private))
    backlink = private / "gitdir"
    if (common.name != ".git" or private.parent != common / "worktrees"
            or not directory(common) or not directory(private.parent)
            or not directory(private) or not regular(backlink)):
        raise Error(f"{root}: use a registered Git worktree")
    target = private / os.fsdecode(backlink.read_bytes().rstrip(b"\n"))
    if Path(os.path.abspath(target)) != dot:
        raise Error(f"{dot}: repair worktree registration backlink")
    if not any(row["worktree"] == str(root) for row in worktrees(root)):
        raise Error(f"{root}: repair missing worktree registration")
    return common.parent


def worktrees(root):
    """Report the selected repository's own registrations, including HEADs."""
    if not root:
        raise Error("Select a project in a Git checkout")
    entries = git(root, "worktree", "list", "--porcelain", "-z")
    record = {}
    for item in entries.split(b"\0"):
        if item:
            key, _, value = os.fsdecode(item).partition(" ")
            record[key] = value
        elif record:
            yield record
            record = {}


def list_worktrees(root):
    for row in worktrees(root):
        branch = row.get("branch", "detached").removeprefix("refs/heads/")
        print(row["worktree"], row.get("HEAD", "unborn"), branch)
