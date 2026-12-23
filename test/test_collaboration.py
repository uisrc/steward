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


from fixture import Case, MARKER, dashboard, write


class Collaboration(Case):
    def test_portfolio(self):
        self.portfolio()
        out = self.cli("status")
        self.assertEqual(out.count(self.r), 4)
        for oid in (self.s, self.p):
            self.assertIn(oid, out)
        self.assertEqual(self.ids("list"), ["lab", "flow", "solver"])
        self.assertEqual(self.ids("list", "--all"),
                         ["lab", "flow", "a", "b", "solver"])
        text = self.cli("review", "flow")
        for line in ("up to 2", "Path: pro/flow/", self.r, "Uses: @solver"):
            self.assertIn(line, text)
        self.assertTrue(self.cli("show", "ck").startswith("# ck"))
        self.cli("review", "ck", code=2)
        write(self.lab / "README.md", "my notes")
        self.cli("build")
        self.assertTrue((self.lab / "INDEX.md").exists())
        page = self.lab / "index.html"
        data = dashboard(page.read_text())
        self.assertEqual(data["profile"]["profile"], "CK")
        self.assertEqual(len(data["rows"]), 5)
        write(self.solver / MARKER, 'id="solver"\nfinding="changed"')
        self.cli("build")
        self.assertEqual(dashboard(page.read_text()), data)
        after = self.commit(self.solver)
        self.assertIn(after, self.cli("show", "solver"))
        self.assertIn(self.r, self.cli("show", "lab"))

    def test_missing_and_broken(self):
        self.portfolio()
        self.cli("build")
        page = self.lab / "index.html"
        old = page.read_bytes()
        self.git(self.solver, "branch", "-m", "other")
        self.cli("build", code=1)
        self.assertIn("paper", self.err)
        self.assertIn("unverified", self.cli("status", code=1))
        self.assertEqual(page.read_bytes(), old)
        self.solver.rename(self.base / "saved")
        self.assertIn("pro/solver absent", self.cli("status"))
        self.assertIn("pro/solver", self.err)
        self.assertNotIn("solver", self.cli("html"))
        self.solver.mkdir()
        self.cli("list", code=1)

    def test_layout(self):
        self.portfolio()
        self.git(self.solver, "switch", "-c", "trial")
        write(self.solver / "etc/local.toml", 'branch="trial"')
        trial = self.commit(self.solver)
        root = self.lab / MARKER
        write(root, root.read_text().replace('"pro"', '"sets"'))
        for stage in (False, True):
            if stage:
                self.git(self.lab, "add", MARKER)
            for cwd in (self.solver, self.lab):
                self.assertIn(self.s, self.cli("show", "solver", cwd=cwd,
                                               active=self.lab))
            out = self.cli("config", "--show-origin", cwd=self.solver)
            self.assertIn("children.solver", out)
            self.assertIn(trial, self.cli("--head", "show", "solver",
                                          cwd=self.solver))
        self.commit(self.lab)
        self.assertIn(trial, self.cli("show", "solver", cwd=self.solver))
        self.assertEqual(self.ids("list", "--all"), ["lab"])
        self.cli("build", cwd=self.solver, active=self.lab, code=1)

    def test_detached_and_prefs(self):
        self.portfolio()
        self.git(self.lab, "switch", "-c", "trial")
        write(self.flow / "etc/config.toml", "review_limit=4")
        trial = self.commit(self.lab)
        self.git(self.lab, "switch", "--detach")
        write(self.lab / "etc/local.toml", "review_limit=5")
        self.assertIn("up to 5", self.cli("review", "a", cwd=self.a))
        for opts in (["--head"], ["--branch", "trial"]):
            data = dashboard(self.cli(*opts, "html"))
            self.assertEqual(data["profile"]["revision"], self.p)
            self.assertEqual(data["rows"][1]["revision"], trial)
            self.assertEqual(data["rows"][-1]["revision"], self.s)

    def test_archives_and_profiles(self):
        self.portfolio()
        write(self.solver / MARKER, 'id="solver"\npublish=false')
        self.commit(self.solver)
        write(self.profile / MARKER, '''id="ck"
[archive.retired]
title="Old"
url="https://example.invalid/"
''')
        self.commit(self.profile)
        write(self.flow / "profile" / MARKER, 'id="internal"')
        write(self.lab / MARKER, (self.lab / MARKER).read_text() + '''
[archive.solver]
title="Hidden"
url="https://example.invalid/"
''')
        self.commit(self.lab)
        page = self.cli("html")
        for term in ("solver", "retired", "internal"):
            self.assertNotIn(term, page)
        self.assertIn("retired", self.cli("html", cwd=self.profile))
        write(self.profile / MARKER, 'id="ck"\ninitials=7')
        self.commit(self.profile)
        self.cli("build", code=1)

    def test_external_worktree(self):
        self.portfolio()
        target = self.base / "external trial"
        self.git(self.solver, "worktree", "add", "--detach", target, self.s)
        index = self.solver / ".git/index"
        original = index.read_bytes()
        self.assertIn(self.s, self.cli("show", "solver", cwd=target,
                                       active=self.lab))
        self.assertIn("up to 2", self.cli("review", cwd=target))
        self.assertIn(str(target), self.cli("work", "--list", cwd=target))
        self.assertIn("detached", self.cli("work", "--list", cwd=target))
        self.assertEqual(original, index.read_bytes())
        (target / MARKER).unlink()
        self.cli("build", cwd=target, active=self.solver, code=1)
        self.assertFalse((self.solver / "index.html").exists())

    def test_active_translation(self):
        self.core()
        target = self.base / "copy with spaces"
        self.git(self.lab, "worktree", "add", "--detach", target)
        here = target / "pro/flow/a"
        self.cli("build", cwd=here, active=self.flow)
        self.assertTrue((here / "index.html").is_file())
        self.assertFalse((self.a / "index.html").exists())
        self.cli("list", cwd=target, active=self.flow, code=1)
        self.assertIn(str(target), self.cli("work", "--list", cwd=self.flow))

    def test_missing_parent_marker_and_branch(self):
        self.portfolio()
        (self.lab / MARKER).unlink()
        self.assertIn(self.s, self.cli("show", "solver", cwd=self.solver))
        self.git(self.lab, "branch", "-m", "bad")
        out = self.cli("status", cwd=self.solver, code=1)
        self.assertIn("unverified", out)
        self.assertIn("main", self.err)
        self.assertIn(str(self.lab), self.err)

    def test_direct_broken_checkout(self):
        self.portfolio()
        (self.solver / ".git").rename(self.base / "saved.git")
        self.cli("status", cwd=self.solver, code=1)
        self.assertIn("paper", self.err)
        self.cli("build", cwd=self.solver, code=1)
        self.assertFalse((self.solver / "index.html").exists())

    def test_shared_conflict(self):
        self.core()
        file = self.lab / MARKER
        write(file, file.read_text() + "[children.flow]\n")
        self.commit(self.lab)
        self.cli("build", code=1)
        self.cli("build", cwd=self.flow, code=1)

    def test_nested_profile_stays_out(self):
        self.portfolio()
        write(self.profile / "notes" / MARKER, 'id="private-notes"')
        self.commit(self.profile)
        write(self.flow / "profile" / MARKER, '''id="worker"
[defaults]
review_limit=7
''')
        write(self.flow / "steward" / MARKER, '''id="software"
[defaults]
review_limit=6
''')
        self.commit(self.lab)
        self.assertIn("up to 7", self.cli("review", "a", cwd=self.a))
        page = dashboard(self.cli("html"))
        self.assertNotIn("private-notes", str(page))
        self.assertNotIn("worker", str(page))
        self.assertIn("software", str(page))
        self.assertIn("worker", self.cli("show", "worker", cwd=self.flow))
