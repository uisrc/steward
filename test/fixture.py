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

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MARKER = ".steward.toml"
LAB = '''id = "lab"
title = "Accretion studies"
status = "active"
children_path = "pro"
'''
FLOW = '''id = "flow"
title = "Flux through the horizon"
updated = 2026-12-22
status = "waiting"
question = "Does the measured flux converge?"
finding = "The two estimates disagree at the coarsest resolution."
next = "Repeat both runs at half the spacing."
evidence = "See research/flux.md and its table of run IDs."

[relations]
uses = ["solver"]
'''


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(text, encoding="utf-8")


def dashboard(page):
    script = r'<script type="application/json" id="data">(.*?)</script>'
    return json.loads(re.search(script, page, re.S)[1])


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.lab = self.base / "lab"
        self.flow = self.lab / "pro/flow"
        self.a = self.flow / "a"
        self.solver = self.lab / "pro/solver"
        self.profile = self.lab / "pro/profile"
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
            self.env.pop("PYTHONPATH", None)
            self.launch = [os.environ["STEWARD_TEST_COMMAND"]]
        else:
            self.env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1]
                                         / "mod")

    def git(self, path, *args):
        result = subprocess.run(["git", "-c", "core.hooksPath=/dev/null",
                                 *args], cwd=path, env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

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

    def ids(self, *args, **kwargs):
        out = self.cli(*args, **kwargs)
        return [line.split(" | ")[0].split()[-1] for line in out.splitlines()]

    def commit(self, path):
        self.git(path, "add", "-A")
        self.git(path, "commit", "-qm", "Record a measurement")
        return self.git(path, "rev-parse", "HEAD")

    def repo(self, path, branch="main"):
        path.mkdir(exist_ok=True, parents=True)
        self.git(path, "init", "-q", "-b", branch)

    def core(self):
        self.repo(self.lab)
        write(self.lab / MARKER, LAB)
        write(self.flow / MARKER, FLOW)
        for child in ("a", "b"):
            write(self.flow / child / MARKER, f'id = "{child}"\n')
        self.r = self.commit(self.lab)

    def portfolio(self):
        self.core()
        write(self.lab / MARKER, LAB + '''
[children.solver]
branch = "paper"
[children.profile]
''')
        write(self.lab / ".gitignore", "/pro/solver/\n/pro/profile/\n")
        self.r = self.commit(self.lab)
        self.repo(self.solver, "paper")
        write(self.solver / MARKER, 'id="solver"\nstatus="active"\n')
        self.s = self.commit(self.solver)
        self.repo(self.profile)
        write(self.profile / MARKER, '''id="ck"
initials="CK"
[defaults]
review_limit=2
''')
        self.p = self.commit(self.profile)

    def use_package(self):
        if "STEWARD_TEST_COMMAND" not in os.environ:
            package = Path(__file__).resolve().parents[1] / "mod"
            sys.path.insert(0, str(package))
            self.addCleanup(sys.path.pop, 0)
