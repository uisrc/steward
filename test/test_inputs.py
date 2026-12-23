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


from fixture import Case, MARKER


class Inputs(Case):
    def test_marker(self):
        self.use_package()
        from steward.files import Error
        from steward.marker import marker

        path = self.lab / MARKER
        data = marker(b'id = "dust"', path)
        self.assertEqual(data, dict(id="dust", title="dust", status="idea",
                                    children_path=".", publish=True))
        row = marker(b'id="x"\nupdated=2024-02-29\nstatus="lab"', path)
        self.assertEqual(row["status"], "unknown")
        self.assertEqual(row["updated"], "2024-02-29")
        for raw in (b"\xff", b"id=", b'id="Bad"', b'id="x"\npublish=0',
                    b'id="x"\nchildren_path="a/b"', b'id="x"\nupdated="bad"'):
            with self.subTest(raw=raw), self.assertRaisesRegex(Error, MARKER):
                marker(raw, path)

    def test_references(self):
        self.use_package()
        from steward.files import Error
        from steward.marker import marker

        record = b'id="dust"\n'
        for entry in (b'children.solver.branch="-x"', b'relations.uses=["?"]',
                      b'archive.old={title="Run",url="https://me@host"}',
                      b'preservation.status="fine"'):
            with self.subTest(entry=entry), self.assertRaises(Error):
                marker(record + entry, self.lab)
        raw = record + b'children.solver.branch="runs/new"\nrelations.uses=["x"]'
        self.assertEqual(marker(raw, self.lab)["relations"]["uses"], ["x"])

    def test_init(self):
        self.cli("init", "Dust cloud", "--workspace", cwd=self.base)
        project = self.base / "Dust cloud"
        marker = project / MARKER
        original = marker.read_bytes()
        self.assertIn(b'id = "dust-cloud"', original)
        self.assertIn(b'children_path = "pro"', original)
        self.cli("init", cwd=project, code=1)
        self.assertEqual(marker.read_bytes(), original)
        self.cli("init", "bad", "--id", "#", cwd=self.base, code=1)
        self.assertFalse((self.base / "bad").exists())
        link = self.base / "link"
        link.symlink_to(project)
        self.cli("init", link / "child", cwd=self.base, code=1)
        self.assertFalse((project / "child").exists())

    def test_launcher(self):
        import sys
        from pathlib import Path

        exe = Path(__file__).resolve().parents[1] / "bin/steward"
        link = self.base / "run"
        link.symlink_to(exe)
        self.launch = [sys.executable, "-I", "-S", link]
        self.cli("init", "trial", cwd=self.base)
        self.assertTrue((self.base / "trial" / MARKER).is_file())
        self.cli("init", "trial", cwd=self.base, code=1)

    def test_scan(self):
        self.cli("init", "sample", cwd=self.base)
        (self.base / "notes.md").write_text("Idea")
        (self.base / "alias").symlink_to(self.base / "sample")
        output = self.cli("scan", self.base, cwd=self.base)
        self.assertIn("project sample", output)
        self.assertIn("Markdown", output)
        self.assertNotIn("alias", output)

    def test_copy_candidates(self):
        self.use_package()
        from steward.files import Error
        from steward.intake import kind_of, validate_copy

        self.repo(self.lab)
        self.assertEqual(kind_of(self.lab), ("repository", self.lab))
        (self.lab / "file").write_text("measurement")
        (self.lab / "alias").symlink_to("file")
        validate_copy(self.lab)
        (self.lab / "external").symlink_to(self.base)
        with self.assertRaises(Error):
            validate_copy(self.lab)
        (self.lab / "external").unlink()
        self.repo(self.lab / "nested")
        with self.assertRaises(Error):
            validate_copy(self.lab)

    def test_project_guide_is_independent(self):
        from pathlib import Path

        source = Path(__file__).resolve().parents[1]
        guide = self.cli("guide", "--agents", cwd=self.base)
        self.assertNotEqual(guide, (source / "AGENTS.md").read_text())
        self.cli("init", "--agents", cwd=self.base)
        self.assertEqual((self.base / "AGENTS.md").read_text(), guide)
