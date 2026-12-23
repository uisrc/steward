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


"""Run the examples readers see, using local repositories and a test identity."""

from pathlib import Path
import re

from fixture import Case, MARKER, write

ROOT = Path(__file__).resolve().parents[1]


def examples(page, language):
    """Unpack complete blocks so a new example cannot silently go untested."""
    text = (ROOT / "doc" / f"{page}.md").read_text(encoding="utf-8")
    return re.findall(rf"^```{language}\n(.*?)^```$", text, re.M | re.S)


class Manual(Case):
    def test_marker_and_handoff(self):
        minimum, = examples("spec", "toml")
        note, = examples("spec", "md")
        self.repo(self.lab)
        write(self.lab / MARKER, minimum)
        self.assertIn("dust draft", self.cli("status"))
        source = self.base / "note.md"
        write(source, note)
        self.cli("add", source)
        target = self.lab / "flow"
        self.assertFalse(target.exists())
        self.cli("add", source, "--apply")
        copy = target / "research/handoff/note.md"
        self.assertEqual(copy.read_bytes(), source.read_bytes())
        self.commit(self.lab)
        body = self.cli("show", "flow")
        self.assertIn("Finding: Two estimates disagree.", body)
        self.assertNotIn("Detailed notes", body)
