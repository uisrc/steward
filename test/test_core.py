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



from fixture import Case, FLOW, LAB, MARKER, dashboard, write


class Core(Case):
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
