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


"""Run the source launcher from outside the checkout."""

import os
import sys
from pathlib import Path

from fixture import Case, write


class Launcher(Case):
    def setUp(self):
        super().setUp()
        self.script = Path(__file__).resolve().parents[1] / "bin/steward"
        self.core()

    def test_isolated_checkout(self):
        cases = [("guide",), ("guide", "--agents"), ("html",), ("list", "--all")]
        expected = [self.cli(*args) for args in cases]
        self.launch = [sys.executable, "-I", "-S", self.script]
        self.assertEqual([self.cli(*args) for args in cases], expected)
        self.cli("show", "missing", code=2)
        self.cli("status", cwd=self.base, code=1)

    def test_executable_selects_source(self):
        self.assertTrue(os.access(self.script, os.X_OK))
        self.env["PATH"] = os.pathsep.join((str(Path(sys.executable).parent),
                                           os.environ["PATH"]))
        self.env["PYTHONPATH"] = str(self.base)
        write(self.base / "steward.py", "raise RuntimeError('wrong import')")
        link = self.base / "run steward"
        link.symlink_to(self.script)
        self.launch = [link]
        self.assertIn(self.r, self.cli("show", "lab"))
