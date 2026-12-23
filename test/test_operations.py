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

from fixture import Case, LAB, MARKER, write


class Work(Case):
    def test_managed_work(self):
        self.core()
        out = self.cli("work", "compare", cwd=self.flow)
        target = self.lab / "work/flow/compare"
        self.assertIn(self.r, out)
        self.assertIn(str(target / "pro/flow"), out)
        self.assertEqual(self.git(target, "branch", "--show-current"),
                         "work/flow/compare")
        self.assertEqual(self.git(self.lab, "status", "--porcelain"), "")
        self.assertIn("flow", self.cli("list", cwd=target / "pro/flow",
                                       active=self.lab))
        write(target / ".hidden", "untracked")
        self.cli("work", "--remove", "compare", cwd=self.flow, code=1)
        (target / ".hidden").unlink()
        self.cli("work", "--remove", "compare", cwd=self.flow)
        self.assertFalse(target.exists())
        self.assertIn("work/flow/compare", self.git(self.lab, "branch"))

    def test_reserved_work(self):
        self.core()
        for marker in ('id="lab"\nchildren_path="work"\n',
                       'id="lab"\n[children.work]\n'):
            write(self.lab / MARKER, marker)
            for recorded in (False, True):
                if recorded:
                    self.commit(self.lab)
                    write(self.lab / MARKER, LAB)
                exclude = self.lab / ".git/info/exclude"
                before = exclude.read_bytes()
                refs = self.git(self.lab, "show-ref")
                index = (self.lab / ".git/index").read_bytes()
                self.cli("work", "compare", code=1)
                self.assertEqual(before, exclude.read_bytes())
                self.assertEqual(refs, self.git(self.lab, "show-ref"))
                self.assertEqual(index, (self.lab / ".git/index").read_bytes())
                self.assertFalse((self.lab / "work").exists())
            self.commit(self.lab)

    def test_external_is_not_owned(self):
        self.core()
        target = self.lab / "work/lab/ext"
        self.git(self.lab, "worktree", "add", "-b", "work/lab/ext", target)
        self.cli("work", "--remove", "ext", code=1)
        self.assertTrue((target / MARKER).exists())

    def test_unpublished_commits(self):
        self.core()
        self.cli("work", "paper")
        worker = self.lab / "work/lab/paper"
        write(worker / "notes", "notes")
        self.commit(worker)
        self.cli("work", "--remove", "paper", code=1)
        self.assertTrue((worker / "notes").exists())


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

    def tag(self):
        self.core()
        self.repo(self.solver, "paper")
        nested = self.solver / "numerics"
        self.repo(nested)
        write(nested / MARKER, 'id="numerics"')
        self.n = self.commit(nested)
        write(self.solver / MARKER, f'''id="solver"
[children.numerics]
git="{nested}"
branch="main"
''')
        write(self.solver / ".gitignore", "/numerics/\n")
        self.s = self.commit(self.solver)
        write(self.lab / MARKER, LAB + f'''
[children.solver]
git="{self.solver}"
branch="paper"
''')
        write(self.lab / ".gitignore", "/pro/solver/\n")
        self.commit(self.lab)
        self.cli("lock")
        self.commit(self.lab)
        self.git(self.lab, "tag", "baseline")
        write(self.lab / MARKER, LAB)
        self.commit(self.lab)
        write(self.solver / MARKER, 'id="future"')
        self.commit(self.solver)
        target = self.base / "restored"
        self.git(self.base, "clone", "--quiet", self.lab, target)
        self.git(target, "switch", "--detach", "baseline")
        return target

    def test_tag_restoration(self):
        target = self.tag()
        solver = target / "pro/solver"
        nested = solver / "numerics"
        first = self.cli("sync", "--locked", cwd=target)
        self.assertIn(self.s, first)
        self.assertFalse(solver.exists())
        out = self.cli("sync", "--locked", "--apply", cwd=target)
        self.assertIn("Pending", out)
        self.assertIn(self.n, out)
        self.assertFalse(nested.exists())
        self.assertEqual(self.git(solver, "rev-parse", "HEAD"), self.s)
        self.cli("sync", "--locked", "--apply", cwd=target)
        self.assertEqual(self.git(nested, "rev-parse", "HEAD"), self.n)
        lock = target / "steward.lock"
        raw = lock.read_bytes()
        write(lock, "{}")
        self.cli("sync", "--locked", "--apply", cwd=target, code=1)
        lock.write_bytes(raw)
        write(nested / "dirty", "keep")
        self.cli("sync", "--locked", "--apply", cwd=target, code=1)
        self.assertEqual((nested / "dirty").read_text(), "keep")

    def test_unlocked(self):
        self.portfolio()
        source = self.base / "reference solver"
        self.solver.rename(source)
        lab = self.lab / MARKER
        entry = f'[children.solver]\ngit="{source}"'
        write(lab, lab.read_text().replace('[children.solver]', entry))
        self.commit(self.lab)
        self.cli("sync", "invalid", code=1)
        self.cli("sync", "solver", "--apply")
        self.assertEqual(self.git(self.solver, "rev-parse", "HEAD"), self.s)
        self.assertIn(self.s, self.cli("show", "solver"))
