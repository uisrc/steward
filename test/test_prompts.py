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


"""The guide travels with the package. The agent owns the request history."""

from fixture import Case, MARKER


class Prompts(Case):
    def test_guides_work_without_a_project(self):
        guide = self.cli("guide", cwd=self.base)
        agents = self.cli("guide", "--agents", cwd=self.base)
        self.assertNotEqual(guide, agents)
        self.assertEqual(list(self.base.iterdir()), [])
        for text in (guide, agents):
            for name in (MARKER, "steward status", "PROMPT.md", "RESULT.md"):
                self.assertIn(name, text)
        self.assertIn('id = "dust"', guide)
        self.assertIn("steward guide --agents", guide)

    def test_guide_example(self):
        self.cli("init", "dust", "--agents", cwd=self.base)
        dust = self.base / "dust"
        self.assertIn("dust draft", self.cli("status", cwd=dust))
        self.repo(dust)
        self.commit(dust)
        self.assertEqual(self.ids("list", "--all", cwd=dust), ["dust"])
        self.assertIn("dust", self.cli("show", "dust", cwd=dust))
        self.assertIn("dust", self.cli("review", "--all", cwd=dust))

    def test_same_guide_for_ordinary_and_attempt_projects(self):
        guide = self.cli("guide", "--agents", cwd=self.base)
        for name in ("PROMPT.md", "RESULT.md"):
            self.assertIn(name, guide)
        for name, options in (("ordinary", []), ("run", ["--attempt"])):
            self.cli("init", name, "--agents", *options, cwd=self.base)
            folder = self.base / name
            self.assertEqual({p.name for p in folder.iterdir()},
                             {MARKER, "AGENTS.md"})
            self.assertEqual((folder / "AGENTS.md").read_text(), guide)

    def test_supplied_assignment_survives_init_and_publication(self):
        self.repo(self.lab)
        prompt = self.lab / "PROMPT.md"
        original = b"Compare all grids.\r\n\r\nPrivateInput159"
        prompt.write_bytes(original)
        self.cli("init", "--attempt", "--agents")
        self.assertEqual(prompt.read_bytes(), original)
        self.commit(self.lab)
        with prompt.open("ab") as stream:
            stream.write(b"\nCorrection486")
        before = prompt.read_bytes()
        self.cli("build")
        self.assertEqual(prompt.read_bytes(), before)
        for text in (self.cli("review", "--all"), self.cli("html"),
                     (self.lab / "README.md").read_text(),
                     (self.lab / "index.html").read_text()):
            self.assertNotIn("PrivateInput159", text)
            self.assertNotIn("Correction486", text)
        self.assertFalse((self.lab / "RESULT.md").exists())
