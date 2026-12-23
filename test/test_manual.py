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

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

from fixture import Case, MARKER, dashboard, write

ROOT = Path(__file__).resolve().parents[1]


def examples(page, language):
    """Unpack complete blocks so a new example cannot silently go untested."""
    text = (ROOT / "doc" / f"{page}.md").read_text(encoding="utf-8")
    return re.findall(rf"^```{language}\n(.*?)^```$", text, re.M | re.S)


class Manual(Case):
    def setUp(self):
        super().setUp()
        # The quick start puts bin/ on PATH. Never fall back to a user's CLI.
        tools = self.base / "tools"
        tools.mkdir()
        for name in ("git", "mkdir"):
            (tools / name).symlink_to(shutil.which(name))
        (tools / "python3").symlink_to(sys.executable)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        command = os.environ.get("STEWARD_TEST_COMMAND", ROOT / "bin/steward")
        (self.bin / "steward").symlink_to(command)
        self.env.update(PATH=f"{self.bin}:{tools}",
                        GIT_CEILING_DIRECTORIES=str(self.base),
                        GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.hooksPath",
                        GIT_CONFIG_VALUE_0=os.devnull)
        self.env.pop("PYTHONPATH", None)
        self.launch = [str(self.bin / "steward")]

    def shell(self, cwd, script, *, from_source=False):
        env = self.env.copy()
        if from_source:
            env["PATH"] = str(self.base / "tools")
        result = subprocess.run(["/bin/sh", "-ec", script], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0,
                         (script, result.stdout, result.stderr))
        return result.stdout

    def test_quick_start(self):
        guide, start, publish, check = examples("quickstart", "sh")
        question, = examples("quickstart", "toml")
        output = self.shell(self.base, guide, from_source=True)
        self.assertEqual(output.splitlines()[0],
                         self.cli("--version", cwd=self.base).strip())
        self.assertIn(MARKER, output)
        self.assertIn("flow draft", self.shell(self.base, start))
        flow = self.base / "flux-example/flow"
        marker = flow / MARKER
        write(marker, marker.read_text() + question)
        report = self.shell(flow, publish)
        rev = self.git(flow, "rev-parse", "HEAD")
        original = tomllib.loads(question)["question"]
        self.assertIn("idea flow |", report)
        self.assertIn(original, report)
        self.assertIn(rev, report)

        edit = "Which grids should we include?"
        write(marker, marker.read_text().replace(original, edit))
        self.git(flow, "add", MARKER)
        result = self.shell(flow, check)
        self.assertIn("local changes", result)
        self.assertIn(original, result)
        self.assertNotIn(edit, result)
        self.assertIn("index.html#flow", (flow / "README.md").read_text())
        row, = dashboard((flow / "index.html").read_text())["rows"]
        self.assertEqual((row["question"], row["revision"]), (original, rev))

        # The developer guide follows the same edit onto a trial branch.
        self.git(flow, "switch", "-c", "trial")
        self.git(flow, "commit", "-qm", "Revise the question")
        self.assertIn(edit, self.cli("--head", "show", "flow", cwd=flow))
        self.assertIn(original, self.cli("show", "flow", cwd=flow))

    def test_resume_and_compare(self):
        resume, review, start, compare, _, _, _ = examples("use", "sh")
        result, _, _ = examples("use", "toml")
        question, = examples("quickstart", "toml")
        prompt, = examples("design", "md")
        self.repo(self.flow)
        marker = self.flow / MARKER
        write(marker, 'id = "flow"\n' + question)
        self.commit(self.flow)
        self.assertIn(tomllib.loads(question)["question"],
                      self.shell(self.flow, resume))
        write(marker, marker.read_text() + 'status = "waiting"\n' + result)
        write(self.flow / "research/flux.md", "Compare runs A and B.\n")
        rev = self.commit(self.flow)
        request = self.shell(self.flow, review)
        self.assertIn(rev, request)
        for field in tomllib.loads(result).values():
            self.assertIn(field, request)

        self.shell(self.flow, start)
        guide = self.cli("guide", "--agents", cwd=self.flow)
        for name in ("a", "b"):
            path = self.flow / name
            self.assertEqual((path / "AGENTS.md").read_text(), guide)
            write(path / "PROMPT.md", prompt)
            write(path / "RESULT.md", "Private report\n")
            marker = path / MARKER
            write(marker, marker.read_text().replace('"idea"', '"done"'))
        self.commit(self.flow)
        report = self.shell(self.flow, compare)
        page = (self.flow / "index.html").read_text()
        rows = dashboard(page)["rows"]
        self.assertEqual([r["id"] for r in rows], ["flow", "flow-a", "flow-b"])
        self.assertEqual(self.ids("list", cwd=self.flow), ["flow"])
        for name in ("a", "b"):
            self.assertIn(f"# flow-{name} |", report)
            self.assertEqual((self.flow / name / "PROMPT.md").read_text(), prompt)
        for private in ("Private report", "Exclude the coarse grid"):
            self.assertNotIn(private, report + page)

    def test_share_solver(self):
        *_, lock, preview, restore = examples("use", "sh")
        _, relations, child = examples("use", "toml")
        self.repo(self.lab)
        self.repo(self.solver, "paper")
        write(self.solver / MARKER, 'id = "solver"\n')
        pin = self.commit(self.solver)
        child = child.replace("/path/to/solver", str(self.solver))
        write(self.lab / MARKER, 'id = "lab"\nchildren_path = "pro"\n' + child)
        write(self.lab / ".gitignore", "/pro/solver/\n")
        write(self.flow / MARKER, 'id = "flow"\n' + relations)
        self.commit(self.lab)
        self.assertIn("Uses: @solver", self.cli("show", "flow"))
        out = self.shell(self.lab, lock)
        self.assertIn(pin, out)
        self.assertIn("paper", out)
        pins = json.loads((self.lab / "steward.lock").read_text())["revisions"]
        self.assertEqual(pins, {"pro/solver": pin})
        self.commit(self.lab)
        self.git(self.lab, "tag", "article")

        write(self.solver / MARKER, 'id = "solver"\nstatus = "active"\n')
        self.assertNotEqual(self.commit(self.solver), pin)
        copy = self.base / "copy"
        self.git(self.base, "clone", "-q", "-b", "article", self.lab, copy)
        dest = copy / "pro/solver"
        self.assertIn(pin, self.shell(copy, preview))
        self.assertFalse(dest.exists())
        self.shell(copy, restore)
        self.assertEqual(self.git(dest, "rev-parse", "HEAD"), pin)
        self.assertEqual(self.git(copy, "status", "--porcelain"), "")

    def test_marker_and_handoff(self):
        minimum, _, _, _ = examples("spec", "toml")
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

    def test_attempt_records(self):
        start, = examples("spec", "sh")
        _, attempt, _, _ = examples("spec", "toml")
        self.shell(self.base, start)
        parent = self.base / "flux"
        self.repo(parent)
        self.assertIn("flux-02 draft", self.cli("status", cwd=parent))
        path = parent / "pro/attempt-01"
        self.assertEqual(tomllib.loads((path / MARKER).read_text())["id"],
                         tomllib.loads(attempt)["id"])
        write(path / MARKER, attempt)
        write(path / "RESULT.md", "Private measurements\n")
        self.commit(parent)
        self.assertNotIn("flux-01", self.cli("review", cwd=parent))
        review = self.cli("review", "--all", cwd=parent)
        self.assertIn(tomllib.loads(attempt)["finding"], review)
        self.assertIn("Evidence: RESULT.md", review)
        self.assertNotIn("Private measurements", review)
        self.assertNotIn("model-a", review)

    def test_portfolio(self):
        _, _, lab, flow = examples("spec", "toml")
        signature, _, expected = examples("spec", "text")
        self.portfolio()
        write(self.lab / MARKER, lab)
        write(self.flow / MARKER, flow)
        write(self.lab / "README.md", "Lab notebook\n")
        revision = self.commit(self.lab)
        self.assertEqual(self.ids("list", "--all"),
                         ["lab", "flow", "a", "b", "solver"])
        self.assertEqual(self.cli("show", "flow"),
                         expected.replace("<R>", revision))
        self.cli("build")
        self.assertEqual((self.lab / "README.md").read_text(), "Lab notebook\n")
        self.assertTrue((self.lab / "INDEX.md").read_text().startswith(signature))
        data = dashboard((self.lab / "index.html").read_text())
        self.assertEqual(data["profile"]["revision"], self.p)
        self.assertEqual(data["rows"][-1]["revision"], self.s)
