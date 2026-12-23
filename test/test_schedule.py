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


import json
import os
from zipfile import ZipFile

from fixture import Case, MARKER, write


class Schedule(Case):
    def test_install_log_and_reinstall(self):
        self.portfolio()
        site = self.base / "login simulation"
        self.env["STEWARD_SIMULATION"] = str(site)
        out = self.cli("macos", "preview", "--daily-at", "05:00")
        self.assertIn("05:00", out)
        self.assertIn("paper", out)
        self.assertFalse(site.exists())
        self.cli("macos", "install", "--min-seconds", "0")
        folder, = site.iterdir()
        log = folder / "publisher.log"
        write(log, "pass")
        custom = folder / "custom-hook"
        write(custom, "owner")
        self.cli("macos", "hooks")
        self.cli("macos", "uninstall")
        self.assertEqual(log.read_text(), "pass")
        self.cli("macos", "install", "--min-seconds", "17")
        self.assertIn("17 seconds", self.cli("macos", "status"))
        self.assertEqual(custom.read_text(), "owner")
        self.assertEqual(len(list(site.rglob("job.json"))), 1)

    def test_failed_pass_and_retry(self):
        self.portfolio()
        site = self.base / "sim"
        self.env["STEWARD_SIMULATION"] = str(site)
        self.cli("macos", "install", "--min-seconds", "0")
        state, = site.rglob("state.json")
        event = self.solver / ".git/steward-event"
        self.cli("--refresh", self.lab)
        page = self.lab / "index.html"
        old = page.read_bytes()
        write(self.solver / MARKER, 'id="solver"\nfinding="draft result"')
        event.touch()
        self.cli("macos", "tick")
        self.assertEqual(page.read_bytes(), old)
        before = json.loads(state.read_bytes())
        self.git(self.solver, "branch", "-m", "missing")
        os.utime(event, (120, 120))
        self.cli("macos", "tick", code=1)
        after = json.loads(state.read_bytes())
        self.assertEqual(before["acknowledged"], after["acknowledged"])
        self.assertEqual(old, page.read_bytes())
        self.git(self.solver, "branch", "-m", "paper")
        self.commit(self.solver)
        self.cli("macos", "tick")
        self.assertIn("draft result", page.read_text())
        self.assertIsNone(json.loads(state.read_bytes())["deadline"])

    def test_fixed_deadline_and_racing_event(self):
        self.use_package()
        from steward.schedule import load, save, tick
        self.core()
        path = self.base / "state"
        event = self.lab / ".git/steward-event"
        event.touch()
        job = dict(min_seconds=60, daily_at="00:00",
                   repositories={str(self.lab): "main"})
        from datetime import datetime
        start = datetime(2020, 1, 2, 12).timestamp()
        save(path, dict(last=start, deadline=None, acknowledged={}))
        passes = []

        def publish():
            passes.append(True)
            self.cli("build")
            if len(passes) == 1:
                write(self.flow / MARKER, 'id="flow"\nfinding="second"')
                self.commit(self.lab)
                os.utime(event, (3, 3))

        self.assertFalse(tick(path, job, publish, now=start))
        os.utime(event, (2, 2))
        self.assertFalse(tick(path, job, publish, now=start + 55))
        self.assertTrue(tick(path, job, publish, now=start + 60))
        self.assertEqual(load(path)["acknowledged"][str(self.lab)], 2*10**9)
        self.assertFalse(tick(path, job, publish, now=start + 65))
        self.assertTrue(tick(path, job, publish, now=start + 125))
        self.assertIn("second", (self.lab / "index.html").read_text())
        self.assertTrue(tick(path, job, publish, now=start + 3*86400))
        self.assertEqual(len(passes), 3)

    def test_private_publisher_snapshot(self):
        self.core()
        site = self.base / "simulation"
        self.env["STEWARD_SIMULATION"] = str(site)
        self.cli("macos", "install")
        publisher, = site.rglob("publisher.pyz")
        self.assertFalse(os.access(publisher, os.X_OK))
        with ZipFile(publisher) as archive:
            self.assertNotIn("__main__.py", archive.namelist())
            self.assertIn("steward/schedule.py", archive.namelist())
            self.assertIn("steward/data/dashboard.html", archive.namelist())
        publisher.write_bytes(b"changed")
        self.cli("macos", "tick", code=1)
        self.assertIn("preserve changed publisher", self.err)
        self.assertEqual(publisher.read_bytes(), b"changed")

    def test_simulated_hook_and_frozen_settings(self):
        self.use_package()
        from steward.schedule import signal

        self.portfolio()
        site = self.base / "simulation"
        self.env["STEWARD_SIMULATION"] = str(site)
        self.cli("macos", "install", "--min-seconds", "0")
        manifest, = site.rglob("job.json")
        job = json.loads(manifest.read_bytes())
        event = self.solver / ".git/steward-event"
        signal(job, self.solver, "main")
        signal(job, self.base, "paper")
        self.assertFalse(event.exists())
        signal(job, self.solver, "paper")
        self.assertTrue(event.exists())
        write(self.lab / "etc/local.toml", 'review_limit=7\nbranch="new"')
        self.cli("macos", "tick")
        self.assertIn("up to 2", (self.lab / "index.html").read_text())
