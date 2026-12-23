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


"""Exercise the installed CLI or the source package in disposable checkouts."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

MARKER = ".steward.toml"


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.lab = self.base / "lab"

    def use_package(self):
        if "STEWARD_TEST_COMMAND" not in os.environ:
            package = Path(__file__).resolve().parents[1] / "mod"
            sys.path.insert(0, str(package))
            self.addCleanup(sys.path.pop, 0)
