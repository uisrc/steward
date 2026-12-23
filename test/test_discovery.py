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


from fixture import Case, MARKER, write


class Discovery(Case):
    def test_config_file(self):
        self.use_package()
        from steward.files import Error
        from steward.marker import config

        file = self.lab / "etc/local.toml"
        self.assertEqual(config(file), {})
        for setting in ("unexpected=2", "min_seconds=-1", 'daily_at="25:00"',
                        "review_limit=true", 'branch="HEAD"'):
            write(file, setting)
            with self.subTest(setting=setting), self.assertRaises(Error):
                config(file)
        write(file, 'review_limit=2\ndaily_at="08:00"')
        self.assertEqual(config(file)["review_limit"], 2)

    def test_snapshot(self):
        self.use_package()
        from steward.history import History, MissingRef

        self.core()
        history = History()
        before = history.tree(self.lab, "main")
        write(self.flow / MARKER, 'id="revised"')
        self.commit(self.lab)
        self.assertIs(before, history.tree(self.lab, "main"))
        self.assertEqual(before.read(self.flow)["id"], "flow")
        after = History().tree(self.lab, "main")
        self.assertEqual(after.read(self.flow)["id"], "revised")
        with self.assertRaises(MissingRef):
            history.tree(self.lab, "absent")

    def test_local_tree(self):
        self.use_package()
        from steward.core import Records, locate
        from steward.files import Error

        self.core()
        path, boundary = locate(self.lab)
        self.assertIsNone(boundary)
        write(self.lab / "other" / MARKER, 'id="unrelated"')
        records = Records()
        records.discover(path)
        self.assertEqual(list(records.ids), ["lab", "flow", "a", "b"])
        self.assertEqual(records.rows[self.a].parent, "flow")
        write(self.a / MARKER, 'id="lab"')
        with self.assertRaisesRegex(Error, "Duplicate ID"):
            Records().discover(path)

    def test_working_paths(self):
        self.use_package()
        from steward.ancestry import working_paths
        from steward.core import local, preferences

        self.core()
        paths = working_paths(self.a, local, None)
        self.assertEqual(paths, [self.a, self.flow, self.lab])
        write(self.lab / "etc/config.toml", "review_limit=4")
        file = self.flow / "etc/local.toml"
        write(file, "review_limit=2")
        _, settings, origins = preferences(paths)
        self.assertEqual(settings["review_limit"], 2)
        self.assertEqual(origins["review_limit"], file)

    def test_worktree_origin(self):
        self.use_package()
        from steward.history import original

        self.core()
        target = self.base / "second"
        self.git(self.lab, "worktree", "add", "--detach", target)
        self.assertEqual(original(target), self.lab)

    def test_enrollment(self):
        self.use_package()
        from steward.ancestry import Enrollment
        from steward.history import History

        self.portfolio()
        history = History()
        enrolled = Enrollment(history, self.solver)
        self.assertEqual(enrolled.branch, "paper")
        tree = history.tree(self.solver, enrolled.branch)
        self.assertEqual(enrolled.paths(self.solver, tree),
                         [self.solver, self.lab])
        write(self.lab / MARKER, 'id="lab"')
        self.assertEqual(Enrollment(History(), self.solver).branch, "paper")

    def test_config_origin(self):
        self.portfolio()
        output = self.cli("config", "--show-origin", cwd=self.solver)
        self.assertIn("branch = paper", output)
        self.assertIn(str(self.profile / MARKER), output)
        self.assertIn("review_limit = 2", output)
        self.cli("--root", self.lab, "scan", ".", code=2)

    def test_publication(self):
        self.use_package()
        from steward.core import Records
        from steward.history import History

        self.portfolio()
        history = History()
        tree = history.tree(self.lab, "main")
        write(self.flow / MARKER, 'id="edited"')
        records = Records()
        records.visit(self.lab, tree, "main", history)
        rows = records.rows
        self.assertEqual(rows[self.flow].tree.revision, self.r)
        self.assertEqual(rows[self.solver].tree.revision, self.s)
        self.assertEqual(rows[self.profile].tree.revision, self.p)
        self.assertEqual(rows[self.flow].id, "flow")

    def test_status(self):
        self.cli("init", self.lab, cwd=self.base)
        self.assertIn("lab draft", self.cli("status"))
        self.repo(self.lab)
        first = self.commit(self.lab)
        write(self.lab / MARKER, 'id="lab"')
        result = self.cli("status")
        self.assertIn(first + " local changes", result)
        self.assertIn("unverified", self.cli("--branch", "none", "status",
                                             code=1))

    def test_selection(self):
        self.core()
        self.assertEqual(self.ids("list", "--all"), ["lab", "flow", "a", "b"])
        self.assertEqual(self.ids("list", "--active"), ["lab"])
        self.assertIn(self.r, self.cli("show", "flow"))
        self.cli("show", "absent", code=2)
        write(self.flow / MARKER, 'id="flow"\npublish=false')
        self.commit(self.lab)
        self.assertEqual(self.ids("list", "--all"), ["lab"])

    def test_review(self):
        self.portfolio()
        review = self.cli("review", "flow")
        self.assertIn("up to 2", review)
        self.assertIn(self.r, review)
        self.assertIn("Uses: @solver", review)
        self.assertNotIn(self.s, review)
        self.cli("review", "flow", "--all", code=2)

    def test_markdown(self):
        self.core()
        write(self.a / MARKER, 'id="a"\ntitle="<star> *sky*"')
        self.commit(self.lab)
        output = self.cli()
        self.assertIn("[a](index.html#a)", output)
        self.assertIn(r"&lt;star&gt; \*sky\*", output)
        self.assertFalse((self.lab / "README.md").exists())

    def test_review_preview(self):
        from fixture import dashboard

        self.portfolio()
        page = self.cli("html", "--active")
        self.assertIn('id="copy"', page)
        data = dashboard(page)
        preview = [data["prompt"], *(row["body"] for row in data["rows"])]
        self.assertEqual("\n\n---\n\n".join(preview),
                         self.cli("review", "--active").strip())

    def test_reservations(self):
        from argparse import Namespace

        self.use_package()
        from steward.core import Scope
        from steward.files import Error
        from steward.ownership import reserved

        self.portfolio()
        write(self.lab / MARKER, 'id="lab"\nchildren_path="pro"\n[children.next]')
        scope = Scope(Namespace(root=self.lab, head=False, branch=None))
        container = self.lab / "pro"
        self.assertEqual(reserved(scope, container, self.lab),
                         {self.profile, self.solver, container / "next"})
        self.repo(container)
        with self.assertRaisesRegex(Error, "Git boundary"):
            reserved(scope, container, self.lab)

    def test_temporary_exclusion(self):
        self.use_package()
        from steward.work import exclusion

        self.core()
        rules = self.lab / ".git/info/exclude"
        write(rules, "personal")
        area = self.lab / "work"
        dest = area / "lab/try"
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with exclusion(self.lab, area, dest):
                self.assertEqual(self.git(self.lab, "check-ignore", "work/lab/try/"),
                                 "work/lab/try/")
                raise RuntimeError("cancel")
        self.assertEqual(rules.read_text(), "personal")
