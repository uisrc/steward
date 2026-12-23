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
from pathlib import Path

from .files import Error
from .history import git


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
