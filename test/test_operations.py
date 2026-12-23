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
import shutil

from fixture import Case, MARKER, write


class Checkpoints(Case):
    def test_strict_old_lock(self):
        self.portfolio()
        lock = self.lab / "steward.lock"
        index = self.lab / ".git/index"
        before = index.read_bytes()
        for invalid in ("{}", "not json", '{"version":true,"revisions":{}}',
                        '{"version":1,"version":1,"revisions":{}}',
                        '{"version":1,"revisions":{"../a":"' + self.r + '"}}',
                        '{"version":1,"revisions":{"a":"bad"}}'):
            write(lock, invalid)
            self.cli("lock", code=1)
            self.assertEqual(lock.read_text(), invalid)
            self.assertEqual(index.read_bytes(), before)
        write(lock, json.dumps(dict(version=1, revisions={"old": self.r})))
        self.cli("lock")
        self.assertEqual(json.loads(lock.read_text())["revisions"],
                         {"pro/solver": self.s, "pro/profile": self.p})
        write(self.solver / "notes", "measurement")
        self.cli("lock", code=1)
        updated = self.commit(self.solver)
        self.cli("lock")
        self.assertIn(updated, lock.read_text())

    def test_missing_and_undeclared(self):
        self.portfolio()
        draft = self.lab / "pro/draft"
        self.repo(draft)
        write(draft / MARKER, 'id="draft"')
        write(self.lab / ".gitignore",
              "/pro/solver/\n/pro/profile/\n/pro/draft/\n")
        self.commit(self.lab)
        self.cli("lock", code=1)
        self.assertIn("declare", self.err)
        shutil.rmtree(draft)
        self.solver.rename(self.base / "saved")
        self.cli("lock", code=1)
