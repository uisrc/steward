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
import tomllib

from fixture import Case, FLOW, LAB, MARKER, dashboard, write


class Core(Case):
    def test_minimum(self):
        path = self.base / "Dust ! cloud"
        self.cli("init", path, cwd=self.base)
        self.assertEqual(list(path.iterdir()), [path / MARKER])
        data = tomllib.loads((path / MARKER).read_text())
        self.assertEqual(data, dict(title=path.name, id="dust-cloud",
                                    status="idea"))
        self.cli("init", path, cwd=self.base, code=1)
        self.cli("--root", path, "init", cwd=self.base, code=2)
        write(path / MARKER, 'id = "dust"')
        for stage in (False, True):
            if stage:
                self.repo(path)
                self.git(path, "add", MARKER)
            self.assertIn("draft", self.cli("status", cwd=path))
            self.cli("build", cwd=path, code=1)
            self.assertFalse((path / "index.html").exists())

    def test_scope(self):
        self.core()
        self.assertEqual(self.ids("list", "--all"), ["lab", "flow", "a", "b"])
        self.assertEqual(self.ids("list"), ["lab", "flow"])
        self.assertNotIn("solver", self.cli("show", "flow"))
        self.assertEqual(self.ids("list", "--all", cwd=self.a), ["a"])
        self.assertEqual(self.ids("--root", "..", "list", "--all", cwd=self.a),
                         ["flow", "a", "b"])
        self.cli("build", cwd=self.a)
        self.assertFalse((self.lab / "index.html").exists())
        self.cli("--root", self.lab, "build", cwd=self.a)
        self.assertTrue((self.lab / "index.html").exists())
        self.assertEqual(self.ids("list", active=self.lab, cwd=self.base),
                         ["lab", "flow"])
        self.cli("init", self.base / "other")
        self.cli("build", active=self.lab, cwd=self.base / "other", code=1)
        self.assertFalse((self.base / "other/index.html").exists())

    def test_local_edits_and_unborn_child(self):
        self.core()
        file = self.flow / MARKER
        write(file, FLOW.replace("coarsest", "finest"))
        self.git(self.lab, "add", file)
        self.assertIn("local changes", self.cli("status"))
        self.assertIn("coarsest", self.cli("show", "flow"))
        write(file, 'id="renamed"')
        status = self.cli("status")
        self.assertIn("renamed draft", status)
        self.assertIn("flow " + self.r, status)
        file.unlink()
        self.assertIn(self.r + " missing locally", self.cli("status"))
        self.assertIn("coarsest", self.cli("show", "flow"))
        write(file, FLOW)
        new = self.flow / "c"
        self.cli("init", new)
        self.assertIn("draft", self.cli("status", cwd=new))
        self.cli("build", cwd=new, code=1)
        self.cli("--head", "status", cwd=new, code=1)

    def test_previews(self):
        self.core()
        self.git(self.lab, "switch", "-c", "trial")
        write(self.flow / MARKER, FLOW.replace("coarsest", "finest"))
        trial = self.commit(self.lab)
        self.git(self.lab, "switch", "--detach")
        write(self.flow / MARKER, FLOW.replace("coarsest", "middle"))
        self.git(self.lab, "add", ".")
        self.assertIn(self.r, self.cli("show", "flow"))
        for options in (["--head"], ["--branch", "trial"]):
            self.assertIn(trial, self.cli(*options, "show", "flow"))
            self.cli(*options, "build", code=2)
        self.assertIn("unverified", self.cli("--branch", "oops", "status",
                                             code=1))
        self.cli("--head", "--branch", "trial", "list", code=2)
        self.cli("review", "lab", "--all", code=2)
        self.cli("show", "missing", code=2)

    def test_visibility_and_decisions(self):
        self.core()
        write(self.flow / MARKER, "publish=false\n" + FLOW)
        write(self.lab / MARKER, LAB + '''
[archive.flow]
title="Old"
url="https://example.invalid/f"
[archive.other]
title="Citations"
url="https://example.invalid/a"
[relations]
related=["flow","b","lab","other","other","unknown"]
[agent]
secret="private"
''')
        self.commit(self.lab)
        page = self.cli("html")
        for text in ("flow", "private", "@b", "@unknown"):
            self.assertNotIn(text, str(dashboard(page)))
        rows = dashboard(page)["rows"]
        self.assertEqual([r["id"] for r in rows], ["lab", "other"])
        self.assertEqual(rows[0]["relations"], {"related": ["other"]})
        self.assertNotIn("revision", rows[1])
        self.assertIn("@other", self.cli("review", "lab"))
        self.assertEqual(self.ids("list", "--archive"), ["other"])
        self.assertEqual(self.ids("list", "--all", cwd=self.a), ["a"])
        self.assertEqual(self.cli("review", cwd=self.flow).strip(),
                         "No matching projects.")

    def test_public_text(self):
        self.core()
        child = self.flow / "a & Ω"
        self.a.rename(child)
        write(child / MARKER, '''id = "test"
status="tentative"
finding="""  Ask @solver
</script>   """
[preservation]
status="pending"
''')
        self.commit(self.lab)
        page = self.cli("html")
        row = dashboard(page)["rows"][2]
        self.assertEqual(row["path"], "pro/flow/a%20%26%20%CE%A9/")
        self.assertEqual(row["status"], "unknown")
        self.assertEqual(row["finding"], "Ask @solver </script>")
        self.assertNotIn("Ask @solver </script>", page)
        self.assertEqual(row["body"], self.cli("show", "test").rstrip())
        self.assertIn("test", self.ids("list"))

    def test_changes_of_ownership(self):
        self.core()
        readme = self.lab / "README.md"
        index = self.lab / "INDEX.md"
        html = self.lab / "index.html"
        write(readme, "handwritten")
        self.cli("build")
        self.assertEqual(readme.read_text(), "handwritten")
        self.assertIn("flow", index.read_text())
        readme.rename(self.base / "saved")
        write(self.flow / MARKER, "publish=false\n" + FLOW)
        self.commit(self.lab)
        self.cli("build")
        self.assertEqual(readme.read_bytes(), index.read_bytes())
        for path in (readme, index, html):
            data = path.read_text()
            if path == html:
                data = str(dashboard(data))
            self.assertNotIn("flow", data)
            os.utime(path, (1000, 1000))
        self.cli("build")
        self.assertTrue(all(p.stat().st_mtime == 1000
                            for p in (readme, index, html)))
        readme.unlink()
        write(index, "hands off")
        self.cli("build")
        self.assertTrue(readme.exists())
        self.assertEqual(index.read_text(), "hands off")
        write(readme, readme.read_text().replace("-->", "-->extra", 1))
        self.cli("build", code=1)

    def test_failed_build(self):
        self.core()
        self.cli("build")
        page = self.lab / "index.html"
        saved = page.read_bytes()
        write(self.lab / "etc/local.toml", 'branch="typo"')
        self.cli("build", code=1)
        (self.lab / "etc/local.toml").unlink()
        write(self.a / MARKER, 'id="lab"')
        self.commit(self.lab)
        self.cli("build", code=1)
        self.assertIn(str(self.a), self.err)
        write(self.a / MARKER, 'id="a"')
        write(self.lab / MARKER, "publish=false\n" + LAB)
        self.commit(self.lab)
        other = self.lab / "INDEX.md"
        other.symlink_to(page)
        self.cli("build", code=1)
        other.unlink()
        os.link(page, other)
        self.cli("build", code=1)
        self.assertEqual(page.read_bytes(), saved)
        other.unlink()
        self.cli("build")
        self.assertEqual(dashboard(page.read_text())["rows"], [])

    def test_schema(self):
        self.core()
        for field in ('publish="false"', 'updated=2024-01-01T00:00:00',
                      'title=" "', 'relations.cites=[1]', "initials=9",
                      'archive.old={title="a",url="https://u@host"}',
                      'children_path=".."', 'defaults.review_limit=true'):
            with self.subTest(field=field):
                write(self.a / MARKER, 'id="a"\n' + field)
                self.commit(self.lab)
                self.cli("list", code=1)
                self.assertIn(MARKER, self.err)

    def test_links_and_invalid_settings(self):
        self.core()
        (self.lab / "etc").mkdir()
        for invalid in ('daily_at="25:59"', 'min_seconds=-1', 'unknown=0',
                        'storage.purge_days=true', 'branch="../../name"'):
            write(self.lab / "etc/local.toml", invalid)
            self.cli("config", code=1)
        (self.lab / "etc/local.toml").unlink()
        saved = self.base / "saved"
        self.a.rename(saved)
        self.a.symlink_to(saved)
        self.cli("build", code=1)
        self.cli("--root", self.a, "list", code=1)
        self.a.unlink()
        saved.rename(self.a)
        (self.a / MARKER).unlink()
        (self.a / MARKER).symlink_to(self.flow / MARKER)
        self.cli("build", code=1)
        self.commit(self.lab)
        (self.a / MARKER).unlink()
        self.cli("build", code=1)

    def test_signature_and_hidden_duplicate(self):
        self.core()
        page = self.lab / "index.html"
        self.cli("build")
        write(page, page.read_text().replace("-->", "-->prefix", 1))
        self.cli("build", code=1)
        page.unlink()
        write(self.flow / MARKER, "publish=false\n" + FLOW)
        write(self.a / MARKER, 'id="lab"')
        self.commit(self.lab)
        self.cli("build", code=1)
        self.assertFalse(page.exists())

    def test_relations_and_archive_conflicts(self):
        self.core()
        write(self.lab / MARKER, LAB + '''
[relations]
derived_from=["a", "a", "flow"]
related=["flow","lab","u"]
[archive.a]
title="Old"
url="https://example.invalid/a"
''')
        write(self.a / MARKER, 'id="a"\nrelations.cites=["lab"]')
        self.commit(self.lab)
        data = dashboard(self.cli("html", "--active"))
        first, = data["rows"]
        self.assertEqual(first["links"], ["a", "flow"])
        self.assertEqual(first["relations"]["derived_from"], ["a", "flow"])
        self.assertEqual(first["relations"]["related"], ["flow"])
        for path in (self.lab, self.a):
            file = path / MARKER
            write(file, file.read_text() + f'''
[archive.former]
title="{path.name}"
url="https://example.invalid/"
''')
        self.commit(self.lab)
        self.cli("html", code=1)
        self.assertIn("archive.former", self.err)

    def test_gap_and_scope(self):
        self.core()
        deep = self.a / "gap/deep"
        write(deep / MARKER, 'id="deep"')
        self.commit(self.lab)
        self.assertNotIn("deep", self.ids("list", "--all"))
        self.assertEqual(self.ids("list", "--all", cwd=deep), ["deep"])
        self.cli("build", cwd=deep, active=self.lab, code=1)
        self.assertNotIn("deep", self.ids("--root", self.lab, "list", "--all",
                                           cwd=deep, active=deep))
