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


"""Distinguish physical destinations from the project selected for a view."""

from unittest.mock import patch

from fixture import Case, FLOW, LAB, MARKER, dashboard, write


class Boundaries(Case):
    def source(self, key):
        path = self.base / key
        self.repo(path)
        write(path / MARKER, f'id="{key}"\nfinding="Incoming record"\n')
        self.commit(path)
        return path

    def test_draft_on_container(self):
        self.core()
        source = self.source("solver")
        container = self.lab / "pro"
        write(container / MARKER, 'id="draft"')
        write(self.lab / MARKER, LAB + "[children.solver]\n")
        self.cli("add", source, cwd=container, active=container, code=1)
        self.commit(self.lab)
        write(self.lab / MARKER, LAB)
        self.git(self.lab, "add", MARKER)
        for flags in ([], ["--apply"]):
            self.cli("--root", container, "add", source, *flags, code=1)
            self.assertIn("reserved", self.err)
        self.assertFalse(self.solver.exists())
        self.assertNotIn("Incoming record", self.cli("html"))
        self.cli("add", "sibling", "--apply", cwd=container)
        self.assertTrue((container / "sibling" / MARKER).is_file())

    def test_case_comparison(self):
        self.core()
        write(self.lab / MARKER, LAB + "[children.Solver]\n")
        self.commit(self.lab)
        probe = self.lab / "pro/Flow"
        aliases = probe.exists() and probe.samefile(self.flow)
        for flags in ([], ["--apply"]):
            self.cli("add", "solver", *flags, code=int(aliases))
        self.assertEqual(self.solver.exists(), not aliases)
        self.assertFalse((self.lab / "pro/Solver").exists())

    def test_clone_rechecks_container(self):
        self.core()
        self.use_package()
        from steward import cli

        def change_owner(source, stage):
            write(stage / MARKER, 'id="new"')
            self.repo(self.lab / "pro")

        with patch("steward.intake.clone", change_owner):
            code = cli.main(["--root", str(self.lab), "add",
                             "https://example.invalid/new.git", "--apply"])
        self.assertEqual(code, 1)
        self.assertFalse((self.lab / "pro/new").exists())
        self.assertFalse(list(self.lab.glob(".steward-*")))

    def test_sync_checks_all_routes_before_first_clone(self):
        self.core()
        first = self.source("early")
        later = self.source("late")
        write(self.lab / MARKER, LAB + f'[children.early]\ngit="{first}"')
        write(self.flow / MARKER, f'id="flow"\n[children.late]\ngit="{later}"')
        self.commit(self.lab)
        # Mount a linked checkout with identical marker bytes over a shared child.
        other = self.flow.rename(self.base / "other")
        self.repo(other)
        self.commit(other)
        self.git(other, "worktree", "add", "--detach", self.flow)
        for flags in ([], ["--apply"]):
            self.cli("sync", *flags, code=1)
            self.assertIn(str(self.flow), self.err)
        self.assertFalse((self.flow / "late").exists())
        self.assertFalse((self.lab / "pro/early").exists())
        self.cli("sync", "early", "--apply")
        self.assertTrue((self.lab / "pro/early" / MARKER).exists())

    def test_unmarked_container(self):
        self.core()
        source = self.source("solver")
        write(self.lab / MARKER, LAB + f'[children.solver]\ngit="{source}"')
        self.commit(self.lab)
        self.repo(self.lab / "pro")
        self.commit(self.lab / "pro")
        for cmd in (("sync",), ("add", "draft")):
            for flags in ([], ["--apply"]):
                self.cli(*cmd, *flags, code=1)
                self.assertIn(str(self.lab / "pro"), self.err)
        self.assertFalse(self.solver.exists())
        self.assertFalse((self.lab / "pro/draft").exists())

    def test_restore_rechecks_destination(self):
        self.core()
        source = self.source("solver")
        write(self.lab / MARKER, LAB + f'[children.solver]\ngit="{source}"')
        self.commit(self.lab)
        self.use_package()
        from steward import cli
        from steward.sources import clone

        def change_owner(*args):
            clone(*args)
            self.repo(self.lab / "pro")

        with patch("steward.sync.clone", change_owner):
            code = cli.main(["--root", str(self.lab), "sync", "--apply"])
        self.assertEqual(code, 1)
        self.assertFalse(self.solver.exists())
        self.assertFalse(list(self.lab.glob(".sync-*")))

    def test_work_rollback(self):
        self.core()
        write(self.lab / ".gitignore", "!/work/\n!/work/**\n")
        self.commit(self.lab)
        path = self.lab / ".git/info/exclude"
        refs = self.git(self.lab, "show-ref")
        for saved in (None, b"# user's rule without newline"):
            if saved is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(saved)
            self.cli("work", "try", code=1)
            self.assertIn("ignore", self.err)
            self.assertEqual(path.read_bytes() if path.exists() else None, saved)
            self.assertEqual(self.git(self.lab, "show-ref"), refs)
            self.assertFalse((self.lab / "work").exists())

    def test_unrelated_outer_branch(self):
        self.repo(self.lab, branch="misc")
        write(self.lab / "notes", "Unrelated repository")
        self.commit(self.lab)
        child = self.lab / "one/two/child"
        self.repo(child)
        write(child / MARKER, 'id="inner"')
        rev = self.commit(child)
        self.assertIn(rev, self.cli("show", "inner", cwd=child))
        self.cli("build", cwd=child)
        self.assertTrue((child / "index.html").exists())

    def test_parent_marker_only_in_head(self):
        self.portfolio()
        self.git(self.lab, "rm", MARKER)
        write(self.lab / "etc/local.toml", 'branch="absent"')
        self.cli("build", cwd=self.solver, code=1)
        self.assertIn("absent", self.err)
        self.assertFalse((self.solver / "index.html").exists())

    def test_archive_owners_before_targets(self):
        self.core()
        url = "https://example.invalid/results"
        archive = f'[archive.a]\ntitle="Trial"\nurl="{url}"\n'
        write(self.lab / MARKER, LAB + archive)
        write(self.flow / MARKER, 'id="flow"\n' + archive)
        self.commit(self.lab)
        self.cli("build")
        page = self.lab / "index.html"
        previous = page.read_bytes()
        write(self.flow / MARKER, 'id="flow"\n' + archive.replace(url, url + "2"))
        self.commit(self.lab)
        self.cli("build", code=1)
        self.assertIn("archive.a", self.err)
        self.assertEqual(page.read_bytes(), previous)
        write(self.flow / MARKER, 'id="flow"\npublish=false\n' +
              archive.replace(url, url + "2"))
        self.commit(self.lab)
        data = dashboard(self.cli("html"))
        self.assertEqual([r["id"] for r in data["rows"]], ["lab"])

    def test_handoff_requires_declared_repository(self):
        self.portfolio()
        note = self.base / "observation.md"
        write(note, "A new observation")
        self.cli("add", note, "--to", "solver", "--apply")
        copy = self.solver / "research/handoff/observation.md"
        self.assertEqual(copy.read_bytes(), note.read_bytes())
        self.repo(self.flow)
        self.commit(self.flow)
        for flags in ([], ["--apply"]):
            self.cli("add", note, "--to", "flow", *flags, code=1)
            self.assertIn(str(self.flow), self.err)
        self.assertFalse((self.flow / "research").exists())

    def test_remove_after_work_area_changes_owner(self):
        self.core()
        self.cli("work", "review")
        area = self.lab / "work"
        self.repo(area)
        self.cli("work", "--remove", "review", code=1)
        self.assertTrue((area / "lab/review/.git").is_file())
        self.assertIn("review", self.cli("work", "--list"))

    def test_explicit_alias_cannot_hide_committed_parent(self):
        self.core()
        alias = self.lab / "pro/FLOW"
        write(self.flow / MARKER, 'id="flow"\n[children.dish]\n')
        self.commit(self.lab)
        write(self.flow / MARKER, FLOW)
        if not alias.exists():
            write(alias / MARKER, 'id="separate"')
            self.cli("--root", alias, "add", "dish", "--apply")
            self.assertTrue((alias / "dish" / MARKER).is_file())
        else:
            self.cli("--root", alias, "add", "dish", "--apply", code=1)
        self.assertFalse((self.flow / "dish").exists())
