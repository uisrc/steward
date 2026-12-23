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
import shutil
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from . import handoff
from .core import Records, local
from .files import Error, absolute, directory, info, regular, vacant
from .history import git
from .marker import MARKER, identifier, marker, slug
from .ownership import attachment_owner, check_owner, reserved, same_slot
from .review import Unknown, resource
from .sources import clone, remote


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
    if args.agents:
        vacant(path / "AGENTS.md")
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
    if args.agents:
        outputs[path / "AGENTS.md"] = resource("agents.md").encode()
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
    elif remote(source):
        return "clone", None
    elif identifier(source):
        return "idea", None
    raise Error(f"{source}: use Markdown, a directory, Git URL or new ID")


def attachment(path, source, owner):
    folder = path / "research" / "handoff"
    check_owner(folder, owner)
    dest = folder / source.name
    vacant(dest)
    return dest


def hand_over(path, source, owner):
    dest = attachment(path, source, owner)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, dest.open("xb") as dst:
        shutil.copyfileobj(src, dst)


def check_ids(path, existing, data=None):
    projects = Records()
    projects.discover(path, data=data)
    for ident in projects.ids.keys() & existing.keys():
        raise Error(f"{path}: duplicate ID {ident} at {existing[ident]}")


def check_slot(base, ident, slots):
    if not identifier(ident):
        raise Error("Choose a valid project --id")
    dest = base / ident
    if any(same_slot(dest, slot) for slot in slots):
        raise Error(f"{dest}: reserved checkout, use sync or restore it")
    vacant(dest)
    return dest


def declaration(scope, dest, source):
    path = dest.relative_to(scope.repo or scope.path)
    print(f"[children.{dest.name}]")
    if source:
        print("git =", json.dumps(source, ensure_ascii=False))
    print(f"Ignore /{path}/ in the owning repository.")


#==============================================================================
def add(scope, args):
    scope.require_active(scope.paths)
    kind, source = kind_of(args.source)
    mode = "Apply" if args.apply else "Preview"
    if args.to is not None:
        if kind != "Markdown":
            raise Error("Attach only a Markdown file with --to")
        target = scope.local_records().ids.get(args.to)
        if not target:
            raise Unknown(f"Unknown ID {args.to}. Check steward status")
        owner = attachment_owner(scope, target)
        dest = attachment(target, source, owner)
        print(f"{mode} attach {kind} {source} to {args.to} at {dest}")
        if args.apply:
            hand_over(target, source, owner)
        return

    base = scope.path / local(scope.path)["children_path"]
    slots = reserved(scope, base, scope.repo)
    title = args.source.rstrip("/").split("/")[-1].split(":")[-1]
    suggestion = None
    existing = None
    if source:
        if kind == "Markdown":
            title = source.stem
            suggestion = handoff.read(source)
        else:
            title = source.name
            existing = local(source)
    title = title.removesuffix(".git")
    suggestion = existing or suggestion or dict(
        id=args.source if kind == "idea" else slug(title),
        title=title, status="idea")
    ident = args.id if args.id is not None else suggestion["id"]
    dest = check_slot(base, ident, slots)
    if existing and existing["id"] != ident:
        raise Error(f"{source}: --id must match the existing marker")
    workspace = Records()
    workspace.discover(scope.paths[-1])
    ids = workspace.ids
    if scope.path not in workspace.rows:
        ids.update(scope.local_records().ids)
    if ident in ids:
        raise Error(f"{dest}: duplicate ID {ident} at {ids[ident]}")
    if kind in ("folder", "repository"):
        if scope.path.is_relative_to(source):
            raise Error(f"{source}: cannot copy into its own subtree")
        validate_copy(source)
        proposed = existing or dict(id=ident, children_path=".")
        check_ids(source, ids, data=proposed)
    suggestion["id"] = ident
    if not existing:
        encode(suggestion, dest / MARKER)
    print(f"{mode} add {kind} {args.source} as {ident} at {dest}")
    if kind in ("repository", "clone"):
        declaration(scope, dest, args.source if kind == "clone" else None)
    if not args.apply:
        return

    with TemporaryDirectory(prefix=".steward-", dir=scope.path) as temp:
        staged = Path(temp) / "project"
        if kind == "clone":
            clone(args.source, staged)
        elif kind in ("folder", "repository"):
            shutil.copytree(source, staged, symlinks=True)
        else:
            staged.mkdir()
        validate_copy(staged)
        data = local(staged)
        if data:
            ident = data["id"]
            dest = check_slot(base, ident, slots)
            if args.id is not None and args.id != ident:
                raise Error(f"{dest}: --id must match the cloned marker")
        else:
            (staged / MARKER).write_bytes(encode(suggestion, staged / MARKER))
        if kind == "Markdown":
            hand_over(staged, source, scope.repo)
        check_ids(staged, ids)
        check_slot(base, ident, reserved(scope, base, scope.repo))
        base.mkdir(exist_ok=True)
        staged.rename(dest)
    print("Created", dest)
    if kind == "clone" and ident != suggestion["id"]:
        declaration(scope, dest, args.source)
