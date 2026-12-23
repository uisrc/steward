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


"""Measure a complete external list command after a single warmup."""

from statistics import median
from time import perf_counter
from unittest import main

from fixture import Case, MARKER, write


class Scale(Case):
    def test_listing(self):
        self.repo(self.lab)
        write(self.lab / MARKER, 'id="group"')
        expected = ["group"]
        for i in range(100):
            ident = f"target-{i:03d}"
            expected.append(ident)
            write(self.lab / f"Trial {i:03d}" / MARKER, f'id="{ident}"')
        self.commit(self.lab)
        self.assertEqual(self.ids("list", "--all"), expected)
        times = []
        for _ in range(3):
            start = perf_counter()
            result = self.ids("list", "--all")
            times.append(perf_counter() - start)
            self.assertEqual(result, expected)
        print("Elapsed seconds:", *(f"{t:.4f}" for t in times))
        print(f"Median: {median(times):.4f} s")


if __name__ == "__main__":
    main()
