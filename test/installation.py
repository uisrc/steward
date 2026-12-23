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


"""Build a wheel and check local installations with pip or uv."""

import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from zipfile import ZipFile

from test_environments import PYTHON, SOURCE, Workspace, snapshot


def copy_source(target):
    target.mkdir(parents=True, exist_ok=True)
    for name in ("mod", "bin", "doc", "test"):
        shutil.copytree(SOURCE / name, target / name,
                        ignore=shutil.ignore_patterns("_build", "__pycache__",
                                                      "*.egg-info"))
    for name in ("pyproject.toml", "README.md", "AGENTS.md", "LICENSE",
                 "MANIFEST.in", ".steward.toml"):
        shutil.copy(SOURCE / name, target / name)


class Build(Workspace):
    def test_release(self):
        copy_source(self.root)
        self.git("init", "-q", "--template=", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-qm", "Software")
        self.git("tag", "-a", "v1.2.3", "-m", "Release")
        dist = self.base / "dist"
        build = ("from setuptools.build_meta import build_wheel, build_sdist; "
                 "build_wheel('../dist'); build_sdist('../dist')")
        self.command(sys.executable, "-B", "-c", build, env=os.environ)
        wheel, = dist.glob("*.whl")
        with tarfile.open(dist / "steward-1.2.3.tar.gz") as pkg:
            info = pkg.extractfile("steward-1.2.3/PKG-INFO").read()
            self.assertIn(b"Version: 1.2.3\n", info)
            pkg.extractall(self.base, filter="data")

        source = self.base / "steward-1.2.3"
        rebuild = ("from setuptools.build_meta import build_wheel; "
                   "build_wheel('../rebuilt')")
        self.command(sys.executable, "-B", "-c", rebuild, cwd=source,
                     env=dict(os.environ, PATH=str(self.base)))
        rebuilt, = (self.base / "rebuilt").glob("*.whl")
        self.assertEqual(rebuilt.name, wheel.name)
        for path in (wheel, rebuilt):
            with ZipFile(path) as pkg:
                meta = pkg.read("steward-1.2.3.dist-info/METADATA")
                self.assertIn(b"Version: 1.2.3\n", meta)

        env = self.base / "env"
        self.command(*PYTHON, "-m", "venv", env)
        self.command(env / "bin/python", "-I", "-m", "pip", "install",
                     "--no-index", "--no-deps", rebuilt)
        self.assertEqual(self.command(env / "bin/steward", "--version"),
                         "steward 1.2.3")
        actual = self.command(sys.executable, "-I", "-S", "bin/steward",
                              "--version")
        self.assertEqual(actual, "steward 1.2.3")
        self.assertEqual(self.git("diff", "--name-only"), "")

    def test_wheel_resources(self):
        copy_source(self.root)
        build = "from setuptools.build_meta import build_wheel; build_wheel('dist')"
        self.command(sys.executable, "-W", "error:Package 'steward.data' is absent",
                     "-c", build, env=os.environ)
        wheel, = (self.root / "dist").glob("*.whl")
        with ZipFile(wheel) as archive:
            for name in ("agents.md", "guide.md", "dashboard.html"):
                path = f"steward/data/{name}"
                self.assertEqual(archive.read(path), (SOURCE / "mod" / path).read_bytes())


class Installations(Workspace):
    def setUp(self):
        super().setUp()
        path = os.environ.get("STEWARD_TEST_WHEEL")
        self.assertTrue(path, "Set STEWARD_TEST_WHEEL to the wheel under test")
        self.wheel = Path(path).resolve(strict=True)
        self.env.update(PATH=os.pathsep.join((str(Path(sys.executable).parent), os.defpath)),
                        PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1",
                        PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1",
                        UV_NO_CONFIG="1", UV_OFFLINE="1", UV_NO_CACHE="1",
                        UV_PYTHON_DOWNLOADS="never")

    def exercise(self, nested):
        folder = self.root / ".venv" if nested else self.root
        python = folder / "bin/python"
        installed = folder / "bin/steward"
        # The host supplies setuptools for offline editable builds.
        if self.uv:
            self.command(self.uv, "venv", "--no-project", "--system-site-packages",
                         "--python", sys.executable, folder)
            install = [self.uv, "pip", "install", "--python", python]
        else:
            self.command(*PYTHON, "-m", "venv", "--system-site-packages", folder)
            install = [python, "-I", "-B", "-m", "pip", "install", "--no-cache-dir"]
        install += ["--no-index", "--no-deps", "--no-build-isolation"]
        self.assertFalse(installed.exists())
        activation = folder / "bin/activate"
        before = activation.read_bytes()
        rules = self.root / ".gitignore"
        ignore = "/pro/steward/\n/.venv/\n/bin/\n/lib/\n/lib64\n/include/\n/pyvenv.cfg\n/CACHEDIR.TAG\n"
        rules.write_text(ignore)
        marker = self.root / ".steward.toml"
        marker.write_text('id = "lab"\nchildren_path = "pro"\n')
        self.git("init", "-q", "--template=", "-b", "main")
        self.git("add", ".gitignore", ".steward.toml")
        self.git("commit", "-qm", "Record workspace")
        index = self.git("ls-files", "--stage")
        child = self.root / "pro/steward"
        wheel_version = self.wheel.name.split("-")[1]
        target = self.root / "mod"
        self.command(*install, "--target", target, self.wheel)
        actual = self.command(python, "-S", "-m", "steward", "--version",
                              env=dict(self.env, PYTHONPATH=str(target)))
        self.assertEqual(actual, f"steward {wheel_version}")

        self.command(*install, self.wheel)
        module = [python, "-I", "-B", "-m", "steward"]
        origin = [python, "-I", "-B", "-c", "import steward; print(steward.__file__)"]
        self.assertTrue(Path(self.command(*origin)).is_relative_to(folder))
        self.assertEqual(self.command(installed, "--version"),
                         f"steward {wheel_version}")
        fixed = self.command(installed, "guide")
        self.assertEqual(fixed, self.command(*module, "guide"))
        self.command(installed, "build")
        self.assertEqual(self.command(*module, "html"),
                         (self.root / "index.html").read_text().strip())
        self.assertFalse(child.exists())
        self.assertEqual(self.git("ls-files", "--stage"), index)

        marker.write_text(marker.read_text() + "[children.steward]\n")
        self.git("commit", "-qam", "Declare independent software")
        index = self.git("ls-files", "--stage")
        status = subprocess.run([installed, "status"], cwd=self.root, env=self.env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn("pro/steward absent checkout", status.stdout)
        self.assertIn("Warning: absent pro/steward", status.stderr)
        self.command(installed, "build")

        copy_source(child)
        self.git("init", "-q", "--template=", "-b", "main", cwd=child)
        self.git("add", ".steward.toml", "mod/steward/data/guide.md", cwd=child)
        self.git("commit", "-qm", "Software", cwd=child)
        launcher = child / "bin/steward"
        source_bin = snapshot(child / "bin")
        guide = child / "mod/steward/data/guide.md"
        self.assertEqual(fixed, guide.read_text().strip())
        guide.write_text("checkout only\n")
        self.assertEqual(self.command(launcher, "guide"), "checkout only")
        self.assertEqual(self.command(installed, "guide"), fixed)
        self.git("commit", "-qam", "Customize the guide", cwd=child)
        clean = self.command(launcher, "--version")
        self.assertFalse(clean.endswith(".dirty"))
        self.command(*install, "-e", "./pro/steward")
        self.assertTrue(Path(self.command(*origin)).is_relative_to(child / "mod"))
        self.assertEqual(self.command(installed, "--version"), clean)
        self.assertEqual(self.command(*module, "--version"), clean)
        guide.write_text("changed after install\n")
        version = clean + ".dirty"
        self.assertEqual(self.command(launcher, "--version"), version)
        self.assertEqual(self.command(installed, "--version"), version)
        self.assertEqual(self.command(*module, "--version"), version)
        self.assertEqual(self.command(installed, "guide"), "changed after install")
        self.assertEqual(self.command(*module, "guide"), "changed after install")
        self.assertEqual(self.command(launcher, "guide"), "changed after install")
        self.command(installed, "build")
        self.assertIn(" steward |", self.command(installed, "list", "--all"))
        self.assertEqual(snapshot(child / "bin"), source_bin)
        self.assertEqual(activation.read_bytes(), before)
        self.assertEqual(rules.read_text(), ignore)
        self.assertEqual(self.git("ls-files", "--stage"), index)

    def test_shared_install(self):
        self.exercise(False)

    def test_nested_install(self):
        self.exercise(True)
