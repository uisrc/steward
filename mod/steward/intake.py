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


"""Preview and stage new projects without modifying the source."""

import json
import os
import stat
from pathlib import Path

from . import handoff
from .core import local
from .files import Error, absolute, directory, info, regular, vacant
from .history import git
from .marker import MARKER, identifier, marker, slug


def encode(data, path):
    lines = [f"{k} = {json.dumps(v, ensure_ascii=False)}"
             for k, v in data.items()]
    raw = ("\n".join(lines) + "\n").encode()
    marker(raw, path)
    return raw


def init(args):
    path = absolute(args.path)
    target = path / MARKER
    vacant(target)
    data = dict(id=slug(path.name), title=path.name, status="idea")
    if args.from_state:
        note = path / "research" / "STATE.md"
        directory(note.parent)
        data = handoff.read(note)
        if not data:
            raise Error(f"{note}: provide a marked review section")
    if args.id is not None:
        data["id"] = args.id
    if not identifier(data["id"]):
        raise Error(f"{target}: specify a valid --id")
    layout = args.children_path
    if layout is None:
        layout = args.preset
    if layout != ".":
        data["children_path"] = layout
    outputs = {target: encode(data, target)}
    path.mkdir(parents=True, exist_ok=True)
    for file, raw in outputs.items():
        with file.open("xb") as f:
            f.write(raw)
        print("Created", file)


def scan(source):
    path = absolute(source)
    for entry in sorted(path.iterdir()):
        if entry.name.startswith(".") or entry.is_symlink():
            continue
        if entry.is_dir():
            if (entry / ".git").is_file() or (entry / MARKER).is_symlink():
                continue
            data = local(entry)
            kind = "repository" if (entry / ".git").is_dir() else "folder"
            if data:
                kind = "project " + data["id"]
        elif entry.is_file() and entry.suffix.lower() == ".md":
            kind = "Markdown"
        else:
            continue
        print(kind, entry)


#==============================================================================
def validate_copy(path):
    """Disallow nested repositories and links escaping the staged tree."""
    for parent, folders, files in os.walk(path, onerror=fail):
        for item in folders + files:
            file = Path(parent) / item
            if item == ".git" and (file.parent != path or not directory(file)):
                raise Error(f"{file}: use a standalone repository")
            mode = file.lstat().st_mode
            if stat.S_ISLNK(mode):
                if (file.readlink().is_absolute()
                        or not file.resolve(strict=True).is_relative_to(path)):
                    raise Error(f"{file}: remove external link")
            elif not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise Error(f"{file}: cannot copy a special file")
    dot = path / ".git"
    if directory(dot):
        for private in ("worktrees", "commondir", "objects/info/alternates"):
            if info(dot / private) is not None:
                raise Error(f"{dot / private}: use a standalone repository")
        if git(path, "config", "--local", "--get", "core.worktree",
               optional=True) is not None:
            raise Error(f"{path}: remove external Git worktree configuration")
        if git(path, "rev-parse", "--is-inside-work-tree").strip() != b"true":
            raise Error(f"{path}: use a standalone checkout")


def fail(error):
    raise error


def kind_of(source):
    path = Path(source)
    if info(path) is not None:
        path = absolute(source, folder=False)
        if path.is_dir():
            kind = "repository" if directory(path / ".git") else "folder"
            return kind, path
        if regular(path) and path.suffix.lower() == ".md":
            return "Markdown", path
    elif identifier(source):
        return "idea", None
    raise Error(f"{source}: use Markdown, a directory or new ID")
