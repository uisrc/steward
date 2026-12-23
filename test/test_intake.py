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


import tomllib

from fixture import Case, MARKER


class Intake(Case):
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
