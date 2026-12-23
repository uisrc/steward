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


"""Exercise the source launcher in a software repository of its own."""

import shutil
import sys
from pathlib import Path
from unittest.mock import patch

from fixture import Case, write


class Versions(Case):
    def setUp(self):
        super().setUp()
        self.lab.mkdir()
        self.source = self.base / "software"
        root = Path(__file__).resolve().parents[1]
        shutil.copytree(root / "mod/steward", self.source / "mod/steward")
        launcher = self.source / "bin/steward"
        launcher.parent.mkdir()
        shutil.copy(root / "bin/steward", launcher)
        self.launch = [sys.executable, "-I", "-S", launcher]

    def check(self, expected):
        self.assertEqual(self.cli("--version"), f"steward {expected}\n")

    def test_source(self):
        self.repo(self.source)
        self.repo(self.lab)
        self.commit(self.source)
        first = self.git_id()
        self.env["GIT_DIR"] = str(self.lab / ".git")
        self.env["GIT_WORK_TREE"] = str(self.lab)
        self.check("0+untagged." + first)
        self.env.pop("GIT_DIR")
        self.env.pop("GIT_WORK_TREE")
        self.git(self.source, "tag", "-a", "v0.1.0", "-m", "Release")
        self.check("0.1.0")
        write(self.source / "scratch", "untracked")
        self.check("0.1.0")
        tracked = self.source / "bin/steward"
        for i in range(3):
            write(tracked, tracked.read_text() + "# A change\n")
            if i == 0:
                self.check("0.1.0+dirty")
                self.git(self.source, "add", "bin/steward")
                self.check("0.1.0+dirty")
            self.commit(self.source)
        self.git(self.source, "tag", "article")
        self.git(self.source, "tag", "v1.0.0rc1")
        self.git(self.source, "switch", "--detach")
        expected = "0.1.0+3." + self.git_id()
        self.check(expected)
        write(tracked, tracked.read_text() + "# Another change\n")
        self.check(expected + ".dirty")

    def git_id(self):
        node = self.git(self.source, "rev-parse", "--short=8", "HEAD")
        while node.isdigit() and node.startswith("0"):
            node = self.git(self.source, "rev-parse",
                            f"--short={len(node)+1}", "HEAD")
        return node

    def test_archive(self):
        self.repo(self.base)
        self.commit(self.base)
        self.git(self.base, "tag", "v9.9.9")
        self.check("0+unknown")
        write(self.source / "PKG-INFO", "Name: steward\nVersion: 1.2.3\n")
        self.env["PATH"] = str(self.lab)
        self.check("1.2.3")

    def test_abbreviation(self):
        self.use_package()
        from steward._version import describe

        replies = ["v0.1.0-3-g8b7e2e20-dirty", "v0.1.0-3-g00123456",
                   "v0.1.0-3-g00123456a"]
        with patch("subprocess.check_output", side_effect=replies):
            self.assertEqual(describe(self.source), "0.1.0+3.8b7e2e20.dirty")
            self.assertEqual(describe(self.source), "0.1.0+3.00123456a")
