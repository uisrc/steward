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



from fixture import Case, MARKER, write


class Core(Case):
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
