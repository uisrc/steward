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


"""Check local paths before reading or replacing files."""

import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile


class Error(Exception):
    """A diagnostic for the owner of a project."""


def info(path):
    """Return lstat information, or None for an absent path."""
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def directory(path):
    """Require a real directory if the path exists."""
    entry = info(path)
    if entry is None:
        return False
    if not stat.S_ISDIR(entry.st_mode):
        raise Error(f"{path}: expected a directory, remove link or file")
    return True


def absolute(name, *, folder=True):
    """Resolve a literal path, rejecting links before applying '..'."""
    path = Path(name)
    base = Path(path.anchor) if path.is_absolute() else Path.cwd()
    parts = path.parts[bool(path.anchor):]
    for i, part in enumerate(parts):
        if part == "..":
            base = base.parent
            continue
        base /= part
        if base in (Path("/tmp"), Path("/var"), Path("/etc")):
            base = base.resolve()
        if folder or i < len(parts) - 1:
            directory(base)
        elif base.is_symlink():
            raise Error(f"{base}: use the original, not a symlink")
    return base


def regular(path, *, single=False):
    """Reject non-files and, for replacements, files with other names."""
    entry = info(path)
    if entry is None:
        return False
    if not stat.S_ISREG(entry.st_mode) or single and entry.st_nlink != 1:
        raise Error(f"{path}: move unsafe or linked file aside")
    return True


def vacant(path):
    if info(path) is not None:
        raise Error(f"{path}: occupied, move it aside or choose another path")


def replace(changes):
    """Stage all bytes before replacing any destination."""
    staged = {}
    try:
        for path, data in changes.items():
            with NamedTemporaryFile(dir=path.parent, delete=False) as f:
                staged[path] = Path(f.name)
                f.write(data)
        for path, temp in staged.items():
            os.replace(temp, path)
    finally:
        for temp in staged.values():
            temp.unlink(missing_ok=True)
