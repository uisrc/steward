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


"""Exercise the installed CLI or the source package in disposable checkouts."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MARKER = ".steward.toml"


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.lab = self.base / "lab"
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GIT_", "STEWARD_"))}
        self.env.update(HOME=str(self.base), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_ALLOW_PROTOCOL="file",
                        GIT_AUTHOR_NAME="Tester", GIT_COMMITTER_NAME="Tester",
                        GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_EMAIL="test@example.invalid",
                        GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1")
        self.launch = [sys.executable, "-B", "-m", "steward"]
        if "STEWARD_TEST_COMMAND" in os.environ:
            self.launch = [os.environ["STEWARD_TEST_COMMAND"]]
        else:
            self.env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1]
                                         / "mod")

    def cli(self, *args, cwd=None, code=0, active=None):
        env = self.env.copy()
        if active:
            env["STEWARD_ROOT"] = str(active)
        run = subprocess.run([*self.launch, *args], cwd=cwd or self.lab,
                             env=env, text=True, capture_output=True)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode, code, (args, run.stdout, run.stderr))
        self.err = run.stderr
        return run.stdout


    def use_package(self):
        if "STEWARD_TEST_COMMAND" not in os.environ:
            package = Path(__file__).resolve().parents[1] / "mod"
            sys.path.insert(0, str(package))
            self.addCleanup(sys.path.pop, 0)
