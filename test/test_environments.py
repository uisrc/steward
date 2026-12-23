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


"""Exercise the source launcher in plain, shared and nested workspaces."""

import os
import shutil
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

PYTHON = [sys.executable, "-I", "-S", "-B"]
SOURCE = Path(__file__).resolve().parents[1]
MARKER = ".steward.toml"
LAUNCHER = SOURCE / "bin/steward"


def snapshot(root):
    """Include names, modes, bytes and link targets, without following links."""
    state = {}
    for path in root.rglob("*"):
        name = path.relative_to(root)
        if ".git" in name.parts:
            continue
        if path.is_symlink():
            value = os.readlink(path)
        elif path.is_file():
            value = sha256(path.read_bytes()).hexdigest()
        else:
            value = None
        state[str(name)] = path.lstat().st_mode, value
    return state


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="steward-env-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "Radio lab"
        self.root.mkdir()
        self.env = dict(HOME=str(self.base), TMPDIR=str(self.base), LANG="C",
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="file")
        self.uv = None
        if os.environ.get("STEWARD_TEST_UV") == "1":
            self.uv = shutil.which("uv")
            self.assertIsNotNone(self.uv, "uv was requested but is unavailable")

    def command(self, *args, cwd=None, env=None, code=0):
        proc = subprocess.run(args, cwd=cwd or self.root, env=env or self.env,
                              capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL)
        self.assertEqual(proc.returncode, code, (args, proc.stdout, proc.stderr))
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stdout.strip()

    def git(self, *args, cwd=None):
        return self.command("git", "-c", "core.hooksPath=/dev/null",
                            "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                            *args, cwd=cwd)


class Environments(Workspace):
    def setUp(self):
        super().setUp()
        # Keep package managers and installed copies off the command's PATH.
        self.tools = self.base / "tools"
        self.tools.mkdir()
        for name in ("git", "uname", "dirname", "basename"):
            (self.tools / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(self.tools)
        self.git("init", "-q", "--template=", "-b", "main")

    def cli(self, *args, **kw):
        return self.command(*PYTHON, LAUNCHER, *args, **kw)

    def initialize(self):
        before = snapshot(self.root)
        self.cli("init", "--id", "lab", "--agents")
        self.assertIn("lab draft", self.cli("status"))
        after = snapshot(self.root)
        for name in (MARKER, "AGENTS.md"):
            after.pop(name)
        self.assertEqual(after, before)

    def create_env(self, folder):
        # Only the external creator may change activation and ignore files.
        if self.uv:
            self.command(self.uv, "venv", "--no-project", "--allow-existing",
                         "--offline", "--no-config", "--no-cache", "--no-python-downloads",
                         "--python", sys.executable, folder)
        else:
            self.command(*PYTHON, "-m", "venv", "--without-pip", folder)
        self.assertTrue((folder / "pyvenv.cfg").is_file())
        self.assertTrue((folder / "bin/activate").is_file())
        for name in ("pip", "pip3", "uv", "steward"):
            self.assertFalse((folder / "bin" / name).exists())

    def activate(self, folder):
        # Source only the real script generated inside this disposable fixture.
        values = self.command("/bin/bash", "--noprofile", "--norc", "-ec",
                              '. "$1"; printf "%s\\n" "$VIRTUAL_ENV" "$PATH"',
                              "activate", folder / "bin/activate").splitlines()
        self.assertEqual(values, [str(folder), f"{folder}/bin:{self.tools}"])
        return dict(self.env, VIRTUAL_ENV=values[0], PATH=values[1])

    def publish(self, env):
        status = self.cli("status", env=env)
        self.assertEqual([line.split()[1] for line in status.splitlines()[2:]],
                         ["lab", "trial"])
        listing = self.cli("list", "--all", env=env)
        ids = [line.split(" | ")[0].split()[-1] for line in listing.splitlines()]
        self.assertEqual(ids, ["lab", "trial"])
        review = self.cli("review", "--all", env=env)
        revision = self.git("rev-parse", "HEAD")
        self.assertIn(revision, review)
        for name in ids:
            self.assertIn(self.cli("show", name, env=env), review)
        self.cli("build", env=env)
        views = [(self.root / n).read_bytes() for n in ("README.md", "index.html")]
        self.assertIn(revision.encode(), views[1])
        return status, listing, review, views

    def exercise(self, nested, project_first):
        folder = self.root / ".venv" if nested else self.root
        rules = self.root / ".gitignore"
        rules.write_text("scratch/\n")
        if project_first:
            self.initialize()
            self.assertFalse((self.root / "bin").exists())
        self.create_env(folder)
        if not project_first:
            self.initialize()

        # Observe manager policy separately, then supply the fixture owner's rules.
        ignored = self.git("ls-files", "--others", "--ignored", "--exclude-standard",
                           "--", MARKER, "AGENTS.md").splitlines()
        if nested:
            self.assertEqual(ignored, [])
            self.assertEqual(rules.read_text(), "scratch/\n")
            rules.write_text("scratch/\n/.venv/\n")
        else:
            rules.write_text("scratch/\n/bin/\n/lib/\n/lib64\n/include/\n"
                             "/pyvenv.cfg\n/CACHEDIR.TAG\n")
        self.assertEqual(self.git("ls-files", "--others", "--exclude-standard",
                                  "--", MARKER, "AGENTS.md").splitlines(),
                         [MARKER, "AGENTS.md"])
        before = snapshot(self.root)
        self.cli("init", "trial")
        self.git("add", "--", MARKER, "AGENTS.md", "trial/" + MARKER, ".gitignore")
        self.git("commit", "-qm", "Two projects")
        index = self.git("ls-files", "--stage")
        baseline = self.publish(self.env)
        active = self.activate(folder)
        # Require a fresh build in both states, not a read of stale copies.
        for name in ("README.md", "index.html"):
            (self.root / name).unlink()
        self.assertEqual(self.publish(active), baseline)
        self.assertEqual(self.cli("status", cwd=folder / "bin", env=active), baseline[0])

        self.cli("init", "other", cwd=self.base)
        other = self.base / "other"
        self.assertIn("other draft", self.cli("status", cwd=other, env=active))
        self.cli("status", cwd=self.base, env=active, code=1)
        scoped = dict(active, STEWARD_ROOT=str(self.root))
        self.assertEqual(self.cli("status", cwd=self.base, env=scoped), baseline[0])
        self.assertIn("other draft", self.cli("--root", other, "status",
                                             cwd=self.base, env=scoped))
        self.assertEqual(self.git("ls-files", "--stage"), index)
        after = snapshot(self.root)
        for name in ("trial", "trial/" + MARKER, "README.md", "index.html"):
            after.pop(name)
        self.assertEqual(after, before)

    def test_plain(self):
        self.cli("init", "--id", "lab")
        self.assertIn("lab draft", self.cli("status"))
        self.assertEqual(set(snapshot(self.root)), {MARKER})

    def test_shared_project_first(self):
        self.exercise(nested=False, project_first=True)

    def test_shared_environment_first(self):
        self.exercise(nested=False, project_first=False)

    def test_nested_project_first(self):
        self.exercise(nested=True, project_first=True)

    def test_nested_environment_first(self):
        self.exercise(nested=True, project_first=False)

    def test_source(self):
        self.assertTrue(os.access(LAUNCHER, os.X_OK))
        for name in ("review.py", "bundle.py", "activate", "bin/activate"):
            self.assertFalse(os.path.lexists(SOURCE / name))
        (self.tools / "python3").symlink_to(sys.executable)
        link = self.tools / "steward"
        link.symlink_to(LAUNCHER)
        self.command(link, "init", "--id", "lab", "--agents")
        self.assertEqual(self.command(LAUNCHER, "status"), self.cli("status"))
        self.assertEqual((self.root / "AGENTS.md").read_text().strip(),
                         self.cli("guide", "--agents"))
        self.command(link, "status", cwd=self.base, code=1)
        self.git("add", ".steward.toml")
        self.git("commit", "-qm", "First question")
        self.command(link, "show", "unknown", code=2)
        self.assertEqual(self.command(link, "html"), self.cli("html"))
        self.assertFalse((self.root / "bin").exists())
