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


from fixture import Case, MARKER


class Inputs(Case):
    def test_marker(self):
        self.use_package()
        from steward.files import Error
        from steward.marker import marker

        path = self.lab / MARKER
        data = marker(b'id = "dust"', path)
        self.assertEqual(data, dict(id="dust", title="dust", status="idea",
                                    children_path=".", publish=True))
        row = marker(b'id="x"\nupdated=2024-02-29\nstatus="lab"', path)
        self.assertEqual(row["status"], "unknown")
        self.assertEqual(row["updated"], "2024-02-29")
        for raw in (b"\xff", b"id=", b'id="Bad"', b'id="x"\npublish=0',
                    b'id="x"\nchildren_path="a/b"', b'id="x"\nupdated="bad"'):
            with self.subTest(raw=raw), self.assertRaisesRegex(Error, MARKER):
                marker(raw, path)

    def test_references(self):
        self.use_package()
        from steward.files import Error
        from steward.marker import marker

        record = b'id="dust"\n'
        for entry in (b'children.solver.branch="-x"', b'relations.uses=["?"]',
                      b'archive.old={title="Run",url="https://me@host"}',
                      b'preservation.status="fine"'):
            with self.subTest(entry=entry), self.assertRaises(Error):
                marker(record + entry, self.lab)
        raw = record + b'children.solver.branch="runs/new"\nrelations.uses=["x"]'
        self.assertEqual(marker(raw, self.lab)["relations"]["uses"], ["x"])
