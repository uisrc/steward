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


import os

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
