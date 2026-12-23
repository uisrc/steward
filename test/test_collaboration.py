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

    def test_missing_parent_marker_and_branch(self):
        self.portfolio()
        (self.lab / MARKER).unlink()
        self.assertIn(self.s, self.cli("show", "solver", cwd=self.solver))
        self.git(self.lab, "branch", "-m", "bad")
        out = self.cli("status", cwd=self.solver, code=1)
        self.assertIn("unverified", out)
        self.assertIn("main", self.err)
        self.assertIn(str(self.lab), self.err)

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
