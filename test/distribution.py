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


"""Check both entry points in a fresh installation outside the source."""

from importlib.metadata import version
import os
import subprocess
import sys
from pathlib import Path

from fixture import Case, dashboard


class Distribution(Case):
    def test_entry_points(self):
        import steward
        self.assertTrue(Path(steward.__file__).is_relative_to(sys.prefix))
        self.assertIn("STEWARD_TEST_COMMAND", os.environ)
        console = self.launch

        def module(*args):
            return subprocess.check_output(
                [sys.executable, "-I", "-m", "steward", *args],
                cwd=self.lab, env=self.env, text=True)

        self.cli("init", "lab", "--agents", cwd=self.base)
        expected = version("steward")
        self.assertEqual(steward.__version__, expected)
        self.assertEqual(self.cli("--version"), f"steward {expected}\n")
        self.assertEqual(module("--version"), self.cli("--version"))

        self.assertEqual(self.cli("--help"), module("--help"))
        self.assertEqual(self.cli("guide"), module("guide"))
        self.assertEqual((self.lab / "AGENTS.md").read_text(),
                         module("guide", "--agents"))
        self.cli("build", code=1)
        self.repo(self.lab)
        self.commit(self.lab)
        self.cli("build")
        self.assertEqual((self.lab / "README.md").read_text(), module())
        page = (self.lab / "index.html").read_text()
        self.assertEqual(page, module("html"))
        self.assertEqual(dashboard(page)["rows"][0]["id"], "lab")
        self.cli("show", "missing", code=2)
        executable = Path(console[0]).resolve()
        self.assertTrue(executable.is_relative_to(Path(sys.prefix).resolve()))
