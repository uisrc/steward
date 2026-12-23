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


"""Dispatch both entry points through the same argument parser."""

import argparse
import sys

from . import intake, review
from .core import Scope
from .files import Error
from .history import list_worktrees

PREVIEWS = ("status", "show", "list", "review", "html")


class Parser(argparse.ArgumentParser):
    def __init__(self, **options):
        super().__init__(allow_abbrev=False, **options)

    @property
    def version(self):
        from . import __version__
        return f"%(prog)s {__version__}"


def parse(argv):
    parser = Parser(prog="steward",
                    description="Review local projects and committed results. "
                    "Omit the command for a Markdown overview.")
    parser.add_argument("--version", action="version")
    parser.add_argument("--root", metavar="PATH")
    parser.add_argument("--refresh", metavar="PATH")
    previews = parser.add_mutually_exclusive_group()
    previews.add_argument("--head", action="store_true")
    previews.add_argument("--branch", metavar="NAME")
    commands = parser.add_subparsers(dest="command")
    init = commands.add_parser("init", help="create one project marker")
    init.add_argument("path", nargs="?", default=".")
    init.add_argument("--id")
    init.add_argument("--agents", action="store_true")
    init.add_argument("--from-state", action="store_true")
    init.add_argument("--children-path")
    group = init.add_mutually_exclusive_group()
    presets = ("idea", "attempt", "paper", "workspace", "program", "software")
    for flag in presets:
        layout = "." if flag in ("idea", "attempt", "paper") else "pro"
        group.add_argument("--" + flag, action="store_const", dest="preset",
                           default=".", const=layout)
    guide = commands.add_parser("guide", help="print a workflow guide")
    guide.add_argument("--agents", action="store_true",
                       help="print the reusable AGENTS.md template")
    scan = commands.add_parser("scan", help="inspect one directory")
    scan.add_argument("path")
    add = commands.add_parser("add", help="preview or import a project")
    add.add_argument("source")
    target = add.add_mutually_exclusive_group()
    target.add_argument("--to", metavar="ID")
    target.add_argument("--id")
    add.add_argument("--apply", action="store_true")
    commands.add_parser("status", help="compare working and committed markers")
    work = commands.add_parser("work", help="inspect Git worktrees")
    mode = work.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--remove", metavar="TASK")
    mode.add_argument("task", nargs="?")
    commands.add_parser("lock", help="pin independent child revisions")
    sync = commands.add_parser("sync", help="restore missing checkouts")
    sync.add_argument("names", nargs="*")
    sync.add_argument("--locked", action="store_true")
    sync.add_argument("--apply", action="store_true")
    mac = commands.add_parser("macos", help="preview or simulate a schedule")
    mac.add_argument("action", choices=("preview", "install", "status",
                                         "hooks", "uninstall", "tick"))
    mac.add_argument("path", nargs="?", default=".")
    mac.add_argument("--min-seconds", type=int)
    mac.add_argument("--daily-at")
    cfg = commands.add_parser("config", help="inspect settings and layout")
    cfg.add_argument("--show-origin", action="store_true")
    show = commands.add_parser("show", help="print one committed summary")
    show.add_argument("id")
    for name, help_text in (("list", "list projects in traversal order"),
                            ("html", "print the offline dashboard"),
                            ("review", "prepare a decision request")):
        sub = commands.add_parser(name, help=help_text)
        filters = sub.add_mutually_exclusive_group()
        if name == "review":
            filters.add_argument("id", nargs="?")
        for key in ("all", "active", "archive"):
            filters.add_argument("--" + key, action="store_const",
                                 dest="group", const=key)
    commands.add_parser("build", help="update managed views in the scope")
    args = parser.parse_args(argv)
    if args.refresh is not None:
        if args.root is not None or args.command:
            parser.error("--refresh PATH takes no command or --root")
        args.root, args.command = args.refresh, "build"
    literal = ("init", "guide", "scan", "macos")
    if args.root is not None and args.command in literal:
        parser.error(f"--root is not used by {args.command}")
    if args.command not in PREVIEWS and (args.head or args.branch is not None):
        parser.error("use previews with status, show, list, review or html")
    if args.command == "macos":
        override = args.min_seconds is not None or args.daily_at is not None
        if override and args.action not in ("preview", "install"):
            parser.error("set a schedule only for preview or install")
        args.root = args.path
    if args.branch == "":
        parser.error("supply a branch name")
    return args


def run(args):
    cmd = args.command
    if cmd == "init":
        return intake.init(args)
    if cmd == "scan":
        return intake.scan(args.path)
    if cmd == "guide":
        text = review.resource("agents.md" if args.agents else "guide.md")
        return print(text, end="")
    scope = Scope(args)
    if cmd == "macos":
        from .macos import manage
        return manage(scope, args)
    if cmd == "add":
        return intake.add(scope, args)
    if cmd == "status":
        return scope.status()
    if cmd == "work":
        if args.list:
            scope.require_active(scope.paths)
            return list_worktrees(scope.repo)
        from .work import manage
        task = args.remove if args.remove is not None else args.task
        return manage(scope, task, remove=args.remove is not None)
    if cmd == "lock":
        from .checkpoint import lock
        return lock(scope)
    if cmd == "sync":
        from .sync import sync
        return sync(scope, args)
    if cmd == "config":
        return scope.describe(args.show_origin)
    rows, profile = review.public(scope.publication(), scope.path)
    instruction = review.prompt(scope.settings["review_limit"])
    if cmd == "list":
        for row in review.select(rows, args.group):
            print(row["date"] or "undated", row["status"], row["id"],
                  "|", row["title"])
    elif cmd == "show":
        if profile:
            rows.append(profile)
        print(review.select(rows, ident=args.id)[0]["body"])
    elif cmd == "review":
        print(review.review(review.select(rows, args.group, args.id),
                            instruction))
    elif cmd == "html":
        selected = review.select(rows, args.group or "all")
        print(review.dashboard(selected, profile, instruction), end="")
    elif cmd == "build":
        review.build(scope.path, rows, profile, instruction)
    else:
        print(review.markdown(rows), end="")


def main(argv=None):
    args = parse(argv)
    try:
        run(args)
    except review.Unknown as e:
        print(f"steward: {e}", file=sys.stderr)
        return 2
    except (Error, OSError, UnicodeError) as e:
        print(f"steward: {e}", file=sys.stderr)
        return 1
    return 0
