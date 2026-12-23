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


import shutil
import tomllib

from fixture import Case, LAB, MARKER, write

HANDOFF = '''
# aperture | Angular diameter
2026-12-22 · archived
Question: Which estimator?
Finding: The minimum
   is broad.
Next: Repeat fits.
Evidence: See results/log
Profile: CK
Related: @flow @lab
<!-- end review -->
Private tail
'''


class Intake(Case):
    def test_handoff(self):
        self.core()
        source = self.base / "note.md"
        raw = HANDOFF.replace("\n", "\r\n").encode()
        source.write_bytes(raw)
        target = self.flow / "aperture"
        preview = self.cli("add", source, cwd=self.flow)
        self.assertIn("Preview", preview)
        self.assertFalse(target.exists())
        self.cli("add", source, "--apply", cwd=self.flow)
        dest = target / "research/handoff/note.md"
        self.assertEqual(dest.read_bytes(), raw)
        data = tomllib.loads((target / MARKER).read_text())
        self.assertEqual(data["updated"], "2026-12-22")
        self.assertEqual(data["status"], "archived")
        self.assertEqual(data["finding"], "The minimum is broad.")
        self.assertEqual(data["relations"]["related"], ["flow", "lab"])
        self.assertNotIn("Private", str(data))
        self.cli("add", source, "--to", "aperture", "--apply", code=1)
        old = (self.flow / MARKER).read_bytes()
        self.cli("add", source, "--to", "flow", "--apply")
        self.assertEqual((self.flow / MARKER).read_bytes(), old)
        self.assertEqual((self.flow / "research/handoff/note.md").read_bytes(),
                         raw)
        self.commit(self.lab)
        self.assertNotIn("Private", self.cli("show", "aperture"))

    def test_guides_and_state(self):
        self.lab.mkdir()
        guide = self.cli("guide", "--agents")
        write(self.lab / "AGENTS.md", "keep")
        self.cli("init", "--agents", code=1)
        self.assertFalse((self.lab / MARKER).exists())
        (self.lab / "AGENTS.md").unlink()
        note = self.lab / "research/STATE.md"
        for bad in (HANDOFF.replace("archived", "unknown"),
                    HANDOFF.replace("Next:", "Question:"),
                    HANDOFF.replace("-12-", "-13-"), "# plain"):
            write(note, bad)
            self.cli("init", "--from-state", code=1)
        write(note, HANDOFF)
        self.cli("init", "--from-state", "--agents", "--workspace")
        self.assertEqual(note.read_text(), HANDOFF)
        self.assertEqual((self.lab / "AGENTS.md").read_text(), guide)
        self.assertIn("aperture", self.cli("status"))
        self.assertIn("pro", self.cli("config"))

    def test_new_project(self):
        self.core()
        self.assertIn(str(self.a / "c"), self.cli("add", "c", cwd=self.a))
        self.assertFalse((self.a / "c").exists())
        self.cli("add", "c", "--apply", cwd=self.a)
        self.assertIn("c draft", self.cli("status"))
        note = self.base / "A diagnostic.md"
        write(note, "# ignored | Raw contents")
        self.cli("add", note, "--apply")
        file = self.lab / "pro/a-diagnostic" / MARKER
        data = tomllib.loads(file.read_text())
        self.assertEqual(data, dict(id="a-diagnostic", status="idea",
                                    title="A diagnostic"))

    def test_reserved_membership(self):
        self.portfolio()
        shutil.rmtree(self.solver)
        other = self.base / "alternate"
        self.repo(other)
        write(other / MARKER, 'id="solver"')
        self.commit(other)
        write(self.lab / MARKER, LAB + "[children.future]\n")
        for src in ("solver", "future", other):
            for flags in ([], ["--apply"]):
                self.cli("add", src, *flags, code=1)
                self.assertIn("reserved", self.err)
        self.assertFalse(self.solver.exists())
        self.assertNotIn("solver", self.cli("html"))

    def test_repository(self):
        self.core()
        other = self.base / "alternate"
        self.repo(other)
        write(other / MARKER, 'id="other"')
        rev = self.commit(other)
        write(other / "result", "untracked")
        target = self.lab / "pro/other"
        self.cli("add", other, "--id", "wrong", code=1)
        out = self.cli("add", other, "--apply")
        self.assertIn("[children.other]", out)
        self.assertEqual(self.git(target, "rev-parse", "HEAD"), rev)
        self.assertEqual((target / "result").read_text(), "untracked")
        self.assertIn("other draft", self.cli("status"))
        self.assertNotIn("other", self.ids("list", "--all"))
        self.assertIn("project other", self.cli("scan", self.base))
        self.cli("add", "https://example.invalid/sample.git")
        self.assertFalse((self.lab / "pro/sample").exists())

    def test_unsafe_source(self):
        self.core()
        other = self.base / "other"
        other.mkdir()
        (other / "link").symlink_to(self.lab)
        self.cli("add", other, "--apply", code=1)
        self.assertFalse((self.lab / "pro/other").exists())
        (other / "link").unlink()
        self.repo(other / "nested")
        self.cli("add", other, code=1)

    def test_cloned_id_cannot_occupy_a_slot(self):
        from unittest.mock import patch
        self.use_package()
        from steward import cli
        from steward.sources import clone

        self.portfolio()
        original = self.base / "upstream"
        self.solver.rename(original)
        index = self.lab / ".git/index"
        before = index.read_bytes()

        def offline(source, dest):
            clone(str(original), dest)

        with patch("steward.intake.clone", offline):
            from contextlib import redirect_stderr, redirect_stdout
            from io import StringIO
            err = StringIO()
            with redirect_stderr(err), redirect_stdout(StringIO()):
                status = cli.main(["--root", str(self.lab), "add",
                                   "https://example.invalid/alias", "--apply"])
        self.assertEqual(status, 1)
        self.assertIn("reserved", err.getvalue())
        self.assertFalse(self.solver.exists())
        self.assertFalse((self.lab / "pro/alias").exists())
        self.assertEqual(index.read_bytes(), before)
        self.assertFalse(list(self.lab.glob(".steward-*")))

    def test_presets_and_literal_destinations(self):
        self.lab.mkdir()
        self.cli("init", "New work", "--attempt", "--workspace", code=2)
        self.cli("init", "Main", "--paper", "--children-path", "source")
        self.assertIn('children_path = "source"',
                      (self.lab / "Main" / MARKER).read_text())
        self.cli("--root", "Main", "scan", ".", code=2)
        self.cli("--branch", "trial", "init", "Bad", code=2)
        self.assertFalse((self.lab / "Bad").exists())
        for flag in ("idea", "attempt", "paper", "workspace",
                     "program", "software"):
            self.cli("init", flag, "--" + flag)
            data = tomllib.loads((self.lab / flag / MARKER).read_text())
            self.assertNotIn("type", data)
            self.assertEqual("children_path" in data,
                             flag in ("workspace", "program", "software"))
